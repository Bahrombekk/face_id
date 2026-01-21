# faceid/tests/test_face_recognizer.py
import unittest
from unittest.mock import patch, Mock
from ..recognition.face_recognizer import FaceRecognizer
from ..config.config import Config
import numpy as np
class TestFaceRecognizer(unittest.TestCase):
    def setUp(self):
        self.recognizer = FaceRecognizer()

    @patch('cv2.VideoCapture')
    def test_start_recognition_success(self, mock_cap):
        mock_cap.return_value.isOpened.return_value = True
        mock_cap.return_value.read.return_value = (True, np.zeros((480, 640, 3), dtype=np.uint8))
        
        with patch('cv2.imshow') as mock_imshow, patch('cv2.waitKey') as mock_waitkey:
            mock_waitkey.return_value = ord('q')  # Chiqish tugmasi
            self.recognizer.start_recognition()

    def test_compare_face(self):
        test_encoding = np.random.rand(512)
        self.recognizer.user_encodings = {"test_user": [test_encoding]}
        user_id, score = self.recognizer.compare_face(test_encoding)
        self.assertEqual(user_id, "test_user")
        self.assertGreater(score, 0.9)  # To'liq moslik uchun yuqori o'xshashlik taxmin qilinadi

if __name__ == "__main__":
    unittest.main()