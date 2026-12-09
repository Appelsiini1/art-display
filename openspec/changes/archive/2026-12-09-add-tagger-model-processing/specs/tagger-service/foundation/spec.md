## MODIFIED Requirements

### Requirement: Layered tagger architecture

The tagger service SHALL separate responsibilities into distinct layers for service orchestration, model execution, transformation, and persistence.

#### Scenario: Orchestration layer

- **WHEN** the service processes a file
- **THEN** the orchestration layer coordinates the end-to-end pipeline without embedding model-specific or database-specific logic directly in the entry point

#### Scenario: Model layer

- **WHEN** the service runs EVA-02 or JoyTag for a file
- **THEN** the model layer returns real inference evidence containing model name, model version, category, and raw score metadata
- **AND** unreadable images produce a clear failure state without fabricated evidence or approved tags

#### Scenario: Transformation layer

- **WHEN** model outputs are ready
- **THEN** the transformation layer canonicalizes labels and applies model-specific, category-specific thresholds and selected artist profile weights before producing approved decisions
- **AND** retained raw evidence remains unchanged when profiles or thresholds change

#### Scenario: Persistence layer

- **WHEN** final or raw tag data is ready to be stored
- **THEN** the persistence layer writes the data using the shared database access layer and keeps the schema contract explicit
