## Context

The tagger foundation already separates orchestration, model runners, transformation, and persistence. The current implementation uses placeholder EVA-02 and JoyTag runners, records raw scores, but merges them by summing scores and applies one global confidence threshold. The POC establishes real WD14/EVA-02 and JoyTag preprocessing, output vocabularies, and category handling.

The tagger receives the image root as `TAGGER_IMAGE_ROOT`. Artist identity can be resolved from the first relative path segment. This is consistent with the scanner's existing `artist` concept while remaining independent of scanner-owned records.

## Goals / Non-Goals

**Goals:**

- Replace placeholder runners with production-capable inference.
- Retain every raw model score and category.
- Apply model-specific thresholds for general and character categories, while handling ratings only through EVA-02.
- Merge accepted evidence using normalized weighted averages.
- Centralize profiles and exact artist-folder assignments for frontend editing.
- Keep model, profile, threshold, and weight provenance attached to decisions.

**Non-Goals:**

- Automatically classify each image as 2D or IRL.
- Automatically infer artist profiles from image content or folder metadata.
- Implement parallel model inference in this change.
- Replace or duplicate scanner artist extraction as the authoritative filesystem index.
- Guarantee learned or calibrated weights; initial weights remain administrator-selected configuration.

## Decisions

### Decision: Store raw evidence and separately recompute approvals

Every model score is stored with model name, model version, category, canonical tag, rank, and raw value. Thresholding and weighted merging occur after evidence persistence and produce a separate approved-tag set.

Rationale:

- Threshold and weight changes do not require model reruns.
- Raw evidence remains useful for debugging and future recalibration.
- The POC's `scores` behavior can be expanded without reducing model information.

Alternatives considered:

- Store only threshold-passing scores. Rejected because it prevents re-thresholding and hides useful evidence.
- Store only approved tags. Rejected because it breaks model comparison and provenance.

### Decision: Use category and model threshold profiles

Threshold configuration is keyed by model name/version and category: `general`, `character`, and, for EVA-02, `rating`. JoyTag ratings are ignored rather than evaluated or merged. A missing general or character threshold falls back to the centralized default for that category.

Rationale:

- EVA-02 and JoyTag produce different score distributions.
- Character tags and ratings have different expected behavior from general tags.
- Versioned thresholds remain stable when model versions change.

Alternatives considered:

- One global threshold. Rejected because it cannot represent category or model differences.
- Threshold values embedded in runner code. Rejected because they cannot be tuned through configuration or a frontend.

### Decision: Weighted average over accepted evidence

For a canonical tag, the final score is the weighted average of model scores that pass their model/category threshold:

```text
weighted_score = sum(score_i * weight_i) / sum(weight_i)
```

Missing or rejected model scores do not become `0.0` participants. The selected profile may still cover a model omitted by configuration; a supported model result with no passing score is absent from that tag's merge.

Rationale:

- Weighted averages remain between `0` and `1`.
- They allow artist profiles to express EVA-02 or JoyTag strength.
- The same result remains understandable through audit data.

Alternatives considered:

- Sum scores. Rejected because merged scores exceed `1.0` and are not calibrated confidence values.
- Plain average. Rejected because it cannot represent known model strengths.
- Automatic image classification. Rejected as the initial scope; artist profiles provide a more reliable manual signal.

### Decision: Use centralized profiles with exact artist assignments

Store reusable profiles containing per-model weights. Store exact first-relative-folder-name assignments separately. Unassigned artists use a central default/balanced profile.

Rationale:

- Profiles are editable by a frontend and can be shared between artists.
- Exact folder matching avoids ambiguous normalization.
- Mixed artists can be assigned to the profile representing their dominant output domain.

Schema direction:

```text
tagger_profiles
  id
  name
  is_default
  updated_at

tagger_profile_model_weights
  profile_id
  model_name
  model_version
  weight

tagger_artist_profiles
  artist_name
  profile_id
  updated_at

tagger_model_threshold_profiles
  model_name
  model_version
  category
  threshold
```

Alternatives considered:

- Store weights directly on each artist. Rejected because it duplicates configuration and makes centralized tuning harder.
- Infer profiles from folder depth or normalized names. Rejected because exact folder discovery and exact matching are explicitly desired.

### Decision: Resolve artist once from the tagger root

For every image, resolve the relative path from `TAGGER_IMAGE_ROOT` and take the first path segment. Descendant directories do not affect artist resolution. Load the profile map once per run and retain the resolved artist/profile/weight source as provenance.

