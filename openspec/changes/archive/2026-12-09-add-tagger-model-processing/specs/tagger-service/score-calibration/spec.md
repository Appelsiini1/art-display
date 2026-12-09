## Purpose

Defines category-aware confidence filtering and weighted merging of EVA-02 and JoyTag evidence, while preserving complete raw model output for recalculation.

## ADDED Requirements

### Requirement: Raw model evidence retention

The tagger SHALL store all model scores returned for an image rather than storing only scores above a threshold.

#### Scenario: Model result includes low scores

- **WHEN** a model returns a low-confidence label
- **THEN** the label and raw score remain available in model evidence
- **AND** the score is not written as an approved tag merely because it was retained

#### Scenario: Configuration changes after inference

- **WHEN** thresholds or artist profile weights are changed
- **THEN** approved decisions can be recalculated from existing raw evidence without rerunning either model

### Requirement: Category-specific thresholds

The tagger SHALL apply independent thresholds to general and character labels for each model and SHALL apply rating thresholding only to EVA-02 labels.

#### Scenario: Character label is evaluated

- **WHEN** a character label score is compared with the configured threshold
- **THEN** the model's character threshold is used rather than its general threshold

#### Scenario: Rating label is evaluated

- **WHEN** an EVA-02 rating label score is evaluated
- **THEN** EVA-02's rating threshold is used and only the highest-confidence rating is approved

#### Scenario: JoyTag rating-like output is present

- **WHEN** JoyTag returns a label or score that is not a supported EVA-02 rating category
- **THEN** the tagger does not include that output in rating approval or rating merging

#### Scenario: General label is evaluated

- **WHEN** a general label score is evaluated
- **THEN** the model's general threshold is used

### Requirement: Weighted average evidence merge

The tagger SHALL merge accepted model evidence for each canonical tag using normalized model weights selected by the artist profile.

#### Scenario: One model supports a canonical tag

- **WHEN** only one model returns a score that passes its category threshold
- **THEN** the passing model weight contributes to the final weighted average
- **AND** a model that does not pass is not assigned as a `0.0` weighted participant

#### Scenario: Both models support a canonical tag

- **WHEN** both models return the same canonical tag above their category thresholds
- **THEN** the final score is the weighted average of those accepted scores
- **AND** the configured weights determine relative contribution

#### Scenario: No model supports a canonical tag

- **WHEN** no accepted model score exists for a canonical tag
- **THEN** the tag is not approved

### Requirement: Centralized model weights

Model weights SHALL be centralized in profiles that can be reused across exact artist assignments and changed independently of model execution code.

#### Scenario: A profile is updated

- **WHEN** a user changes weights in a profile
- **THEN** future processing uses the updated profile weights
- **AND** existing raw evidence remains available for recalculation

#### Scenario: Model versions change

- **WHEN** profile weights are adjusted for a new model version
- **THEN** the profile can record weight values for the model name and version in use
