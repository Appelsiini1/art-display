import re
from collections import defaultdict
from typing import Iterable, Mapping

from .models import ModelPrediction, TagScore

_ALIAS_MAP = {
    "selfie": "portrait",
    "person": "portrait",
    "portraiture": "portrait",
    "drawing": "illustration",
    "illustration": "illustration",
    "concept-art": "illustration",
    "anime": "illustration",
    "photo": "photo",
    "landscape": "landscape",
    "nature": "landscape",
}


def canonicalize_tag(tag_name: str) -> str:
    raw = (tag_name or "unknown").strip().lower()
    normalized = re.sub(r"[^a-z0-9]+", "-", raw).strip("-")
    if not normalized:
        return "unknown"
    return _ALIAS_MAP.get(normalized, normalized)


def merge_scores(
    model_outputs: Iterable[ModelPrediction],
    weights: Mapping[str, float] | None = None,
    thresholds: Mapping[tuple[str, str], float] | None = None,
) -> list[tuple[str, float, str, list[str]]]:
    weights = weights or {}
    thresholds = thresholds or {}
    grouped: dict[tuple[str, str], list[tuple[str, float]]] = defaultdict(list)

    for result in model_outputs:
        model_name = result.model_name
        for item in result.scores:
            if isinstance(item, TagScore):
                tag_name = item.tag_name
                raw_score = float(item.score)
                category = item.category
            else:
                tag_name, raw_score = item
                category = "general"

            if model_name == "joytag" and category == "rating":
                continue

            threshold = thresholds.get(
                (model_name, category),
                0.35 if category != "character" else 0.45,
            )
            if raw_score < threshold:
                continue

            canonical = canonicalize_tag(tag_name)
            grouped[(canonical, category)].append((model_name, raw_score))

    merged: list[tuple[str, float, str, list[str]]] = []
    for (canonical, category), evidence in grouped.items():
        if category == "rating":
            evidence = [(model_name, score) for model_name, score in evidence if model_name == "eva-02"]
        if not evidence:
            continue

        total_weight = sum(max(0.0, float(weights.get(model_name, 0.5))) for model_name, _ in evidence)
        if total_weight <= 0:
            continue
        weighted_score = sum(
            raw_score * max(0.0, float(weights.get(model_name, 0.5)))
            for model_name, raw_score in evidence
        ) / total_weight
        source_models = sorted({model_name for model_name, _ in evidence})
        merged.append((canonical, weighted_score, category, source_models))

    return sorted(merged, key=lambda item: (item[2] != "rating", -item[1], item[0]))


def prepare_approved_tags(
    model_outputs: Iterable[ModelPrediction],
    weights: Mapping[str, float] | None = None,
    thresholds: Mapping[tuple[str, str], float] | None = None,
) -> list[tuple[str, float, str, list[str]]]:
    merged = merge_scores(model_outputs, weights, thresholds)
    ratings = [item for item in merged if item[2] == "rating"]
    non_ratings = [item for item in merged if item[2] != "rating"]
    if ratings:
        non_ratings.append(ratings[0])
    return non_ratings
