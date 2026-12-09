## Purpose

Defines exact artist-folder discovery and centralized artist profile assignment for tagger score weighting and frontend configuration.

## ADDED Requirements

### Requirement: First-folder artist resolution

The tagger SHALL resolve an artist from the first folder below the tagger image root.

#### Scenario: Image is directly under an artist folder

- **WHEN** an image path is `<tagger-root>/<artist>/<file>`
- **THEN** the resolved artist is `<artist>`

#### Scenario: Image is under nested folders

- **WHEN** an image path is `<tagger-root>/<artist>/<subfolder>/<nested>/<file>`
- **THEN** the resolved artist is the exact `<artist>` first folder and nested folders do not alter the artist key

#### Scenario: Image is outside an artist folder

- **WHEN** no first folder exists below the tagger root
- **THEN** the image uses the centralized default profile

### Requirement: Exact artist matching

The tagger SHALL match artist folder names exactly when assigning profiles.

#### Scenario: Discovered folder exactly matches an assignment

- **WHEN** the first folder name equals a persisted artist assignment
- **THEN** that artist profile is selected

#### Scenario: Discovered folder has no assignment

- **WHEN** a discovered artist folder is not assigned to a profile
- **THEN** the artist remains available for frontend assignment and the default profile is used for processing

### Requirement: Frontend-facing artist discovery

The tagger configuration interface SHALL expose artist folders discovered from the first folder level below the tagger root.

#### Scenario: Artist list is requested

- **WHEN** a frontend requests configured and discovered artists
- **THEN** it receives exact folder names and the currently assigned profile for each artist
- **AND** unassigned folders are identified as unassigned

#### Scenario: Artist folders are discovered automatically

- **WHEN** the tagger starts or initializes against an image root
- **THEN** it enumerates the exact first-level folders beneath that root
- **AND** records discovered folder names for frontend assignment
- **AND** folders without a manual profile assignment use the centralized default profile

#### Scenario: Profile assignment remains manual

- **WHEN** an artist folder is discovered for the first time
- **THEN** the tagger SHALL NOT infer or automatically assign an IRL or 2D profile
- **AND** the administrator may later assign that exact folder to a centralized profile through the frontend

#### Scenario: Folder names change

- **WHEN** an exact artist folder is renamed or removed
- **THEN** a new exact folder may require assignment and the old assignment does not match automatically

### Requirement: Centralized profile editing

The system SHALL allow profile weights to be adjusted without modifying artist-folder data or model implementation code.

#### Scenario: Profile is renamed or weight is changed

- **WHEN** a profile is edited through configuration
- **THEN** all artists assigned to that profile use the new weight set for subsequent decisions

#### Scenario: Artist is reassigned

- **WHEN** an exact artist folder is assigned to a different profile
- **THEN** subsequent processing for that artist uses that profile without changing folders or image records

#### Scenario: Artist is mixed-domain

- **WHEN** an artist produces both 2D and IRL work
- **THEN** the user can assign the artist to the profile representing whichever domain is more prevalent
