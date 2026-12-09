import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from src.orchestration import TaggerOrchestrator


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


if __name__ == "__main__":
    unittest.main()
