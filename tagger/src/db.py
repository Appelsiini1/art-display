from __future__ import annotations

import hashlib
import json
import os
from contextlib import contextmanager
from typing import Any, Iterable

from PIL import Image

try:
    import psycopg
    from psycopg.types.json import Json
except ImportError:  # pragma: no cover - import is validated in runtime environment.
    psycopg = None
    Json = None


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS tagger_images (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    path TEXT NOT NULL UNIQUE,
    fingerprint TEXT,
    width INTEGER,
    height INTEGER,
    file_hash TEXT,
    discovered_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    artist_name TEXT,
    profile_id UUID
);

CREATE TABLE IF NOT EXISTS tagger_tag_catalog (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    canonical_name TEXT NOT NULL UNIQUE,
    normalized_name TEXT NOT NULL UNIQUE,
    parent_group TEXT,
    alias_of TEXT,
    category TEXT NOT NULL DEFAULT 'general',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tagger_model_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    image_id UUID NOT NULL REFERENCES tagger_images(id) ON DELETE CASCADE,
    model_name TEXT NOT NULL,
    model_version TEXT,
    execution_mode TEXT NOT NULL,
    run_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    artist_name TEXT,
    profile_name TEXT,
    weight_source TEXT,
    weights JSONB,
    thresholds JSONB
);

