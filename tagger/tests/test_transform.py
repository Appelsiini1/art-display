import unittest

from src.models import ModelPrediction, TagScore
from src.transform import canonicalize_tag, prepare_approved_tags


class WeightedMergeTests(unittest.TestCase):
    def test_weighted_average_uses_only_passing_evidence(self):
        eva = ModelPrediction("eva-02", "test", (
            TagScore("portrait", 0.82, "general"),
            TagScore("ignored", 0.10, "general"),
        ))
        joy = ModelPrediction("joytag", "test", (
            TagScore("portrait", 0.76, "general"),
        ))
        decisions = prepare_approved_tags(
            (eva, joy),
            weights={"eva-02": 0.7, "joytag": 0.3},
            thresholds={("eva-02", "general"): 0.35, ("joytag", "general"): 0.35},
        )
        portrait = next(item for item in decisions if item[0] == "portrait")
        self.assertAlmostEqual(portrait[1], 0.802)
        self.assertEqual(portrait[3], ["eva-02", "joytag"])

    def test_one_model_evidence_is_not_zero_weighted_by_the_other_model(self):
        eva = ModelPrediction("eva-02", "test", (TagScore("portrait", 0.82, "general"),))
        joy = ModelPrediction("joytag", "test", (TagScore("portrait", 0.20, "general"),))
        decisions = prepare_approved_tags(
            (eva, joy),
            weights={"eva-02": 0.7, "joytag": 0.3},
            thresholds={("eva-02", "general"): 0.35, ("joytag", "general"): 0.35},
        )
        portrait = next(item for item in decisions if item[0] == "portrait")
        self.assertAlmostEqual(portrait[1], 0.82)
        self.assertEqual(portrait[3], ["eva-02"])

    def test_rating_is_approved_only_from_eva02(self):
        eva = ModelPrediction("eva-02", "test", (TagScore("rating:safe", 0.90, "rating"),))
        joy = ModelPrediction("joytag", "test", (TagScore("safe", 0.99, "rating"),))
        decisions = prepare_approved_tags(
            (eva, joy),
            thresholds={("eva-02", "rating"): 0.75},
        )
        rating = [item for item in decisions if item[2] == "rating"]
        self.assertEqual(len(rating), 1)
        self.assertEqual(rating[0][0], "rating-safe")

    def test_character_uses_character_threshold(self):
        eva = ModelPrediction("eva-02", "test", (TagScore("mickey mouse", 0.50, "character"),))
        decisions = prepare_approved_tags(
            (eva,),
            thresholds={("eva-02", "character"): 0.45},
        )
        self.assertTrue(any(item[0] == "mickey-mouse" and item[2] == "character" for item in decisions))


class CanonicalizationTests(unittest.TestCase):
    def test_aliases_and_normalization(self):
        self.assertEqual(canonicalize_tag("Selfie"), "portrait")
        self.assertEqual(canonicalize_tag("Concept Art"), "illustration")


if __name__ == "__main__":
    unittest.main()
