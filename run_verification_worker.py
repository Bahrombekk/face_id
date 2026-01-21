import time
from faceid.external_face_verification import start_verification_service

start_verification_service(
    external_api_base="https://bi.das-uty.uz/api",
    local_api_base="http://localhost:8000",
    poll_interval=2,
)

print("🟢 External Face Verification Worker started")

while True:
    time.sleep(1)
