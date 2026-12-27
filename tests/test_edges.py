import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cv2
import numpy as np
from PIL import Image
from edges import refine


class EdgeTests(unittest.TestCase):
    def test_controls_change_alpha(self):
        image = Image.new("RGBA", (300, 200), (120, 130, 140, 255))
        mask = np.tile(np.linspace(0, 1, 100, dtype=np.float32), (100, 1))
        outputs = [
            refine(image.copy(), mask, softness, shift, False, False).getchannel("A").tobytes()
            for softness, shift in [(35, 0), (8, -2), (75, 0), (35, 4)]
        ]
        self.assertEqual(len(set(outputs)), 4)

    def test_preserves_existing_transparency(self):
        image = Image.new("RGBA", (100, 100), (100, 120, 140, 80))
        mask = np.ones((32, 32), dtype=np.float32)
        alpha = refine(image, mask, clean_color=False).getchannel("A")
        self.assertLessEqual(alpha.getextrema()[1], 80)

    def test_guidance_improves_blurred_synthetic_edge(self):
        truth = np.zeros((600, 800), np.uint8)
        cv2.circle(truth, (400, 300), 180, 255, -1, cv2.LINE_AA)
        rgb = np.empty((600, 800, 3), np.uint8)
        rgb[:] = [65, 155, 205]
        rgb[truth > 127] = [210, 65, 35]
        mask = cv2.resize(cv2.GaussianBlur(truth.astype(np.float32) / 255, (0, 0), 5), (200, 150))
        band = (cv2.dilate(truth, np.ones((25, 25), np.uint8)) > 0) & (cv2.erode(truth, np.ones((25, 25), np.uint8)) < 255)
        errors = []
        for guided in (False, True):
            output = refine(Image.fromarray(rgb).convert("RGBA"), mask, 35, 0, guided, False)
            alpha = np.asarray(output.getchannel("A")).astype(float) / 255
            errors.append(np.abs(alpha - truth / 255)[band].mean())
        self.assertLess(errors[1], errors[0])


if __name__ == "__main__":
    unittest.main()
