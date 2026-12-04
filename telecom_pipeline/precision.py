"""Exact Decimal and binary64 diagnostics; no tolerance or source-value recovery."""
import argparse
from collections import Counter
from decimal import Decimal
from fractions import Fraction
import json
import math
import os
from pathlib import Path

from .incremental import COLUMN_MAPPING, METRIC_COLUMNS, canonicalize_record
from .ingestion import read_source
from .snowflake_config import WAREHOUSE_CONTRACT
from .validation import parse_number
from .snowflake_readonly import TABLE, ReadOnlyError, fetch_quarterly_records


POLICY_VERSION = "OFFLINE_FLOAT_ASSESSMENT_V2"
_UNKNOWN = object()


def assess_metric(metric, incoming, observed_float, *, accepted_source=_UNKNOWN):
    """Compare canonical source evidence and the expected binary64 projection.

    Without canonical baseline evidence, FLOAT cannot establish source equality.
    NULL stays distinct from zero; even one ULP of disagreement requires review.
    """
    if metric not in METRIC_COLUMNS:
        raise ValueError("Unknown telecom metric")
    if observed_float is not None and (
            type(observed_float) is not float or not math.isfinite(observed_float) or observed_float < 0):
        raise ValueError("Observed metric requires a finite nonnegative Python float or None")
    incoming = parse_number(incoming, metric)
    accepted_known = accepted_source is not _UNKNOWN
    accepted = parse_number(accepted_source, metric) if accepted_known else None
    if accepted_known:
        source_change = "UNCHANGED" if incoming == accepted else "REVISED"
    elif incoming is None and observed_float is None:
        source_change = "UNCHANGED"
    elif (incoming is None) != (observed_float is None):
        source_change = "REVISED"
    else:
        source_change = "UNRESOLVED"

    reference = accepted if accepted_known else incoming
    exact_binary = Decimal.from_float(observed_float) if observed_float is not None else None
    projection = None
    if reference is None or observed_float is None:
        readback = "NULL_MATCH" if reference is None and observed_float is None else "NULL_MISMATCH"
    else:
        projection = float(reference)
        if not math.isfinite(projection):
            readback = "OVERFLOW"
        elif reference != 0 and projection == 0:
            readback = "UNDERFLOW"
        else:
            readback = "MATCH" if projection == observed_float else "MISMATCH"
    ulp_distance = None
    if projection is not None and math.isfinite(projection) and observed_float is not None:
        distance = abs(Fraction.from_float(projection) - Fraction.from_float(observed_float))
        ulp_distance = str(distance / Fraction.from_float(math.ulp(projection)))
    return {
        "policy_version": POLICY_VERSION, "metric": metric,
        "source_change": source_change,
        "accepted_evidence": "CANONICAL_SOURCE" if accepted_known else "UNAVAILABLE",
        "observed_shortest_decimal": str(observed_float) if observed_float is not None else None,
        "observed_exact_binary_decimal": str(exact_binary) if exact_binary is not None else None,
        "reference_exactly_representable": reference == exact_binary if reference is not None and exact_binary is not None else None,
        "projection_reference": "ACCEPTED_SOURCE" if accepted_known else "INCOMING_DIAGNOSTIC",
        "readback": readback, "ulp_distance_from_projection": ulp_distance,
        "requires_review": source_change != "UNCHANGED" or readback not in ("MATCH", "NULL_MATCH"),
        "publication_allowed": False,
    }


def profile_source(path):
    """Report observed lexical scales; never infer authoritative precision."""
    source = read_source(Path(path))
    frame = source.data
    if tuple(frame.columns) != tuple(raw for raw, _ in COLUMN_MAPPING):
        raise ValueError("Precision profiling requires the nine contract RAW columns")
    metrics = {}
    for raw, metric in COLUMN_MAPPING[2:]:
        counts = Counter()
        nulls = 0
        for value in frame[raw]:
            parsed = parse_number(value, metric)
            if parsed is None:
                nulls += 1
            else:
                text = str(value).strip()
                places = len(text.split(".")[1]) if "." in text else 0
                counts[places] += 1
        metrics[metric] = {
            "source_column": raw, "warehouse_type": next(column["type"] for column in
                WAREHOUSE_CONTRACT["objects"]["quarterly_fact"]["columns"] if column["name"] == metric),
            "observed_decimal_places": dict(sorted(counts.items())), "null_count": nulls,
        }
    return {"policy_version": POLICY_VERSION, "source_sha256": source.inspection["sha256"],
            "row_count": len(frame), "metrics": metrics, "publication_allowed": False}


_FAILURES = {"NULL_MISMATCH", "UNEXPLAINED_FLOAT_MISMATCH", "OVERFLOW", "UNDERFLOW", "MISSING_PERIOD"}


