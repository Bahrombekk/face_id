#!/usr/bin/env python3
"""
Face-Check LOKAL — jonli 1:1 tekshiruv (localhost stack, yangi 3-model ansambl).

Ishga tushirish:
    py -3.10 scripts\\face_check_local.py

Oqim: liveness/ws (ansambl) -> live bo'lganda javobdagi live_photo bilan
POST /compare (ref rasm vs jonli kadr) -> natija.
"""

import asyncio
import base64
import json
import sys
import threading
import time

import cv2
import numpy as np
import requests
import websockets

# ══════════════════════════════════════════
#  SOZLAMALAR (lokal stack)
# ══════════════════════════════════════════
PERSON_ID  = "0009"
PHOTO_PATH = r"C:\Users\User\Downloads\Telegram Desktop\11.jpg"
API_KEY    = "proj-demo-public-landing-2026"
BASE       = "localhost:6003"
WS_URL     = f"ws://{BASE}/api/liveness/ws?api_key={API_KEY}"
API_URL    = f"http://{BASE}/api/compare"
# ══════════════════════════════════════════


def img_file_to_b64(path: str) -> str:
    with open(path, "rb") as f:
        return "data:image/jpeg;base64," + base64.b64encode(f.read()).decode()


def frame_to_b64(frame, quality: int = 92) -> str | None:
    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        return None
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode()


st = {
    "text": "Yuzingizni qarating...", "sub": "", "color": (0, 200, 220),
    "progress": 0, "match": None, "conf": 0.0,
}
send_queue = asyncio.Queue()
stop_event = asyncio.Event()
ref_b64 = None


async def ws_task():
    url = f"{WS_URL}&person_id={PERSON_ID}"
    try:
        async with websockets.connect(url, max_size=10 * 1024 * 1024) as ws:

            async def sender():
                while not stop_event.is_set():
                    try:
                        data = await asyncio.wait_for(send_queue.get(), timeout=0.5)
                        await ws.send(data)
                    except asyncio.TimeoutError:
                        continue
                    except Exception:
                        break

            async def receiver():
                async for msg in ws:
                    try:
                        d = json.loads(msg)
                    except Exception:
                        continue
                    status = d.get("status", "")

                    if status == "no_face":
                        st.update(text="Yuz ko'rinmaydi", sub="", color=(100, 100, 100), progress=0)
                    elif status == "too_far":
                        st.update(text="Yaqinroq keling", sub="", color=(0, 180, 220), progress=0)
                    elif status == "too_close":
                        st.update(text="Uzoqroq turing", sub="", color=(0, 180, 220), progress=0)
                    elif status == "in_range":
                        prog = int(d.get("progress", 0) * 100)
                        score = d.get("score", 0)
                        st.update(text=f"Skanlanmoqda...  {prog}%",
                                  sub=f"Ansambl liveness: {score*100:.0f}%",
                                  color=(0, 210, 140), progress=prog)
                    elif status == "spoof":
                        st.update(text="SOXTA YUZ (ansambl rad etdi)", sub="",
                                  color=(20, 60, 220), progress=0, match=False)
                        await asyncio.sleep(1.5)
                        stop_event.set()
                        return
                    elif status == "live":
                        st.update(text="Taqqoslanmoqda...", sub="", color=(0, 200, 220), progress=0)
                        print(f"[live] javob: found={d.get('found')}, "
                              f"snapshot_id={d.get('snapshot_id')}, live_photo={d.get('live_photo')}")

                        # Yangi flow: serverdagi live_photo URL bilan compare
                        live_photo = d.get("live_photo")
                        image2 = f"http://{BASE}{live_photo}" if live_photo else None
                        if image2 is None:
                            st.update(text="MOS KELMADI", sub="live_photo kelmadi",
                                      color=(50, 50, 240), match=False)
                            await asyncio.sleep(1.5)
                            stop_event.set()
                            return
                        try:
                            r = await asyncio.get_event_loop().run_in_executor(
                                None,
                                lambda: requests.post(
                                    API_URL,
                                    json={"image1": ref_b64, "image2": image2, "person_id": PERSON_ID},
                                    headers={"x-api-key": API_KEY, "Content-Type": "application/json"},
                                    timeout=30,
                                )
                            )
                            cmp = r.json()
                            print(f"[compare] {cmp}")
                        except Exception as e:
                            st.update(text="Server xatosi", sub=str(e)[:60],
                                      color=(50, 50, 220), match=False)
                            await asyncio.sleep(1.5)
                            stop_event.set()
                            return

                        sim = cmp.get("similarity", 0.0)
                        same = cmp.get("same_person", False)
                        pct = f"{sim * 100:.1f}%"
                        if same:
                            st.update(text="MOS KELDI", sub=f"O'xshashlik: {pct}",
                                      color=(0, 220, 80), match=True, conf=sim)
                        else:
                            st.update(text="MOS KELMADI", sub=f"O'xshashlik: {pct}",
                                      color=(50, 50, 240), match=False, conf=sim)
                        await asyncio.sleep(2.0)
                        stop_event.set()
                        return

            await asyncio.gather(sender(), receiver())

    except Exception as e:
        print(f"\n[!] WS xato: {e}")
        stop_event.set()


