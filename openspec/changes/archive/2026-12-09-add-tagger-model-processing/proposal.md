## Why

The tagger database foundation is complete, but the model runners are placeholders and approval currently uses one global confidence value for all models and tag categories. The project needs real EVA-02 and JoyTag inference, category-aware thresholds, and centralized artist weighting so tagging behavior can be calibrated and edited through a frontend.

The POC demonstrates that different models require different preprocessing and expose general, character, and rating labels. The production tagger should preserve every raw model score while deriving separate approved tags, making retuning possible without rerunning inference.

## What Changes

- Replace starter EVA-02 and JoyTag runners with real batched image inference implementations based on the POC behavior.
- Preserve raw model scores and category metadata for every model run, including scores below approval thresholds.
- Add model-specific and category-specific confidence thresholds for general tags and character tags, with ratings handled only by EVA-02.
- Replace the single global confidence setting with centralized, weighted tag merging.
- Add centralized profile records that define relative EVA-02 and JoyTag weights.
- Associate exact artist folder names with profiles for first-folder-relative tagger paths.
- Add a default/balanced profile for unassigned artists and support mixed-domain artists by selecting which domain is dominant.
- Keep artist, profile, model, threshold, and weight decisions auditable per model run or image decision.
- Expose tagger configuration and artist-folder discovery through future frontend-facing APIs; **not as an image-domain classifier**.

## Capabilities

### New Capabilities

- `tagger-service/model-processing`: Defines real EVA-02 and JoyTag inference, image preprocessing, category-aware processing, raw evidence retention, and serial execution behavior.
- `tagger-service/score-calibration`: Defines model-specific thresholds, centralized artist profiles, weighted evidence merging, fallback behavior, and recalculation from retained raw scores.
- `tagger-service/profile-management`: Defines exact artist-folder discovery and persisted profile assignment suitable for frontend configuration.

### Modified Capabilities

- `tagger-service/foundation`: Extends the foundational orchestration contract to include category metadata and selected artist/profile configuration while preserving service-owned persistence boundaries.

## Impact

- Affects `tagger/src/models.py`, `tagger/src/orchestration.py`, `tagger/src/config.py`, `tagger/src/transform.py`, `tagger/src/db.py`, and the tagger entrypoint.
- Adds Python dependencies required for real model loading and inference where they are not already available.
- Extends the tagger-owned PostgreSQL schema with centralized profile, artist assignment, threshold, and decision provenance records.
- Adds server API routes or another frontend-facing configuration boundary for listing exact artist folders, profiles, and weight updates.
- Adds public frontend controls for discovering, assigning, and editing artist profiles and centralized model weights.
- Preserves the existing scanner and shared database ownership boundaries: the scanner continues to own scan records, while the tagger owns tagger configuration and scoring tables.
