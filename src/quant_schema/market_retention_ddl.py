"""Versioned exchange-price archives and Tushare adjusted-price snapshots."""

from __future__ import annotations

from quant_schema.postgres_ddl import PUBLICATION

PG_QFQ_VENDOR = "market.stock_daily_qfq_vendor"
PG_DUCKDB_ARCHIVE = "archive.market_duckdb_snapshot"
PG_DUCKDB_ARCHIVE_CHUNK = "archive.market_duckdb_chunk"
DUCKDB_QFQ_VENDOR = "fact_daily_qfq_tushare"
QFQ_VENDOR_SOURCE = "tushare:stk_factor:qfq"

_QFQ_COLUMNS = (
    ("ts_code", "text NOT NULL"),
    ("trade_date", "date NOT NULL"),
    ("publication_id", "bigint NOT NULL"),
    ("input_version_id", "bigint NOT NULL"),
    ("source_ts_code", "text NOT NULL"),
    ("source_endpoint", "text NOT NULL"),
    ("observed_at", "timestamptz NOT NULL"),
    ("available_at", "timestamptz NOT NULL"),
    ("anchor_date", "date"),
    ("open_qfq", "double precision NOT NULL"),
    ("high_qfq", "double precision NOT NULL"),
    ("low_qfq", "double precision NOT NULL"),
    ("close_qfq", "double precision NOT NULL"),
    ("pre_close_qfq", "double precision"),
)
QFQ_VENDOR_COLUMNS = tuple(name for name, _ in _QFQ_COLUMNS)
_QFQ_CONSTRAINTS = (
    "PRIMARY KEY (ts_code, trade_date, publication_id)",
    "CHECK (publication_id > 0 AND input_version_id > 0)",
    "CHECK (source_endpoint = 'stk_factor' AND available_at >= observed_at)",
    "CHECK (anchor_date IS NULL OR anchor_date >= trade_date)",
    "CHECK (low_qfq >= 0 AND high_qfq >= greatest(open_qfq, close_qfq, low_qfq))",
    "CHECK (low_qfq <= least(open_qfq, close_qfq))",
)


def _vendor_ddl(table: str, *constraints: str) -> str:
    definitions = [f"{name} {kind}" for name, kind in _QFQ_COLUMNS]
    definitions.extend(_QFQ_CONSTRAINTS + constraints)
    return f"CREATE TABLE IF NOT EXISTS {table} ({', '.join(definitions)})"


DUCKDB_QFQ_VENDOR_DDL = _vendor_ddl(DUCKDB_QFQ_VENDOR)
PG_MARKET_RETENTION_DDL = (
    "CREATE SCHEMA IF NOT EXISTS archive",
    _vendor_ddl(
        PG_QFQ_VENDOR,
        f"FOREIGN KEY (publication_id) REFERENCES {PUBLICATION}(version_id)",
        f"FOREIGN KEY (input_version_id) REFERENCES {PUBLICATION}(version_id)",
    ),
    f"""CREATE TABLE IF NOT EXISTS {PG_DUCKDB_ARCHIVE} (
        sha256 text PRIMARY KEY CHECK (sha256 ~ '^[a-f0-9]{{64}}$'),
        observed_at timestamptz NOT NULL,
        scope_start date NOT NULL,
        scope_end date NOT NULL CHECK (scope_start <= scope_end),
        byte_count bigint NOT NULL CHECK (byte_count > 0),
        table_counts jsonb NOT NULL CHECK (jsonb_typeof(table_counts) = 'object')
    )""",
    f"""CREATE TABLE IF NOT EXISTS {PG_DUCKDB_ARCHIVE_CHUNK} (
        sha256 text NOT NULL REFERENCES {PG_DUCKDB_ARCHIVE}(sha256),
        chunk_index integer NOT NULL CHECK (chunk_index >= 0),
        data bytea NOT NULL CHECK (octet_length(data) > 0),
        PRIMARY KEY (sha256, chunk_index)
    )""",
)
