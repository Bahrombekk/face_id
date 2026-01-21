import os
import json
import re
import requests
from urllib.parse import urlparse

with open("/response.json", "r", encoding="utf-8") as f:
    data = json.load(f)

output_dir = "photos"
os.makedirs(output_dir, exist_ok=True)

def clean_name(name: str) -> str:
    name = re.sub(r'[\\/:*?"<>|]', "", name)
    name = re.sub(r"\s+", "_", name)
    return name

for item in data:
    photo_url = item.get("photo")
    full_name_raw = item.get("full_name")

    if not photo_url or "favicon" in photo_url.lower():
        print(f"⏭ O‘tkazildi (noto‘g‘ri rasm): {photo_url}")
        continue

    try:
        full_name = clean_name(full_name_raw)
        ext = os.path.splitext(urlparse(photo_url).path)[1] or ".jpg"
        file_path = os.path.join(output_dir, f"{full_name}{ext}")

        response = requests.get(photo_url, stream=True, timeout=20)

        if response.status_code != 200:
            print(f"❌ Yuklanmadi [{response.status_code}]: {photo_url}")
            continue

        with open(file_path, "wb") as f:
            for chunk in response.iter_content(8192):
                if chunk:
                    f.write(chunk)

        print(f"✅ Saqlandi: {file_path}")

    except Exception as e:
        print(f"⚠️ Xato: {photo_url} → {e}")
