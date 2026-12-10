# art-display

## Overview

`art-display` is a kiosk-style artwork viewer that ingests image metadata from XMP sidecar files, stores that metadata in PostgreSQL, and serves a rotating gallery through a lightweight web frontend. The system is divided into a backend API, a metadata scanner, a static browser UI, and a kiosk deployment layer.

## Architecture

```text
+------------------+      +-------------------+
|  Source archive  | ---> | scanner/          |
|  + XMP files     |      |  reads metadata   |
+------------------+      +----------+--------+
                                      |
                                      v
                              +------------------+
                              | PostgreSQL DB   |
                              +---------+--------+
                                        |
                                        v
                              +------------------+
                              | server/          |
                              | Express API +    |
                              | file security    |
                              +---------+--------+
                                        |
                                        v
                              +------------------+
                              | public/          |
                              | browser UI       |
                              +------------------+
                                        |
                                        v
                              +------------------+
                              | kiosk/           |
                              | systemd browser  |
                              +------------------+
```

## Repository layout

- `server/` — backend API, database logic, and safe file-serving endpoints
- `scanner/` — metadata ingestion and reconciliation workflow
- `tagger/` - local model driven tagging service for images
- `public/` — static front-end assets served by the server
- `kiosk/` — systemd-based kiosk launch configuration and scripts
- `docs/` — repository documentation index and component links
- `openspec/` — proposed and archived change artifacts
- `docker-compose.yml` — local development orchestration
- `client_old/` — legacy client code retained for reference

## Quickstart

Before starting, create a `.env` file in the repository root with the required values for the stack. Example:

```env
POSTGRES_USER=
POSTGRES_PASSWORD=""
POSTGRES_DB=artdisplay
IMAGE_ROOT="/path/to/your/archive/root"
IGNORE_TAGS=""
LOG_LEVEL="info"
TAGGER_LIMIT="0"
```

Then start the full stack with Docker Compose:

```bash
docker compose up --build
```

This builds and starts the server and scanner processes according to the repository configuration.

### Compose variants for the tagger

The default compose setup is intentionally CPU-safe and does not attach AMD ROCm GPU devices. This keeps `docker compose up` working on machines without `/dev/kfd`, including NVIDIA hosts.

Use the default compose file for normal local running/development:

```bash
docker compose up --build
```

If the host machine has AMD ROCm support and you want the tagger to access the GPU devices directly, add the ROCm override file:

```bash
docker compose -f docker-compose.yml -f docker-compose.rocm.yml up --build
```

The AMD-specific overrides live in `docker-compose.rocm.yml` and include the `/dev/kfd` and `/dev/dri` device mappings plus the extra shared-memory settings required for ROCm.

You can validate the current configuration without starting the stack with:

```bash
docker compose -f docker-compose.yml config
```

## Deployment

- The app is designed to run with Docker Compose for local development and a kiosk deployment setup for display hardware.
- [kiosk/README.md](kiosk/README.md) covers the browser startup workflow and systemd service files.
- The server and scanner each include their own Dockerfiles and package-level build scripts.

## Database Backup and Restore

Regular backups are important to do. The app's database is stored in a Docker volume but the database can be dumped and restored from the dump.

To backup the database, the database needs to be running. The database can then be dumped via the terminal:

```bash
 docker compose exec -T db sh -lc 'pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB"' > backup.dump
```

This command saves the database into `backup.dump` file, though the location can be changed by changing the filename.

To restore the database from a file created with the afformentioned command, the following set of commands can be used:

```bash
docker compose down # if database/app is running
docker volume rm art-display_pgdata
docker compose up -d db
docker compose exec -T db sh -lc 'pg_restore -c --if-exists -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < backup.dump
docker compose up -d
```

## Docs and further reading

- [docs/README.md](docs/README.md) — component documentation index
- [server/README.md](server/README.md) — backend API reference and notes
- [scanner/README.md](scanner/README.md) — ingestion pipeline and XMP processing
- [public/README.md](public/README.md) — frontend and browser UI
- [kiosk/README.md](kiosk/README.md) — kiosk setup and launch details
