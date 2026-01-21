import base64
import socketio
import time

IMAGE_PATH = "/home/bahrombek/Downloads/Telegram Desktop/face_recognition_backup_full/photo_2025-03-07_14-49-33.jpg"
SERVER_URL = "http://localhost:8000"

sio = socketio.Client()

def img64(path):
    with open(path, "rb") as f:
        return "data:image/jpeg;base64," + base64.b64encode(f.read()).decode()

@sio.event
def connect():
    print("CONNECTED")
    sio.emit("frame", {
        "image": img64(IMAGE_PATH)
    })

@sio.on("result")
def on_result(data):
    print("RESULT:", data)
    sio.disconnect()

sio.connect(SERVER_URL)
time.sleep(2)