def run_loop(loop):
    asyncio.set_event_loop(loop)
    loop.run_until_complete(ws_task())


def main():
    global ref_b64
    try:
        ref_b64 = img_file_to_b64(PHOTO_PATH)
        print(f"  Rasm    : {PHOTO_PATH}  OK")
    except FileNotFoundError:
        print(f"[!] Rasm topilmadi: {PHOTO_PATH}")
        sys.exit(1)

    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    if not cap.isOpened():
        print("[!] Kamera topilmadi")
        sys.exit(1)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    loop = asyncio.new_event_loop()
    threading.Thread(target=run_loop, args=(loop,), daemon=True).start()
    time.sleep(0.5)

    print(f"  Person  : {PERSON_ID}")
    print(f"  WS      : {WS_URL}&person_id={PERSON_ID}")
    print(f"  Kamera ochildi — 'q' yoki ESC bilan chiqish\n")

    INTERVAL = 0.4
    last_send = 0.0
    WIN = f"Face-Check LOKAL (ansambl)  |  {PERSON_ID}"

    while not stop_event.is_set():
        ret, frame = cap.read()
        if not ret:
            break

        now = time.time()
        if now - last_send >= INTERVAL:
            b64 = frame_to_b64(frame)
            if b64:
                try:
                    loop.call_soon_threadsafe(send_queue.put_nowait, b64)
                except Exception:
                    pass
            last_send = now

        d = frame.copy()
        h, w = d.shape[:2]
        c = st["color"]
        cv2.rectangle(d, (0, 0), (w, 34), (10, 10, 10), -1)
        cv2.putText(d, f"LOKAL test: {PERSON_ID}", (10, 23),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.60, (180, 180, 180), 1, cv2.LINE_AA)
        if st["progress"] > 0:
            bw = int((w - 20) * st["progress"] / 100)
            cv2.rectangle(d, (10, 36), (10 + bw, 42), c, -1)
            cv2.rectangle(d, (10, 36), (w - 10, 42), (60, 60, 60), 1)
        cv2.rectangle(d, (0, h - 72), (w, h), (10, 10, 10), -1)
        cv2.putText(d, st["text"], (12, h - 44),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.75, c, 2, cv2.LINE_AA)
        if st["sub"]:
            cv2.putText(d, st["sub"], (12, h - 14),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (160, 160, 160), 1, cv2.LINE_AA)

        cv2.imshow(WIN, d)
        key = cv2.waitKey(1) & 0xFF
        if key in (ord('q'), 27):
            stop_event.set()
            break

    cap.release()
    cv2.destroyAllWindows()

    print("=" * 44)
    if st["match"] is True:
        print(f"  NATIJA  :  MOS KELDI  (ishonch {st['conf']*100:.1f}%)")
    elif st["match"] is False:
        print(f"  NATIJA  :  MOS KELMADI / SPOOF")
    else:
        print(f"  NATIJA  :  To'xtatildi")
    print("=" * 44)


if __name__ == "__main__":
    main()
