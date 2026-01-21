import base64
import json
import requests
import os

BASE_URL = "http://localhost:8000"

# =========================
# UTILS
# =========================

def img64(path):
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    with open(path, "rb") as f:
        return "data:image/jpeg;base64," + base64.b64encode(f.read()).decode()

def safe_json(response):
    try:
        return response.json()
    except Exception:
        return {
            "status_code": response.status_code,
            "raw_response": response.text
        }

# =========================
# ADD FACE
# =========================
def enroll_single(user_id, image_path):
    r = requests.post(
        f"{BASE_URL}/api/enroll/single",
        json={
            "user_id": user_id,
            "image": img64(image_path)
        }
    )
    return safe_json(r)

# =========================
# BASIC
# =========================

def health():
    r = requests.get(f"{BASE_URL}/api/health")
    return safe_json(r)

def get_mode():
    r = requests.get(f"{BASE_URL}/api/mode")
    return safe_json(r)

def set_mode(realtime: bool):
    r = requests.post(
        f"{BASE_URL}/api/mode",
        json={"realtime_mode": realtime}
    )
    return safe_json(r)

# =========================
# EMOTION
# =========================

def analyze_emotion(image_path):
    r = requests.post(
        f"{BASE_URL}/api/analyze-emotion",
        json={"image": img64(image_path)}
    )
    return safe_json(r)



# =========================
# ENROLL
# =========================

def enroll_from_json(json_path):
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    r = requests.post(
        f"{BASE_URL}/api/enroll/from-json",
        json=data
    )
    return safe_json(r)

def enroll_from_folder(folder_path):
    r = requests.post(
        f"{BASE_URL}/api/enroll/from-folder",
        json={"folder_path": folder_path}
    )
    return safe_json(r)

# =========================
# RECOGNITION
# =========================

def recognize(image_path):
    r = requests.post(
        f"{BASE_URL}/api/recognize",
        json={"image": img64(image_path)}
    )
    return safe_json(r)

def check_face(image_path):
    r = requests.post(
        f"{BASE_URL}/api/check-face",
        json={"image": img64(image_path)}
    )
    return safe_json(r)

# =========================
# COMPARE
# =========================

def compare_faces(img1, img2):
    r = requests.post(
        f"{BASE_URL}/api/compare-faces",
        json={
            "image1": img64(img1),
            "image2": img64(img2)
        }
    )
    return safe_json(r)

# =========================
# USERS / STATS
# =========================

def users():
    r = requests.get(f"{BASE_URL}/api/users")
    return safe_json(r)

def stats():
    r = requests.get(f"{BASE_URL}/api/stats")
    return safe_json(r)

def delete_user(user_id):
    r = requests.delete(
        f"{BASE_URL}/api/users/{user_id}"
    )
    return safe_json(r)

# =========================
# DATASET CLEAN
# =========================

def clear_datasets():
    r = requests.post(f"{BASE_URL}/api/clear-datasets")
    return safe_json(r)

# =========================
# BAZA CLEAN
# =========================

def clear_database(confirm: bool = False):
    r = requests.post(
        f"{BASE_URL}/api/clear-database",
        json={"confirm": confirm}
    )
    return safe_json(r)

# =========================
# MAIN (TEST)
# =========================

if __name__ == "__main__":

    # =========================
    # BASIC HEALTH & MODE
    # =========================
    #print("HEALTH:", health())
    #print("CURRENT MODE:", get_mode())

    # HTTP mode (realtime OFF)
    #print("SET MODE:", set_mode(False))

    # =========================
    # ADD FACE
    # =========================
    #print(enroll_single(
    #    "Bahrom01",
    #    "/home/bahrombek/Downloads/Telegram Desktop/face_recognition_backup_full/photo_2025-03-07_14-49-33.jpg"
    #))

    # =========================
    # TEST IMAGES (LOCAL FILES)
    # =========================
    test_image = "/Users/sunnatulloganiev/Desktop/test.jpg"
    test_image_2 = "/home/bahrombek/Downloads/Telegram Desktop/face_recognition_backup_full/faceid/config/data/dataset/Bahrom/chap.jpg"

    # =========================
    # RECOGNIZE (HTTP)
    # =========================
    print("\n--- RECOGNIZE ---")
    print(recognize(test_image))

    # =========================
    # COMPARE TWO FACES
    # =========================
    #print("\n--- COMPARE TWO FACES ---")
    #print(compare_faces(test_image, test_image_2))

    # =========================
    # CHECK FACE (EXISTS / NOT)
    # =========================
    # print("\n--- CHECK FACE ---")
    #print(check_face(test_image))

    # =========================
    # ENROLL FROM JSON (URL LIST)
    # =========================
    # users.json format:
    # [
    #   { "full_name": "User Name", "photo": "https://..." }
    # ]
    # print("\n--- ENROLL FROM JSON ---")
    # print(enroll_from_json("/Users/sunnatulloganiev/Desktop/response.json"))

    # =========================
    # ENROLL FROM FOLDER
    # =========================
    # Folder structure:
    # /faces/
    #   User One.jpg
    #   User Two.png
    #print("\n--- ENROLL FROM FOLDER ---")
    #print(enroll_from_folder("/home/bahrombek/Downloads/Telegram Desktop/face_recognition_backup_full/faceid/photos"))

    # =========================
    # USERS LIST
    # =========================
    #print("\n--- USERS ---")
    #print(users())

    # =========================
    # STATS
    # =========================
    print("\n--- STATS ---")
    print(stats())

    # =========================
    # DELETE USER
    # =========================
    #print("\n--- DELETE USER ---")
    #print(delete_user("Bahrom"))

    # =========================
    # CLEAR DATASET FOLDERS
    # (dataset / aligned_dataset)
    # =========================
    #print("\n--- CLEAR DATASETS ---")
    #print(clear_datasets())

    # =========================
    # REALTIME MODE (WEBSOCKET)
    # =========================
    # print("SET MODE:", set_mode(True))
    # Realtime test alohida websocket client bilan qilinadi

    #print("\n--- BAZA CLEAR DATA ---")
    #print(clear_database(True))

    # =========================
    # EMOTION ANALYZE
    # =========================
    print("\n--- EMOTION ---")
    print(analyze_emotion(
       test_image
    ))

