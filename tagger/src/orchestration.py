from __future__ import annotations

import logging
from pathlib import Path

from .config import TaggerSettings
from .db import (
    ensure_image_record,
    get_model_threshold,
    get_profile_weights,
    initialize_database,
    record_approved_tags,
    record_model_run,
    record_model_scores,
    record_discovered_artists,
    resolve_artist_profile,
    update_image_profile,
    load_raw_evidence,
    list_tagged_images,
    replace_approved_tags,
    has_model_run,
)
from .models import get_model_runners, ModelPrediction, TagScore
from .transform import prepare_approved_tags

LOGGER = logging.getLogger(__name__)
SUPPORTED_IMAGE_EXTENSIONS = {".bmp", ".gif", ".jpeg", ".jpg", ".png", ".tif", ".tiff", ".webp"}


class TaggerOrchestrator:
    def __init__(self, settings: TaggerSettings) -> None:
        self.settings = settings
        self.model_runners = get_model_runners(settings.model_names)

    def process_directory(self, root: str | Path | None = None, limit: int | None = None) -> list[str]:
        target_root = Path(root or self.settings.image_root)
        logging.debug("Processing directory: %s", target_root)

        if not target_root.exists():
            raise FileNotFoundError(f"Tagger image root does not exist: {target_root}")

        if self.settings.execution_mode != "serial":
            raise NotImplementedError(
                "Parallel execution is intentionally disabled in the foundation release. "
                "The default serial mode is selected to keep CPU and GPU load within the system budget."
            )

        if limit is not None:
            if limit < 0:
                raise ValueError("Limit must be zero or a positive integer.")
            if limit == 0:
                limit = None

        initialized = []
        processed_count = 0

        for image_path in self._iter_image_files(target_root):
            if limit is not None and processed_count >= limit:
                break
            initialized.append(self.process_image(image_path))
            processed_count += 1

        return initialized

    def process_image(self, image_path: str) -> str:
        logging.debug("Processing image: %s", image_path)
        root = Path(self.settings.image_root)
        artist_name = extract_artist_name(self.settings.image_root, image_path)

        profile = resolve_artist_profile(artist_name, database_url=self.settings.database_url)
        image_id = ensure_image_record(image_path, database_url=self.settings.database_url)
        update_image_profile(
            image_id,
            artist_name,
            profile["profile_id"],
            database_url=self.settings.database_url,
        )
        combined_outputs = []
        weights: dict[str, float] = {}
        thresholds: dict[tuple[str, str], float] = {}
        for runner in self.model_runners:
            if has_model_run(image_id, runner.name, runner.version, database_url=self.settings.database_url):
                LOGGER.debug("Skipping existing %s/%s evidence for '%s'", runner.name, runner.version, image_path)
                retained = load_raw_evidence(image_id, database_url=self.settings.database_url)
                scores = tuple(
                    TagScore(row["tag_name"], row["raw_score"], row["category"])
                    for row in retained
                    if row["model_name"] == runner.name and row["model_version"] == runner.version
                )
                if scores:
                    combined_outputs.append(ModelPrediction(runner.name, runner.version, scores))
                    model_weight = 0.5
                    if profile["profile_id"]:
                        model_weight = get_profile_weights(
                            str(profile["profile_id"]), runner.name, runner.version,
                            database_url=self.settings.database_url,
                        )
                    weights[runner.name] = model_weight
                    for category in ("general", "character", "rating"):
                        if runner.name == "joytag" and category == "rating":
                            continue
                        thresholds[(runner.name, category)] = get_model_threshold(
                            runner.name, runner.version, category,
                            database_url=self.settings.database_url,
                        )
                continue
            prediction = runner.run(image_path)
            if not prediction.success:
                LOGGER.warning("Model '%s' failed for '%s': %s", prediction.model_name, image_path, prediction.error)
                continue

            model_weight = 0.5
            if profile["profile_id"]:
                model_weight = get_profile_weights(
                    str(profile["profile_id"]),
                    prediction.model_name,
                    prediction.model_version,
                    database_url=self.settings.database_url,
                )
            weights[prediction.model_name] = model_weight

            model_thresholds: dict[str, float] = {}
            for category in ("general", "character", "rating"):
                if prediction.model_name == "joytag" and category == "rating":
                    continue
                threshold = get_model_threshold(
                    prediction.model_name,
                    prediction.model_version,
                    category,
                    database_url=self.settings.database_url,
                )
                thresholds[(prediction.model_name, category)] = threshold
                model_thresholds[category] = threshold

            run_id = record_model_run(
                image_id=image_id,
                model_name=prediction.model_name,
                model_version=prediction.model_version,
                execution_mode=self.settings.execution_mode,
                artist_name=artist_name,
                profile_name=profile["profile_name"],
                weight_source=profile["weight_source"],
                weights={prediction.model_name: model_weight},
                thresholds=model_thresholds,
                database_url=self.settings.database_url,
            )
            record_model_scores(run_id, prediction.scores, database_url=self.settings.database_url)
            combined_outputs.append(prediction)

        decisions = prepare_approved_tags(combined_outputs, weights, thresholds)
        filtered_decisions = [
            (tag_name, score, category, source_models)
            for tag_name, score, category, source_models in decisions
        ]

        if filtered_decisions:
            replace_approved_tags(
                image_id,
                [(tag_name, score, source_models) for tag_name, score, _, source_models in filtered_decisions],
                database_url=self.settings.database_url,
            )
        LOGGER.info("Processed '%s' -> %s", image_path, filtered_decisions)
        return image_id

    def recalculate_directory(self, limit: int | None = None) -> list[str]:
        recounted: list[str] = []
        for image in list_tagged_images(limit=limit, database_url=self.settings.database_url):
            evidence = load_raw_evidence(image["id"], database_url=self.settings.database_url)
            predictions = build_predictions_from_evidence(evidence)

            artist_name = image["artist_name"]
            profile = resolve_artist_profile(artist_name, database_url=self.settings.database_url)
            weights: dict[str, float] = {}
            thresholds: dict[tuple[str, str], float] = {}
            for prediction in predictions:
                if profile["profile_id"]:
                    weights[prediction.model_name] = get_profile_weights(
                        str(profile["profile_id"]),
                        prediction.model_name,
                        prediction.model_version,
                        database_url=self.settings.database_url,
                    )
                else:
                    weights[prediction.model_name] = 0.5
                for category in ("general", "character", "rating"):
                    if prediction.model_name == "joytag" and category == "rating":
                        continue
                    thresholds[(prediction.model_name, category)] = get_model_threshold(
                        prediction.model_name,
                        prediction.model_version,
                        category,
                        database_url=self.settings.database_url,
                    )

            decisions = prepare_approved_tags(predictions, weights, thresholds)
            replace_approved_tags(
                image["id"],
                [(tag_name, score, source_models) for tag_name, score, _, source_models in decisions],
                database_url=self.settings.database_url,
            )
            recounted.append(image["id"])
        return recounted

    @staticmethod
    def _iter_image_files(root: Path):
        import os

        for directory, directory_names, file_names in os.walk(root):
            directory_names.sort()
            for file_name in sorted(file_names):
                file_path = Path(directory) / file_name
                if file_path.suffix.lower() in SUPPORTED_IMAGE_EXTENSIONS:
                    logging.debug("Found image file: %s", file_path)
                    yield str(file_path)


def bootstrap_tagger(settings: TaggerSettings) -> TaggerOrchestrator:
    initialize_database(settings.database_url)
    root = Path(settings.image_root)
    if root.exists():
        artist_names = sorted(entry.name for entry in root.iterdir() if entry.is_dir())
        record_discovered_artists(artist_names, database_url=settings.database_url)
    return TaggerOrchestrator(settings)


def extract_artist_name(root: str | Path, image_path: str | Path) -> str | None:
    try:
        relative = Path(image_path).resolve().relative_to(Path(root).resolve())
    except ValueError:
        return None
    return relative.parts[0] if len(relative.parts) > 1 else None


def build_predictions_from_evidence(evidence: list[dict]) -> tuple[ModelPrediction, ...]:
    grouped: dict[tuple[str, str], list[TagScore]] = {}
    for row in evidence:
        key = (row["model_name"], row["model_version"])
        grouped.setdefault(key, []).append(
            TagScore(row["tag_name"], float(row["raw_score"]), row["category"])
        )
    return tuple(
        ModelPrediction(model_name, model_version, tuple(scores))
        for (model_name, model_version), scores in grouped.items()
    )
