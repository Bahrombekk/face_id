import time
import requests
from faceid.external_face_verification import start_verification_service

def login_and_get_token():
    r = requests.post(
        "https://bi.das-uty.uz/api/auth/login",
        json={
            "username": "user",
            "password": "login123A!"
        },
        timeout=10
    )
    r.raise_for_status()
    return r.json()["data"]["tempToken"]

token = login_and_get_token()

start_verification_service(
    external_api_base="https://bi.das-uty.uz/api",
    local_api_base="http://localhost:8000",
    poll_interval=2,
    auth_token=token
)

print("🟢 External Face Verification Worker started")

while True:
    time.sleep(1)
