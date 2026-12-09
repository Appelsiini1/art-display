import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from src.models import Eva02Runner, JoyTagRunner, get_model_runners


class ModelRunnerTests(unittest.TestCase):
    def test_eva_categories(self):
        self.assertEqual(Eva02Runner._category(4, "mickey mouse"), "character")
        self.assertEqual(Eva02Runner._category(9, "rating:safe"), "rating")
        self.assertEqual(Eva02Runner._category(0, "portrait"), "general")

    def test_runner_selection_rejects_unknown_models(self):
        runners = get_model_runners(("eva-02", "joytag"))
        self.assertEqual([runner.name for runner in runners], ["eva-02", "joytag"])
        with self.assertRaises(ValueError):
            get_model_runners(("unknown-model",))

    def test_unreadable_eva_image_returns_failed_prediction(self):
        runner = Eva02Runner()
        runner._load = lambda: None
        with TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.png"
            prediction = runner.run(str(missing))
        self.assertFalse(prediction.success)
        self.assertEqual(prediction.scores, ())

    def test_unreadable_joytag_image_returns_failed_prediction(self):
        runner = JoyTagRunner()
        runner._load = lambda: None
        with TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.png"
            prediction = runner.run(str(missing))
        self.assertFalse(prediction.success)
        self.assertEqual(prediction.scores, ())


if __name__ == "__main__":
    unittest.main()
