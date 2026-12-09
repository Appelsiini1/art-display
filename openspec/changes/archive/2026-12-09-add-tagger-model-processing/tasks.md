## 1. Database and Configuration Foundation

- [x] 1.1 Extend the tagger-owned schema with centralized profiles, profile model weights, exact artist assignments, category thresholds, and decision provenance.
- [x] 1.2 Add database operations for creating, listing, updating, and deleting tagger profiles and artist assignments.
- [x] 1.3 Add database operations for model/category thresholds and version-aware model weight lookup.
- [x] 1.4 Seed a default balanced profile and safe initial thresholds for EVA-02 and JoyTag; seed JoyTag only for general and character categories.
- [x] 1.5 Replace or preserve the global minimum-confidence setting with an explicit migration fallback that is not the primary runtime contract.

## 2. Real Model Runners

- [x] 2.1 Implement EVA-02 model loading, preprocessing, label-vocabulary loading, and full-score inference.
- [x] 2.2 Implement JoyTag model loading, preprocessing, label-vocabulary loading, and full-score inference using the vendored `joytag_models.py` implementation.
- [x] 2.3 Attach model name, model version, and category metadata to every model prediction.
- [x] 2.4 Add unreadable-image handling that records failure state without fabricating evidence or approved tags.
- [x] 2.5 Add model resource reuse and serial execution behavior for directory runs.

## 3. Artist and Profile Resolution

- [x] 3.1 Implement first-folder-relative artist extraction from the configured tagger image root.
- [x] 3.2 Implement exact artist-name profile lookup with the default balanced profile as fallback for discovered-but-unassigned artists.
- [x] 3.3 Discover exact first-level artist folders automatically during startup or initialization, persist their names, and expose unassigned folders for manual frontend profile assignment.
- [x] 3.4 Add profile, artist, model weight, and weight-source provenance to each processing decision.

## 4. Thresholding and Weighted Merge

- [x] 4.1 Update tag canonicalization and category preservation for general, character, and rating labels.
- [x] 4.2 Implement model-specific and category-specific threshold evaluation.
- [x] 4.3 Implement normalized weighted-average merging for canonical tags with accepted evidence.
- [x] 4.4 Independently approve general and character tags and select only the highest-approved EVA-02 rating, ignoring JoyTag rating-like output.
- [x] 4.5 Keep every raw model score unchanged when thresholds or weights are recalculated.

## 5. Persistence and Reprocessing

- [x] 5.1 Persist complete raw model scores, category, canonical tag, rank, model version, and run provenance.
- [x] 5.2 Replace current approved-tag source metadata with the actual participating model set.
- [x] 5.3 Add a recalculation path that regenerates approved tags from existing evidence and current configuration.
- [x] 5.4 Ensure reruns do not duplicate historical model evidence or approved decisions without an explicit run policy.

## 6. Frontend Configuration Boundary

- [x] 6.1 Add read APIs for profiles, exact artist assignments, discovered artist folders, thresholds, and model weights.
- [x] 6.2 Add update APIs for profile weights, threshold values, profile assignments, and exact artist reassignment.
- [x] 6.3 Add frontend controls to list discovered artists and assign each exact folder to a centralized profile.
- [x] 6.4 Add frontend controls to edit profile model weights and model/category thresholds.
- [x] 6.5 Mark unassigned folders and fallback to the balanced profile without hiding configuration errors.

## 7. Validation and Deployment

- [x] 7.1 Add focused tests for EVA-02 and JoyTag prediction metadata, unreadable images, category mapping, and EVA-02-only rating handling.
- [x] 7.2 Add focused tests for first-folder artist resolution and exact profile assignment.
- [x] 7.3 Add focused tests for category thresholds and weighted-average merge behavior.
- [x] 7.4 Add focused tests for recalculating approvals without rerunning model inference.
- [x] 7.5 Run a limited real-image sample and verify raw evidence, EVA-02 ratings, characters, general tags, and audit provenance without JoyTag rating approval.
- [x] 7.6 Validate Docker CPU and ROCm paths, model asset caching, and serial resource behavior.

## 8. Documentation

- [x] 8.1 Document EVA-02 and JoyTag runtime setup, model assets, device behavior, and serial execution expectations.
- [x] 8.2 Document `TAGGER_LIMIT`, environment overrides, CLI precedence, and zero/empty unlimited behavior.
- [x] 8.3 Document artist-folder discovery, exact first-folder matching, default-profile fallback, and manual profile assignment.
- [x] 8.4 Document centralized profile creation, model weights, category thresholds, and version-aware weight configuration.
- [x] 8.5 Document the raw-evidence and approved-tag data flow, including reprocessing from retained scores.
- [x] 8.6 Document frontend/API configuration workflows and administrator expectations for mixed-domain artists.
