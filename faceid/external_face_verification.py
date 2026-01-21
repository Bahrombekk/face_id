import threading
import time
import requests
import logging
import base64
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class ExternalFaceVerificationService:

    def __init__(
        self,
        external_api_base: str,
        local_api_base: str,
        poll_interval: int = 2,
        auth_token: Optional[str] = None
    ):
        self.external_api_base = external_api_base.rstrip("/")
        self.local_api_base = local_api_base.rstrip("/")
        self.poll_interval = poll_interval

        self.headers = {}
        if auth_token:
            self.headers["Authorization"] = f"Bearer {auth_token}"

        self.running = False
        self.thread: Optional[threading.Thread] = None

        self._processing_keys: set[str] = set()
        self._lock = threading.Lock()

    def start(self):
        if self.running:
            return
        self.running = True
        self.thread = threading.Thread(target=self._poll_loop, daemon=True)
        self.thread.start()
        logger.info("External face verification service started")

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)

    def _poll_loop(self):
        while self.running:
            try:
                self._process_pending_attempts()
            except Exception:
                logger.exception("Polling error")
            time.sleep(self.poll_interval)

    def _get_pending_attempts(self):
        url = f"{self.external_api_base}/auth/not-processed-face-login-attempts"
        try:
            r = requests.get(url, headers=self.headers, timeout=10)
            if r.status_code == 200:
                return r.json().get("attempts", [])
            return []
        except Exception:
            logger.exception("GET attempts failed")
            return []

    def _process_face_recognition(self, image_data: str):
        try:
            url = f"{self.local_api_base}/api/face-inspect"

            r = requests.post(
                url,
                json={"image": image_data},
                timeout=30
            )

            if r.status_code == 200:
                return r.json()

            return None
        except Exception:
            logger.exception("Face inspect failed")
            return None

    def _send_verify(self, key: str, payload: Dict[str, Any]):
        url = f"{self.external_api_base}/auth/face-login-verify/{key}"
        try:
            requests.post(url, json=payload, headers=self.headers, timeout=10)
        except Exception:
            logger.exception(f"Verify send failed for {key}")

    def _process_pending_attempts(self):
        attempts = self._get_pending_attempts()

        for attempt in attempts:
            key = attempt.get("uiKey")
            image_data = attempt.get("imageData")

            if not key or not image_data:
                continue

            with self._lock:
                if key in self._processing_keys:
                    continue
                self._processing_keys.add(key)

            try:
                result = self._process_face_recognition(image_data)

                if result:
                    payload = {
                        "face_detected": result.get("face_detected", False),
                        "recognized": result.get("recognized", False),
                        "user_id": result.get("user_id"),
                        "emotion": result.get("emotion"),
                        "confidence": result.get("confidence", 0.0),
                    }
                else:
                    payload = {
                        "face_detected": False,
                        "recognized": False,
                        "user_id": None,
                        "emotion": None,
                        "confidence": 0.0,
                    }

                self._send_verify(key, payload)

            finally:
                with self._lock:
                    self._processing_keys.discard(key)


verification_service: Optional[ExternalFaceVerificationService] = None


def start_verification_service(
    external_api_base: str,
    local_api_base: str,
    poll_interval: int = 2,
    auth_token: Optional[str] = None
):
    global verification_service

    if verification_service:
        return

    verification_service = ExternalFaceVerificationService(
        external_api_base=external_api_base,
        local_api_base=local_api_base,
        poll_interval=poll_interval,
        auth_token=auth_token,
    )
    verification_service.start()


def stop_verification_service():
    global verification_service
    if verification_service:
        verification_service.stop()
        verification_service = None
