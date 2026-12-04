from datetime import date
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import sys

import pandas as pd
import pytest

from telecom_pipeline import transformation
from telecom_pipeline.ingestion import read_source
from telecom_pipeline.snowflake_config import WAREHOUSE_CONTRACT
from telecom_pipeline.transformation import build, save, serialize, transform
from telecom_pipeline.validation import COLUMNS, ValidationError


SOURCE = Path(__file__).resolve().parents[1] / "data/raw/tra-open-data-traffic.csv"


def test_actual_typed_tables_and_lineage():
    result = read_source(SOURCE)
    report = transform(result.data, result.inspection["sha256"])
    staging, analytics = report["staging"], report["analytics"]
    objects = WAREHOUSE_CONTRACT["objects"]
    assert len(staging) == len(analytics) == 66
    assert list(staging[0]) == [column["name"] for column in objects["staging_clean"]["columns"]]
    deferred = report["warehouse_lineage"]["deferred_columns"]
    assert list(analytics[0]) == [column["name"] for column in objects["quarterly_fact"]["columns"]
                                  if column["name"] not in deferred]
    assert deferred == ["SOURCE_TABLE", "ANALYTICS_BATCH_ID", "ANALYTICS_LOADED_AT"]
    assert report["warehouse_lineage"]["planned_source_table"] == "TELECOM_DB.STAGING.TRA_TRAFFIC_CLEAN"
    assert analytics[0]["QUARTER_START_DATE"] == date(2026, 4, 1)
    assert analytics[-1]["QUARTER_START_DATE"] == date(2010, 1, 1)
    assert staging[0]["FIXED_LOCAL_MIN_M"] == Decimal("27.8627")
    assert type(staging[0]["YEAR"]) is int
    assert sum(report["quality"]["missing_values"].values()) == 84
    for rows in (staging, analytics):
        for metric, expected in WAREHOUSE_CONTRACT["historical_baseline"]["metric_null_counts"].items():
            assert sum(row[metric] is None for row in rows) == expected
            assert all(row[metric] is None or isinstance(row[metric], Decimal) for row in rows)
    assert len({row["RECORD_HASH"] for row in report["lineage"]}) == 66
    assert report["lineage"][0]["RECORD_HASH"] == hashlib.sha256(
        f"{result.inspection['sha256']}:1".encode()).hexdigest()
    assert report["source_sha256"] == result.inspection["sha256"]
    assert "mart" not in report


@pytest.mark.parametrize("quarter,month", [(1, 1), (2, 4), (3, 7), (4, 10)])
def test_quarter_dates(quarter, month):
    frame = read_source(SOURCE).data.iloc[:1].copy()
    frame.loc[frame.index[0], "Quarter"] = str(quarter)
    report = transform(frame, "test-source")
    assert report["analytics"][0]["QUARTER_START_DATE"] == date(2026, month, 1)


def test_duplicate_policy_and_conflict():
    frame = read_source(SOURCE).data.iloc[:1]
    duplicate = pd.concat([frame, frame], ignore_index=True)
    report = transform(duplicate, "test-source")
    assert len(report["staging"]) == len(report["analytics"]) == len(report["lineage"]) == 1
    assert report["quality"]["duplicate_rows"] == 1
    assert report["lineage"][0]["SOURCE_ROW_NUMBER"] == 1
    duplicate.loc[1, COLUMNS[2]] = "99"
    with pytest.raises(ValidationError):
        transform(duplicate, "test-source")


@pytest.mark.parametrize("value", ["0.0000001", "1" * 33,
                                   "123456789012345678901234567890.000000000000000001"])
def test_exact_metrics_are_not_limited_to_legacy_number_type(value):
    frame = read_source(SOURCE).data.iloc[:1].copy()
    frame.loc[frame.index[0], COLUMNS[2]] = value
    with localcontext() as context:
        context.prec = 3
        report = transform(frame, "synthetic-precision-test")
        assert report["staging"][0]["OUTGOING_INT_MIN_M"] == Decimal(value)
        assert report["analytics"][0]["OUTGOING_INT_MIN_M"] == Decimal(value)
        assert Decimal(json.loads(serialize(report))["staging"][0]["OUTGOING_INT_MIN_M"]) == Decimal(value)


def test_source_frame_numeric_keys_and_zero_remain_supported():
    frame = pd.DataFrame([[2026.0, 2.0, 0.0, None, "1", "2", "3", "4", "5"]], columns=COLUMNS)
    report = transform(frame, "synthetic-typed-frame")
    assert report["staging"][0]["YEAR"] == 2026
    assert report["staging"][0]["OUTGOING_INT_MIN_M"] == Decimal("0")
    assert report["staging"][0]["INCOMING_INT_MIN_M"] is None


def test_export_repeatability_no_overwrite_and_source_protection(tmp_path):
    original = SOURCE.read_bytes()
    report = build(SOURCE)
    output = tmp_path / "prepared.json"
    assert save(report, output, source=SOURCE) == "CREATED"
    assert save(build(SOURCE), output, source=SOURCE) == "REUSED"
    data = json.loads(output.read_text())
    assert data["analytics"][0]["QUARTER_START_DATE"] == "2026-04-01"
    assert data["staging"][0]["FIXED_LOCAL_MIN_M"] == "27.8627"
    assert data["staging"][-1]["MOBILE_LOCAL_MIN_M"] is None
    report["transform_version"] = "different-version"
    with pytest.raises(FileExistsError):
        save(report, output, source=SOURCE)
    with pytest.raises(ValueError):
        save(report, SOURCE, source=SOURCE)
    assert SOURCE.read_bytes() == original


def test_cli_reports_analytics_rows_without_writing(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["transformation", str(SOURCE)])
    assert transformation.main() == 0
    report = json.loads(capsys.readouterr().out)
    assert report["staging_rows"] == report["analytics_rows"] == 66
    assert "mart_rows" not in report
    assert report["output_status"] == "NOT_REQUESTED"
    assert report["cloud_executed"] is False
