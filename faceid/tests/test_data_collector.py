# faceid/tests/test_data_collector.py
import unittest
from unittest.mock import patch, Mock
from ..collector.data_collector import DataCollector
from ..config.config import Config
import numpy as np

class TestDataCollector(unittest.TestCase):
    def setUp(self):
        self.collector = DataCollector()
        self.config = Config()

    @patch('cv2.VideoCapture')
    def test_collect_user_data_success(self, mock_cap):
        mock_cap.return_value.isOpened.return_value = True
        mock_cap.return_value.read.return_value = (True, np.zeros((480, 640, 3), dtype=np.uint8))
        
        with patch('cv2.imshow') as mock_imshow, patch('cv2.waitKey') as mock_waitkey:
            mock_waitkey.return_value = 32  # SPACE tugmasi
            result = self.collector.collect_user_data("test_user")
            self.assertTrue(result)

    @patch('cv2.VideoCapture')
    def test_collect_user_data_camera_failure(self, mock_cap):
        mock_cap.return_value.isOpened.return_value = False
        result = self.collector.collect_user_data("test_user")
        self.assertFalse(result)

    def test_resize_to_640x640_preserve_quality(self):
        test_image = np.zeros((200, 300, 3), dtype=np.uint8)
        resized = self.collector.resize_to_640x640_preserve_quality(test_image)
        self.assertEqual(resized.shape, (640, 640, 3))

if __name__ == "__main__":
    unittest.main()