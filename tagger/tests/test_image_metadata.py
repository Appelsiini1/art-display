import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from src.db import get_image_metadata


class ImageMetadataTests(unittest.TestCase):
    def test_populates_hash_fingerprint_and_dimensions(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "sample.png"
            Image.new("RGB", (37, 19), (255, 0, 0)).save(path)

            metadata = get_image_metadata(str(path))
            expected_hash = hashlib.sha256(path.read_bytes()).hexdigest()

            self.assertEqual(metadata["file_hash"], expected_hash)
            self.assertEqual(metadata["fingerprint"], f"sha256:{expected_hash}")
            self.assertEqual(metadata["width"], 37)
            self.assertEqual(metadata["height"], 19)

    def test_missing_file_has_empty_optional_metadata(self):
        metadata = get_image_metadata("/definitely/missing/image.png")
        self.assertIsNone(metadata["fingerprint"])
        self.assertIsNone(metadata["file_hash"])
        self.assertIsNone(metadata["width"])
        self.assertIsNone(metadata["height"])


if __name__ == "__main__":
    unittest.main()