def compare_snapshot(source, snapshot):
    """Pure report building; source is a reader result, snapshot an adapter result."""
    raw_names = tuple(raw for raw, _ in COLUMN_MAPPING)
    if tuple(source.data.columns) != raw_names:
        raise ValueError("Expected the original nine-column RAW CSV schema")
    source_rows = []
    source_keys = set()
    for raw in source.data.to_dict(orient="records"):
        record = canonicalize_record(raw)
        if record.key in source_keys:
            raise ValueError("Duplicate source period")
        source_keys.add(record.key)
        source_rows.append((record, raw))
    warehouse = {record.key: record for record in snapshot.records}
    if len(warehouse) != len(snapshot.records):
        raise ValueError("Duplicate warehouse period")
    source_rows.sort(key=lambda pair: pair[0].key)
    metrics, total, differences = {}, Counter(), []
    for index, (raw_name, metric) in enumerate(COLUMN_MAPPING[2:]):
        checks, counts = [], Counter()
        for record, raw in source_rows:
            value = record.metrics[index]
            sample = {"year": record.year, "quarter": record.quarter, "metric": metric,
                      "source_decimal_text": str(raw[raw_name]) if value is not None else None}
            if record.key not in warehouse:
                check = {**sample, "result": "MISSING_PERIOD", "source_is_zero": value == 0,
                         "observed_shortest_decimal": None, "observed_exact_binary_decimal": None}
            else:
                transported = warehouse[record.key].metrics[index]
                # The adapter uses Decimal(str(native_float)). Converting that
                # shortest round-trip string back recovers the native binary64.
                observed = float(transported) if transported is not None else None
                assessment = assess_metric(metric, value, observed)
                readback = assessment["readback"]
                if readback == "MATCH":
                    result = ("EXACT_NUMERIC_MATCH" if assessment["reference_exactly_representable"]
                              else "EXPECTED_BINARY_REPRESENTATION")
                elif readback == "MISMATCH":
                    result = "UNEXPLAINED_FLOAT_MISMATCH"
                else:
                    result = readback
                check = {**sample, "result": result, "source_is_zero": value == 0,
                         "observed_shortest_decimal": assessment["observed_shortest_decimal"],
                         "observed_exact_binary_decimal": assessment["observed_exact_binary_decimal"],
                         "source_equals_shortest_decimal": value == transported,
                         "ulp_distance_from_projection": assessment["ulp_distance_from_projection"]}
            checks.append(check)
            counts[check["result"]] += 1
            if check["result"] in _FAILURES:
                differences.append(check)
        # First occurrence of each result category plus zero and source min/max.
        selected = {}
        for check in checks:
            selected.setdefault(check["result"], check)
            if check["source_is_zero"]:
                selected.setdefault("ZERO", check)
        numeric = [(record.metrics[index], record.key) for record, _ in source_rows
                   if record.metrics[index] is not None]
        for label, candidate in (("MINIMUM", min(numeric, default=None)),
                                 ("MAXIMUM", max(numeric, default=None))):
            if candidate is not None:
                selected[label] = next(check for check in checks if (check["year"], check["quarter"]) == candidate[1])
        samples = {}
        for reason, check in selected.items():
            key = (check["year"], check["quarter"])
            samples.setdefault(key, {**check, "selection_reasons": []})["selection_reasons"].append(reason)
        metrics[metric] = {"counts": dict(sorted(counts.items())),
                           "source_nulls": sum(record.metrics[index] is None for record, _ in source_rows),
                           "source_zeros": sum(record.metrics[index] == 0 for record, _ in source_rows),
                           "samples": [samples[key] for key in sorted(samples)]}
        total.update(counts)
    return {
        "workflow": "READ_ONLY_FLOAT_CONVERSION_VALIDATION", "publication_allowed": False,
        "status": "REQUIRES_REVIEW" if differences else "PROJECTION_CHECKS_PASSED",
        "policy_version": POLICY_VERSION, "schema_version": WAREHOUSE_CONTRACT["contract_version"],
        "warehouse_table": TABLE, "source_sha256": source.inspection["sha256"],
        "source_is_historical_snapshot": source.inspection["sha256"] ==
            WAREHOUSE_CONTRACT["historical_baseline"]["source_sha256"],
        "source_periods": len(source_rows), "warehouse_periods": len(warehouse),
        "metric_checks": len(source_rows) * len(METRIC_COLUMNS),
        "read_started_at": snapshot.started_at, "read_finished_at": snapshot.finished_at,
        "warehouse_snapshot_sha256": snapshot.sha256,
        "extra_warehouse_periods": [list(key) for key in sorted(set(warehouse) - source_keys)],
        "counts": dict(sorted(total.items())), "metrics": metrics,
        "differences_requiring_review": differences,
        "interpretation": "Projection matches agree with Python binary64 conversion of the CSV value. "
                          "They do not establish historical source identity or the original loading path.",
    }


def validate_conversion(path, *, connector=None, allow_live=False, environ=None):
    if connector is None and not allow_live:
        raise ReadOnlyError("LIVE_READ_OPT_IN_REQUIRED")
    environment = os.environ if environ is None else environ
    if environment.get("SNOWFLAKE_ROLE", "").strip().upper() != "TELECOM_READONLY":
        raise ReadOnlyError("TELECOM_READONLY_ROLE_REQUIRED")
    source = read_source(Path(path))
    if tuple(source.data.columns) != tuple(raw for raw, _ in COLUMN_MAPPING):
        raise ValueError("Expected the original nine-column RAW CSV schema")
    # Validate source keys, schema and numbers before connecting.
    records = [canonicalize_record(row) for row in source.data.to_dict(orient="records")]
    if len({row.key for row in records}) != len(records):
        raise ValueError("Duplicate source period")
    snapshot = fetch_quarterly_records(connector=connector, allow_live=allow_live, environ=environment)
    return compare_snapshot(source, snapshot)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Profile source decimal formatting offline")
    parser.add_argument("path", type=Path)
    args = parser.parse_args(argv)
    print(json.dumps(profile_source(args.path), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