CREATE TABLE IF NOT EXISTS tagger_model_scores (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id UUID NOT NULL REFERENCES tagger_model_runs(id) ON DELETE CASCADE,
    tag_name TEXT NOT NULL,
    canonical_tag TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'general',
    raw_score DOUBLE PRECISION NOT NULL,
    rank_position INTEGER NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tagger_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL UNIQUE,
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tagger_profile_model_weights (
    profile_id UUID NOT NULL REFERENCES tagger_profiles(id) ON DELETE CASCADE,
    model_name TEXT NOT NULL,
    model_version TEXT NOT NULL DEFAULT '*',
    weight DOUBLE PRECISION NOT NULL CHECK (weight >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (profile_id, model_name, model_version)
);

CREATE TABLE IF NOT EXISTS tagger_artist_profiles (
    artist_name TEXT PRIMARY KEY,
    profile_id UUID NOT NULL REFERENCES tagger_profiles(id) ON DELETE CASCADE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tagger_discovered_artists (
    artist_name TEXT PRIMARY KEY,
    discovered_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tagger_model_threshold_profiles (
    model_name TEXT NOT NULL,
    model_version TEXT NOT NULL DEFAULT '*',
    category TEXT NOT NULL CHECK (category IN ('general', 'character', 'rating')),
    threshold DOUBLE PRECISION NOT NULL CHECK (threshold >= 0 AND threshold <= 1),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (model_name, model_version, category)
);

CREATE TABLE IF NOT EXISTS tagger_approved_tags (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    image_id UUID NOT NULL REFERENCES tagger_images(id) ON DELETE CASCADE,
    canonical_tag TEXT NOT NULL,
    confidence DOUBLE PRECISION NOT NULL,
    source_models TEXT[] NOT NULL DEFAULT '{}',
    approved_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE tagger_model_scores ADD COLUMN IF NOT EXISTS category TEXT NOT NULL DEFAULT 'general';

CREATE INDEX IF NOT EXISTS idx_tagger_model_runs_image_id ON tagger_model_runs (image_id);
CREATE INDEX IF NOT EXISTS idx_tagger_model_scores_run_id ON tagger_model_scores (run_id);
CREATE INDEX IF NOT EXISTS idx_tagger_model_scores_canonical_tag ON tagger_model_scores (canonical_tag);
CREATE INDEX IF NOT EXISTS idx_tagger_approved_tags_image_id ON tagger_approved_tags (image_id);
"""


def build_database_url(database_url: str | None = None) -> str:
    return database_url or os.getenv("DATABASE_URL", "postgresql://postgres:postgres@db:5432/artdisplay")


@contextmanager
def db_connection(database_url: str | None = None):
    if psycopg is None:
        raise RuntimeError("psycopg is required for the tagger database layer. Install the project dependencies before running the service.")
    conn = psycopg.connect(build_database_url(database_url))
    try:
        yield conn
    finally:
        conn.close()


def initialize_database(database_url: str | None = None) -> None:
    with db_connection(database_url) as conn:
        conn.execute(SCHEMA_SQL)

        balanced = conn.execute(
            "INSERT INTO tagger_profiles (name, is_default) VALUES ('Balanced', TRUE) "
            "ON CONFLICT (name) DO UPDATE SET is_default = TRUE, updated_at = now() "
            "RETURNING id"
        ).fetchone()
        balanced_id = balanced[0]
        conn.execute("UPDATE tagger_profiles SET is_default = FALSE WHERE id != %s", (balanced_id,))

        threshold_sets = {
            "eva-02": (("general", 0.35), ("character", 0.45), ("rating", 0.75)),
            "joytag": (("general", 0.35), ("character", 0.45)),
        }
        for model_name, thresholds in threshold_sets.items():
            conn.execute(
                "INSERT INTO tagger_profile_model_weights (profile_id, model_name, model_version, weight) "
                "VALUES (%s, %s, '*', 0.5) "
                "ON CONFLICT (profile_id, model_name, model_version) "
                "DO UPDATE SET weight = EXCLUDED.weight, updated_at = now()",
                (balanced_id, model_name),
            )
            for category, threshold in thresholds:
                conn.execute(
                    "INSERT INTO tagger_model_threshold_profiles (model_name, model_version, category, threshold) "
                    "VALUES (%s, '*', %s, %s) "
                    "ON CONFLICT (model_name, model_version, category) "
                    "DO NOTHING",
                    (model_name, category, threshold),
                )
        conn.commit()


def ensure_image_record(image_path: str, *, database_url: str | None = None) -> str:
    metadata = get_image_metadata(image_path)
    with db_connection(database_url) as conn:
        row = conn.execute("SELECT id FROM tagger_images WHERE path = %s", (image_path,)).fetchone()
        if row is not None:
            image_id = str(row[0])
            conn.execute(
                "UPDATE tagger_images SET fingerprint = %s, width = %s, height = %s, file_hash = %s, updated_at = now() WHERE id = %s",
                (metadata["fingerprint"], metadata["width"], metadata["height"], metadata["file_hash"], image_id),
            )
            conn.commit()
            return image_id

        result = conn.execute(
            "INSERT INTO tagger_images (path, fingerprint, width, height, file_hash) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (image_path, metadata["fingerprint"], metadata["width"], metadata["height"], metadata["file_hash"]),
        ).fetchone()
        conn.commit()
        return str(result[0])


def record_model_run(
    image_id: str,
    model_name: str,
    model_version: str,
    execution_mode: str,
    *,
    artist_name: str | None = None,
    profile_name: str | None = None,
    weight_source: str | None = None,
    weights: dict[str, float] | None = None,
    thresholds: dict[str, float] | None = None,
    database_url: str | None = None,
) -> str:
    with db_connection(database_url) as conn:
        result = conn.execute(
            "INSERT INTO tagger_model_runs "
            "(image_id, model_name, model_version, execution_mode, artist_name, profile_name, weight_source, weights, thresholds) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb) RETURNING id",
            (
                image_id,
                model_name,
                model_version,
                execution_mode,
                artist_name,
                profile_name,
                weight_source,
                json.dumps(weights, sort_keys=True) if weights is not None else None,
                json.dumps(thresholds, sort_keys=True) if thresholds is not None else None,
            ),
        ).fetchone()
        conn.commit()
        return str(result[0])


def record_model_scores(run_id: str, scores: Iterable[tuple[Any, float] | Any], *, database_url: str | None = None) -> None:
    payload = list(scores)
    with db_connection(database_url) as conn:
        for rank_position, score in enumerate(payload, start=1):
            if isinstance(score, tuple) and len(score) == 2:
                tag_name, raw_score = score
                category = "general"
            else:
                tag_name = getattr(score, "tag_name", str(score))
                raw_score = getattr(score, "score", 0.0)
                category = getattr(score, "category", "general")
            canonical_tag = tag_name
            conn.execute(
                "INSERT INTO tagger_model_scores (run_id, tag_name, canonical_tag, category, raw_score, rank_position) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (run_id, tag_name, canonical_tag, category, float(raw_score), rank_position),
            )
        conn.commit()


def record_approved_tags(image_id: str, approved_tags: Iterable[tuple[str, float, list[str]]], *, database_url: str | None = None) -> None:
    with db_connection(database_url) as conn:
        for canonical_tag, confidence, source_models in approved_tags:
            conn.execute(
                "INSERT INTO tagger_approved_tags (image_id, canonical_tag, confidence, source_models) VALUES (%s, %s, %s, %s)",
                (image_id, canonical_tag, float(confidence), list(source_models)),
            )
        conn.commit()


def create_profile(name: str, *, is_default: bool = False, database_url: str | None = None) -> str:
    with db_connection(database_url) as conn:
        if is_default:
            conn.execute("UPDATE tagger_profiles SET is_default = FALSE WHERE is_default = TRUE")
        row = conn.execute(
            "INSERT INTO tagger_profiles (name, is_default) VALUES (%s, %s) "
            "ON CONFLICT (name) DO UPDATE SET is_default = EXCLUDED.is_default, updated_at = now() "
            "RETURNING id",
            (name, is_default),
        ).fetchone()
        conn.commit()
        return str(row[0])


def list_profiles(*, database_url: str | None = None) -> list[dict[str, Any]]:
    with db_connection(database_url) as conn:
        rows = conn.execute(
            "SELECT id, name, is_default, updated_at FROM tagger_profiles ORDER BY name"
        ).fetchall()
        return [
            {"id": str(row[0]), "name": row[1], "is_default": row[2], "updated_at": row[3].isoformat()}
            for row in rows
        ]


def set_profile_weight(profile_id: str, model_name: str, model_version: str, weight: float, *, database_url: str | None = None) -> None:
    if weight < 0:
        raise ValueError("Model weight must be zero or positive.")
    with db_connection(database_url) as conn:
        conn.execute(
            "INSERT INTO tagger_profile_model_weights (profile_id, model_name, model_version, weight) "
            "VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (profile_id, model_name, model_version) "
            "DO UPDATE SET weight = EXCLUDED.weight, updated_at = now()",
            (profile_id, model_name, model_version, float(weight)),
        )
        conn.commit()


def assign_artist_profile(artist_name: str, profile_id: str, *, database_url: str | None = None) -> None:
    with db_connection(database_url) as conn:
        conn.execute(
            "INSERT INTO tagger_artist_profiles (artist_name, profile_id) VALUES (%s, %s) "
            "ON CONFLICT (artist_name) DO UPDATE SET profile_id = EXCLUDED.profile_id, updated_at = now()",
            (artist_name, profile_id),
        )
        conn.commit()


def unassign_artist_profile(artist_name: str, *, database_url: str | None = None) -> None:
    with db_connection(database_url) as conn:
        conn.execute("DELETE FROM tagger_artist_profiles WHERE artist_name = %s", (artist_name,))
        conn.commit()


def set_model_threshold(model_name: str, model_version: str, category: str, threshold: float, *, database_url: str | None = None) -> None:
    if category not in {"general", "character", "rating"}:
        raise ValueError("Unknown tag category.")
    if not 0 <= threshold <= 1:
        raise ValueError("Threshold must be between zero and one.")
    with db_connection(database_url) as conn:
        conn.execute(
            "INSERT INTO tagger_model_threshold_profiles (model_name, model_version, category, threshold) "
            "VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (model_name, model_version, category) "
            "DO UPDATE SET threshold = EXCLUDED.threshold, updated_at = now()",
            (model_name, model_version, category, float(threshold)),
        )
        conn.commit()


def get_model_threshold(model_name: str, model_version: str, category: str, *, database_url: str | None = None) -> float:
    defaults = {"general": 0.35, "character": 0.45, "rating": 0.75}
    with db_connection(database_url) as conn:
        row = conn.execute(
            "SELECT threshold FROM tagger_model_threshold_profiles "
            "WHERE model_name = %s AND model_version = %s AND category = %s",
            (model_name, model_version, category),
        ).fetchone()
        if row:
            return float(row[0])
        fallback = conn.execute(
            "SELECT threshold FROM tagger_model_threshold_profiles "
            "WHERE model_name = %s AND model_version = '*' AND category = %s",
            (model_name, category),
        ).fetchone()
        return float(fallback[0]) if fallback else defaults[category]


def record_discovered_artists(artist_names: Iterable[str], *, database_url: str | None = None) -> None:
    with db_connection(database_url) as conn:
        for artist_name in artist_names:
            conn.execute(
                "INSERT INTO tagger_discovered_artists (artist_name) VALUES (%s) "
                "ON CONFLICT (artist_name) DO UPDATE SET last_seen_at = now()",
                (artist_name,),
            )
        conn.commit()


def resolve_artist_profile(artist_name: str | None, *, database_url: str | None = None) -> dict[str, Any]:
    with db_connection(database_url) as conn:
        row = None
        if artist_name:
            row = conn.execute(
                "SELECT p.id, p.name, ap.artist_name "
                "FROM tagger_artist_profiles ap "
                "JOIN tagger_profiles p ON p.id = ap.profile_id "
                "WHERE ap.artist_name = %s",
                (artist_name,),
            ).fetchone()
        if row is None:
            row = conn.execute(
                "SELECT id, name, NULL FROM tagger_profiles WHERE is_default = TRUE LIMIT 1"
            ).fetchone()
        if row is None:
            return {"profile_id": None, "profile_name": "Balanced", "weight_source": "built-in-default", "artist_name": artist_name}
        return {
            "profile_id": str(row[0]),
            "profile_name": row[1],
            "weight_source": "artist-profile" if artist_name and row[2] else "balanced-default",
            "artist_name": artist_name,
        }


def list_artist_profiles(*, database_url: str | None = None) -> list[dict[str, Any]]:
    with db_connection(database_url) as conn:
        rows = conn.execute(
            "SELECT d.artist_name, p.name, p.id, d.discovered_at, d.last_seen_at "
            "FROM tagger_discovered_artists d "
            "LEFT JOIN tagger_artist_profiles ap ON ap.artist_name = d.artist_name "
            "LEFT JOIN tagger_profiles p ON p.id = ap.profile_id "
            "ORDER BY d.artist_name"
        ).fetchall()
        return [
            {
                "artist_name": row[0],
                "profile_name": row[1],
                "profile_id": str(row[2]) if row[2] else None,
                "discovered_at": row[3].isoformat(),
                "last_seen_at": row[4].isoformat(),
            }
            for row in rows
        ]


def delete_profile(profile_id: str, *, database_url: str | None = None) -> None:
    with db_connection(database_url) as conn:
        conn.execute("DELETE FROM tagger_profiles WHERE id = %s", (profile_id,))
        conn.commit()


def list_profile_weights(profile_id: str, *, database_url: str | None = None) -> list[dict[str, Any]]:
    with db_connection(database_url) as conn:
        rows = conn.execute(
            "SELECT model_name, model_version, weight, updated_at "
            "FROM tagger_profile_model_weights WHERE profile_id = %s "
            "ORDER BY model_name, model_version",
            (profile_id,),
        ).fetchall()
        return [
            {"model_name": row[0], "model_version": row[1], "weight": float(row[2]), "updated_at": row[3].isoformat()}
            for row in rows
        ]


def get_profile_weights(profile_id: str, model_name: str, model_version: str, *, database_url: str | None = None) -> float:
    with db_connection(database_url) as conn:
        row = conn.execute(
            "SELECT weight FROM tagger_profile_model_weights "
            "WHERE profile_id = %s AND model_name = %s AND model_version = %s",
            (profile_id, model_name, model_version),
        ).fetchone()
        if row:
            return float(row[0])
        fallback = conn.execute(
            "SELECT weight FROM tagger_profile_model_weights "
            "WHERE profile_id = %s AND model_name = %s AND model_version = '*'",
            (profile_id, model_name),
        ).fetchone()
        return float(fallback[0]) if fallback else 0.5


def update_image_profile(image_id: str, artist_name: str | None, profile_id: str | None, *, database_url: str | None = None) -> None:
    with db_connection(database_url) as conn:
        conn.execute(
            "UPDATE tagger_images SET artist_name = %s, profile_id = %s, updated_at = now() WHERE id = %s",
            (artist_name, profile_id, image_id),
        )
        conn.commit()


def has_model_run(image_id: str, model_name: str, model_version: str, *, database_url: str | None = None) -> bool:
    with db_connection(database_url) as conn:
        row = conn.execute(
            "SELECT 1 FROM tagger_model_runs "
            "WHERE image_id = %s AND model_name = %s AND model_version = %s LIMIT 1",
            (image_id, model_name, model_version),
        ).fetchone()
        return row is not None


def load_raw_evidence(image_id: str, *, database_url: str | None = None) -> list[dict[str, Any]]:
    with db_connection(database_url) as conn:
        rows = conn.execute(
            "SELECT mr.model_name, mr.model_version, ms.tag_name, ms.category, ms.raw_score, ms.rank_position "
            "FROM tagger_model_runs mr "
            "JOIN tagger_model_scores ms ON ms.run_id = mr.id "
            "WHERE mr.image_id = %s "
            "ORDER BY mr.model_name, ms.rank_position",
            (image_id,),
        ).fetchall()
        return [
            {
                "model_name": row[0],
                "model_version": row[1],
                "tag_name": row[2],
                "category": row[3],
                "raw_score": float(row[4]),
                "rank_position": int(row[5]),
            }
            for row in rows
        ]


def list_tagged_images(limit: int | None = None, *, database_url: str | None = None) -> list[dict[str, Any]]:
    with db_connection(database_url) as conn:
        query = "SELECT id, path, artist_name FROM tagger_images ORDER BY path"
        params: tuple[Any, ...] = ()
        if limit is not None:
            query += " LIMIT %s"
            params = (limit,)
        rows = conn.execute(query, params).fetchall()
        return [{"id": str(row[0]), "path": row[1], "artist_name": row[2]} for row in rows]


def replace_approved_tags(image_id: str, approved_tags: Iterable[tuple[str, float, list[str]]], *, database_url: str | None = None) -> None:
    with db_connection(database_url) as conn:
        conn.execute("DELETE FROM tagger_approved_tags WHERE image_id = %s", (image_id,))
        for canonical_tag, confidence, source_models in approved_tags:
            conn.execute(
                "INSERT INTO tagger_approved_tags (image_id, canonical_tag, confidence, source_models) VALUES (%s, %s, %s, %s)",
                (image_id, canonical_tag, float(confidence), list(source_models)),
            )
        conn.commit()


def get_image_metadata(image_path: str) -> dict[str, Any]:
    file_hash = None
    width = None
    height = None

    try:
        digest = hashlib.sha256()
        with open(image_path, "rb") as image_file:
            for chunk in iter(lambda: image_file.read(1024 * 1024), b""):
                digest.update(chunk)
        file_hash = digest.hexdigest()
    except OSError:
        pass

    try:
        with Image.open(image_path) as image:
            width, height = image.size
    except (OSError, ValueError):
        pass

    return {
        "fingerprint": f"sha256:{file_hash}" if file_hash else None,
        "file_hash": file_hash,
        "width": width,
        "height": height,
    }
