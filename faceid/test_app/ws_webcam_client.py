import cv2
import base64
import socketio
import time

SERVER_URL = "http://192.168.1.106:8000"

CAMERA_INDEX = 0
SEND_INTERVAL = 0.5

sio = socketio.Client()
last_sent = 0.0

def frame_to_base64(frame):
    _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
    return "data:image/jpeg;base64," + base64.b64encode(buf).decode()

@sio.event
def connect():
    print("CONNECTED")

@sio.on("result")
def on_result(data):
    if data.get("recognized"):
        print("MATCH:", data["user_id"], round(data["confidence"], 3))
    else:
        print("UNKNOWN")

cap = cv2.VideoCapture(CAMERA_INDEX)
sio.connect(SERVER_URL)

while True:
    ret, frame = cap.read()
    if not ret:
        break

    now = time.time()
    if now - last_sent >= SEND_INTERVAL:
        sio.emit("frame", {
            "image": frame_to_base64(frame)
        })
        last_sent = now

    cv2.imshow("Webcam (ESC to exit)", frame)
    if cv2.waitKey(1) & 0xFF == 27:
        break

cap.release()
cv2.destroyAllWindows()
sio.disconnect()