Rationale:

- This matches the user's folder hierarchy and scanner semantics.
- It avoids repeated filesystem or database lookups for nested folders.
- It keeps processing behavior stable across nested layouts.

Alternatives considered:

- Match `Artist Archive` or a configured regex. Rejected for profile assignment; first-relative-folder semantics are the explicit contract.
- Reuse scanner database artist values. Rejected as a dependency because tagger roots and scanner catalog state may differ.

### Decision: Discover folders automatically; assign profiles manually

At startup or first initialization, the tagger will enumerate exact first-level folders below `TAGGER_IMAGE_ROOT` and persist their discovered names. The tagger will not guess whether an artist produces 2D or IRL work.

Unassigned discovered artists use the centralized default/balanced profile. An administrator manually assigns exact folder names to centralized profiles through the frontend. New folders discovered later remain unassigned until they are explicitly configured.

Rationale:

- Discovery removes the need to seed a folder list manually.
- Profile assignment remains a deliberate human decision because it expresses domain strength and cannot be inferred reliably from folder names alone.
- Exact folder names make frontend choices and runtime lookup consistent.

Alternatives considered:

- Manual entry of every artist. Rejected because the filesystem already provides a complete exact folder list.
- Automatic domain inference. Rejected because folder names do not reliably encode the art type.

### Decision: Add configuration APIs or a tagger configuration boundary

Artist discovery and profile/assignment updates need a frontend-facing API. The server may expose read/write endpoints backed by tagger-owned tables, or an equivalent dedicated configuration process may own these operations.

Rationale:

- The tagger-owned schema should remain explicit.
- Frontend editing requires exact artist names and profile records.
- The API can mediate access without letting the server own the tagger schema.

Alternatives considered:

- Environment-only configuration. Rejected because frontend edits and exact discovered folders are required.
- Put profile tables in server-owned `metadata`. Rejected because it blurs service ownership and mixing JSON/configuration rows would make lifecycle and evolution brittle.

### Decision: Recalculate ratings independently

Keep only the highest-approved EVA-02 rating for each image, while retaining every raw EVA-02 rating score in evidence. JoyTag rating-like output is excluded from rating processing. Character and general labels remain independent candidates.

Rationale:

- It follows the POC behavior for ratings.
- It prevents multiple mutually exclusive rating labels from becoming approved tags.
- Raw rating scores remain available for debugging and future policy changes.

## Risks / Trade-offs

- [JoyTag and EVA-02 model assets may need substantial disk, memory, or GPU capacity] → Mitigation: preserve serial execution, reuse loaded runners, and keep CPU-safe and ROCm deployment paths explicit.
- [Large raw score vocabularies may create substantial database growth] → Mitigation: use model-run and score indexes, batch inserts, and retain one evidence row per model label for auditability.
- [Versioned thresholds or weights may become miscalibrated] → Mitigation: store model version and profile provenance so changes are traceable and raw evidence can be recomputed.
- [Exact folder names may contain duplicates, Unicode, or path-encoding differences] → Mitigation: expose the exact filesystem names and enforce deterministic UTF-8/database matching without normalization guesses.
- [A renamed artist folder may orphan an assignment] → Mitigation: show missing and unassigned folders separately and keep old assignment rows until an explicit cleanup policy is implemented.
- [A profile update may change historical approved decisions without being obvious] → Mitigation: preserve historical model evidence and store the profile/weights used for each recalculation or run.

## Migration Plan

1. Extend the tagger-owned schema with profile, artist assignment, threshold, and provenance records.
2. Replace placeholder runners with real EVA-02 and JoyTag implementations and category mappings.
3. Seed a default/balanced profile and safe per-model category thresholds.
4. Discover exact first-level artist folders and create unassigned or default assignments.
5. Wire the weighted merge and separate approved-tag persistence into orchestration.
6. Add frontend-facing profile and artist configuration APIs and UI controls.
7. Reprocess a limited image set to validate model loading, evidence volume, thresholds, and weighted output.

Rollback strategy:

- Keep raw model evidence and the existing approved-tag table intact.
- Disable real runner activation through configuration if model loading fails.
- Revert profile/threshold changes to the default configuration without deleting model evidence or image records.

## Open Questions

None for the initial implementation. Automatic image-domain classification and learned weights remain future enhancements. The existing POC implementation must be checked for JoyTag character-label support before deciding whether character metadata is complete or requires a label-vocabulary mapping.
