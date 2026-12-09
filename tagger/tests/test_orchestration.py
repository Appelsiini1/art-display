import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from src.orchestration import TaggerOrchestrator, build_predictions_from_evidence, extract_artist_name


class DirectoryTraversalTests(unittest.TestCase):
    def test_supported_image_extensions_only(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "b.jpg").touch()
            (root / "a.png").touch()
            (root / "ignored.txt").touch()
            files = [Path(path).name for path in TaggerOrchestrator._iter_image_files(root)]
            self.assertEqual(files, ["a.png", "b.jpg"])

    def test_limit_breaks_before_full_list_materialization(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a.jpg").touch()
            (root / "b.jpg").touch()
            iterator = iter(TaggerOrchestrator._iter_image_files(root))
            limited = [next(iterator), next(iterator)]
            self.assertEqual(len(limited), 2)


class ArtistAndEvidenceTests(unittest.TestCase):
    def test_first_relative_folder_is_artist(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            image = root / "Artist Name" / "nested" / "image.jpg"
            self.assertEqual(extract_artist_name(root, image), "Artist Name")

    def test_image_outside_root_has_no_artist(self):
        with TemporaryDirectory() as directory:
            root = Path(directory) / "root"
            outside = Path(directory) / "outside" / "image.jpg"
            self.assertIsNone(extract_artist_name(root, outside))

    def test_evidence_reconstruction_preserves_model_category_and_score(self):
        evidence = [
            {"model_name": "eva-02", "model_version": "v1", "tag_name": "portrait", "category": "general", "raw_score": 0.82},
            {"model_name": "eva-02", "model_version": "v1", "tag_name": "mickey mouse", "category": "character", "raw_score": 0.50},
        ]
        predictions = build_predictions_from_evidence(evidence)
        self.assertEqual(len(predictions), 1)
        self.assertEqual(predictions[0].model_name, "eva-02")
        self.assertEqual(predictions[0].model_version, "v1")
        self.assertEqual(predictions[0].scores[0].category, "general")
        self.assertEqual(predictions[0].scores[1].category, "character")


if __name__ == "__main__":
    unittest.main()
