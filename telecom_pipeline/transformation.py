"""Local typed transformations; this module never imports a Snowflake connector."""
import argparse
from datetime import date
from decimal import Decimal
import hashlib
import json
from pathlib import Path

from .ingestion import read_source
from .snowflake_config import WAREHOUSE_CONTRACT
from .validation import validate


METRICS = {item["raw"]: item["staging"]
           for item in WAREHOUSE_CONTRACT["column_mapping"][2:]}
VERSION = "local-transform-v2"


def transform(frame, source_sha256):
    """Prepare exact business values and separate file lineage; never load data."""
    records, quality = validate(frame)
    positions = {}
    for ordinal, row in enumerate(frame.itertuples(index=False, name=None), 1):
        key = tuple(int(Decimal(str(value).strip().replace(",", ""))) for value in row[:2])
        positions.setdefault(key, ordinal)
    staging, analytics, lineage = [], [], []
    for record in records:
        year, quarter = int(record["Year"]), int(record["Quarter"])
        row = {"YEAR": year, "QUARTER": quarter,
               **{target: Decimal(record[source]) if record[source] is not None else None
                  for source, target in METRICS.items()}}
        staging.append(row)
        analytics.append({"YEAR": year, "QUARTER": quarter,
                          "QUARTER_START_DATE": date(year, (quarter - 1) * 3 + 1, 1),
                          **{name: row[name] for name in METRICS.values()}})
        ordinal = positions[(year, quarter)]
        lineage.append({"YEAR": year, "QUARTER": quarter, "SOURCE_ROW_NUMBER": ordinal,
                        "RECORD_HASH": hashlib.sha256(f"{source_sha256}:{ordinal}".encode()).hexdigest()})
    staging_object = WAREHOUSE_CONTRACT["objects"]["staging_clean"]
    return {"transform_version": VERSION, "source_sha256": source_sha256,
            "quality": quality, "staging": staging, "analytics": analytics, "lineage": lineage,
            "warehouse_lineage": {
                "planned_source_table": ".".join((WAREHOUSE_CONTRACT["database"],
                                                  staging_object["schema"], staging_object["name"])),
                "deferred_columns": ["SOURCE_TABLE", "ANALYTICS_BATCH_ID", "ANALYTICS_LOADED_AT"],
            }}


def build(source):
    result = read_source(Path(source))
    return {**transform(result.data, result.inspection["sha256"]), "inspection": result.inspection}


def serialize(report):
    # Decimal strings preserve exact values; dates use ISO 8601.
    def encode(value):
        if isinstance(value, Decimal):
            return str(value)
        if isinstance(value, date):
            return value.isoformat()
        raise TypeError(type(value).__name__)
    return json.dumps(report, default=encode, ensure_ascii=True, indent=2) + "\n"


def save(report, output, *, source):
    output, source = Path(output).resolve(), Path(source).resolve()
    if output == source or source.parent == output.parent or source.parent in output.parents:
        raise ValueError("Derived output must be outside the source directory")
    payload = serialize(report)
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        with output.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
    except FileExistsError:
        if output.read_text(encoding="utf-8") != payload:
            raise FileExistsError("Output exists with different content; choose a new path")
        return "REUSED"
    return "CREATED"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", default="data/raw/tra-open-data-traffic.csv")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        report = build(args.source)
        output_status = save(report, args.output, source=args.source) if args.output else "NOT_REQUESTED"
        print(json.dumps({"status": "LOCAL_TRANSFORM_SUCCEEDED", "cloud_executed": False,
                          "source_rows": report["quality"]["rows_read"],
                          "staging_rows": len(report["staging"]), "analytics_rows": len(report["analytics"]),
                          "quality": report["quality"], "output_status": output_status,
                          "first_quarter": report["analytics"][0]["QUARTER_START_DATE"].isoformat()}))
        return 0
    except Exception as exc:
        print(json.dumps({"status": "LOCAL_TRANSFORM_FAILED", "error_type": type(exc).__name__, "error": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
