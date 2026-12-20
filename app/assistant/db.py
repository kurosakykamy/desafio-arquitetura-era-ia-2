import time

import psycopg

from . import config

SCHEMA = f"""
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
    tenant_id    TEXT NOT NULL,
    doc_id       TEXT NOT NULL,
    title        TEXT NOT NULL,
    content      TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, doc_id)
);

CREATE TABLE IF NOT EXISTS chunks (
    id        BIGSERIAL PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    doc_id    TEXT NOT NULL,
    doc_hash  TEXT NOT NULL,
    ordinal   INT NOT NULL,
    title     TEXT NOT NULL,
    content   TEXT NOT NULL,
    embedding VECTOR({config.EMBEDDING_DIMENSIONS}) NOT NULL
);

CREATE TABLE IF NOT EXISTS answer_cache (
    tenant_id  TEXT NOT NULL,
    cache_key  TEXT NOT NULL,
    question   TEXT NOT NULL,
    response   JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, cache_key)
);

CREATE TABLE IF NOT EXISTS semantic_cache (
    id         BIGSERIAL PRIMARY KEY,
    tenant_id  TEXT NOT NULL,
    question   TEXT NOT NULL,
    embedding  VECTOR({config.EMBEDDING_DIMENSIONS}) NOT NULL,
    response   JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS semantic_cache_tenant_idx ON semantic_cache (tenant_id);
"""


def connect() -> psycopg.Connection:
    return psycopg.connect(config.DATABASE_URL, autocommit=True)


def _migrate_legacy_cache_tables(conn: psycopg.Connection) -> None:
    """As tabelas answer_cache/semantic_cache são derivadas (cache); se existirem de uma versão
    anterior sem a coluna tenant_id, é seguro descartá-las e deixar o CREATE TABLE recriá-las."""
    has_tenant_column = conn.execute(
        "SELECT 1 FROM information_schema.columns "
        "WHERE table_name = 'answer_cache' AND column_name = 'tenant_id' "
        "AND table_schema = current_schema()"
    ).fetchone()
    table_exists = conn.execute(
        "SELECT 1 FROM information_schema.tables "
        "WHERE table_name = 'answer_cache' AND table_schema = current_schema()"
    ).fetchone()
    if table_exists and not has_tenant_column:
        conn.execute("DROP TABLE IF EXISTS answer_cache, semantic_cache")


def init(retries: int = 30) -> None:
    for attempt in range(retries):
        try:
            with connect() as conn:
                _migrate_legacy_cache_tables(conn)
                conn.execute(SCHEMA)
            return
        except psycopg.OperationalError:
            if attempt == retries - 1:
                raise
            time.sleep(1)


def vector_literal(values: list[float]) -> str:
    return "[" + ",".join(f"{v:.6f}" for v in values) + "]"
