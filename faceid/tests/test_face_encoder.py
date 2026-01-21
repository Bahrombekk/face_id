# faceid/tests/test_face_encoder.py
import unittest
from unittest.mock import patch, Mock
from ..encoder.models.face_encoder import FaceEncoder
from ..config.config import Config
import numpy as np
class TestFaceEncoder(unittest.TestCase):
    def setUp(self):
        self.encoder = FaceEncoder()

    @patch('cv2.imread')
    def test_get_face_embedding_success(self, mock_imread):
        mock_imread.return_value = np.zeros((480, 640, 3), dtype=np.uint8)
        with patch('insightface.app.FaceAnalysis.get') as mock_get:
            mock_get.return_value = [Mock(embedding=np.random.rand(512))]
            embedding = self.encoder.get_face_embedding("test.jpg")
            self.assertIsNotNone(embedding)
            self.assertEqual(embedding.shape, (512,))

    def test_preprocess_image(self):
        test_image = np.zeros((480, 640, 3), dtype=np.uint8)
        processed = self.encoder.preprocess_image(test_image)
        self.assertIsNotNone(processed)
        self.assertEqual(processed.shape, (480, 640, 3))

if __name__ == "__main__":
    unittest.main()