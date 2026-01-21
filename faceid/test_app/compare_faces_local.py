import cv2
import numpy as np
import sys
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from faceid.config.config import Config
from faceid.encoder.models.face_encoder import FaceEncoder

def cosine(a, b):
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))

def largest_face(faces):
    return max(
        faces,
        key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1])
    )

def get_embedding(encoder, image_path):
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"Rasm o‘qilmadi: {image_path}")

    faces = encoder.app.get(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    if not faces:
        raise ValueError(f"Face topilmadi: {image_path}")

    return largest_face(faces).embedding

def verdict_from_similarity(sim):
    if sim >= 0.6:
        return "SAME_PERSON"
    elif sim >= 0.45:
        return "LIKELY_SAME"
    elif sim >= 0.3:
        return "UNCERTAIN"
    else:
        return "DIFFERENT_PERSON"

def main(img1, img2):
    config = Config()
    encoder = FaceEncoder(
        model_name=config.INSIGHTFACE_MODEL,
        det_size=config.DETECTION_SIZE,
        det_thresh=config.DETECTION_THRESHOLD
    )

    emb1 = get_embedding(encoder, img1)
    emb2 = get_embedding(encoder, img2)

    similarity = cosine(emb1, emb2)
    similarity_percent = (similarity + 1) / 2 * 100
    verdict = verdict_from_similarity(similarity)

    print("\n========== FACE COMPARE RESULT ==========")
    print(f"Image 1: {img1}")
    print(f"Image 2: {img2}")
    print("-----------------------------------------")
    print(f"Cosine similarity : {similarity:.4f}")
    print(f"Similarity percent: {similarity_percent:.2f}%")
    print(f"Verdict           : {verdict}")
    print("=========================================\n")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Foydalanish:")
        print("python compare_faces_local.py image1.jpg image2.jpg")
        sys.exit(1)

    main(sys.argv[1], sys.argv[2])
