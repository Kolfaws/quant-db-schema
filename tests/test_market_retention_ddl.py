"""Check the shared vendor snapshot column and key contract."""

from datetime import UTC, date, datetime, timedelta

import duckdb
import pytest

from quant_schema.market_retention_ddl import (
    DUCKDB_QFQ_VENDOR,
    DUCKDB_QFQ_VENDOR_DDL,
    PG_MARKET_RETENTION_DDL,
    QFQ_VENDOR_COLUMNS,
)


def test_vendor_snapshot_keeps_history_and_blocks_early_visibility() -> None:
    now = datetime(2026, 11, 28, tzinfo=UTC)
    row = (
        "000001.SZ",
        date(2026, 11, 27),
        13,
        12,
        "000001.SZ",
        "stk_factor",
        now,
        now,
        None,
        18.0,
        19.0,
        17.0,
        18.5,
        None,
    )
    with duckdb.connect() as con:
        con.execute(DUCKDB_QFQ_VENDOR_DDL)
        con.execute(DUCKDB_QFQ_VENDOR_DDL)
        columns = con.execute(f"SELECT * FROM {DUCKDB_QFQ_VENDOR}").description
        assert columns is not None
        assert tuple(column[0] for column in columns) == QFQ_VENDOR_COLUMNS
        fields = ", ".join("?" for _ in QFQ_VENDOR_COLUMNS)
        insert = f"INSERT INTO {DUCKDB_QFQ_VENDOR} VALUES ({fields})"
        con.execute(insert, row)
        with pytest.raises(duckdb.ConstraintException):
            con.execute(insert, row)
        early = (*row[:2], 14, *row[3:7], now - timedelta(days=1), *row[8:])
        with pytest.raises(duckdb.ConstraintException):
            con.execute(insert, early)


def test_postgres_schema_keeps_publish_and_archive_references() -> None:
    ddl = " ".join(PG_MARKET_RETENTION_DDL)
    assert ddl.count("REFERENCES control.publication(version_id)") == 2
    assert "REFERENCES archive.market_duckdb_snapshot(sha256)" in ddl
