## Purpose

Defines real EVA-02 and JoyTag image processing behavior for the production tagger service, including model loading, image preparation, category extraction, and raw evidence recording.

## ADDED Requirements

### Requirement: Real EVA-02 inference

The tagger SHALL run EVA-02 model inference for every configured image instead of using placeholder predictions.

#### Scenario: EVA-02 processes a readable image

- **WHEN** an image is passed to the EVA-02 runner
- **THEN** the runner returns model name, model version, and one score for each label produced by its selected model vocabulary

#### Scenario: EVA-02 receives an unreadable image

- **WHEN** image decoding fails before inference
- **THEN** the tagger records that the image could not be processed and does not create model evidence or approved tags for that attempt

### Requirement: Real JoyTag inference

The tagger SHALL run JoyTag model inference for every configured image instead of using placeholder predictions.

#### Scenario: JoyTag processes a readable image

- **WHEN** an image is passed to the JoyTag runner
- **THEN** the runner returns model name, model version, and scores using RGB-oriented JoyTag preprocessing

#### Scenario: JoyTag receives an unreadable image

- **WHEN** image decoding fails before inference
- **THEN** the tagger records that the image could not be processed and does not create model evidence or approved tags for that attempt

### Requirement: Category-aware model output

The tagger SHALL preserve model category metadata for general and character labels, and SHALL preserve rating metadata for EVA-02 only.

#### Scenario: EVA-02 model output has categories

- **WHEN** EVA-02 returns labels from the selected-tags vocabulary
- **THEN** the tagger records general, character, and rating category metadata from that vocabulary

#### Scenario: JoyTag model output has categories

- **WHEN** JoyTag returns labels
- **THEN** the tagger retains general or character metadata when character metadata is available
- **AND** the tagger does not classify JoyTag output as a production rating category

### Requirement: Serial batch-safe processing

The tagger SHALL support serial image processing and SHALL not enable unsupported parallel execution without explicit implementation controls.

#### Scenario: Serial execution is selected

- **WHEN** a directory run uses serial execution mode
- **THEN** images are processed one at a time and model resources are reused safely across runs

#### Scenario: Unsupported parallel execution is selected

- **WHEN** parallel execution mode is requested
- **THEN** the tagger fails clearly instead of claiming that concurrent inference is supported
