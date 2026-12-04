"""Read TRA bilingual CSV, plain CSV, and XLSX without changing source values."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd


class SourceFormatError(ValueError):
    """The input does not match a supported source layout."""


@dataclass
class IngestionResult:
    data: pd.DataFrame
    inspection: dict


def load_tra_csv(path: str | Path, *, encoding: str | None = None) -> IngestionResult:
    """Load strings, preserve missing cells, and reject malformed records.

    UTF-8 (with optional BOM) is the safe default. Other encodings require an
    explicit caller choice: replacement decoding would silently corrupt Arabic.
    English column names are discovered from the file, never synthesized.
    """
    path = Path(path)
    raw = path.read_bytes()
    return parse_tra_csv(raw, source=str(path), encoding=encoding)


def parse_tra_csv(raw: bytes, *, source: str, encoding: str | None = None) -> IngestionResult:
    """Parse an immutable byte snapshot; used by the batch pipeline."""
    selected_encoding = encoding or "utf-8-sig"
    try:
        text = raw.decode(selected_encoding, errors="strict")
    except UnicodeDecodeError as exc:
        raise SourceFormatError("Invalid UTF-8; supply a verified encoding explicitly") from exc
    lines = text.splitlines(keepends=True)
    offset = 0
    while offset < len(lines) and (not lines[offset].strip() or lines[offset].lstrip().startswith("#")):
        offset += 1
    try:
        rows = list(csv.reader(io.StringIO("".join(lines[offset:])), delimiter=",", strict=True))
    except csv.Error as exc:
        raise SourceFormatError(f"Malformed CSV: {exc}") from exc
    if len(rows) < 3:
        raise SourceFormatError("Missing English header, Arabic header, or records")
    header, arabic = rows[:2]
    if len(header) < 3 or header[:2] != ["Year", "Quarter"]:
        raise SourceFormatError("Expected the TRA English Year,Quarter header")
    if any(not name.strip() for name in header) or len(set(header)) != len(header):
        raise SourceFormatError("Empty or duplicate column names")
    if len(arabic) != len(header) or not all(re.search(r"[\u0600-\u06ff]", name) for name in arabic):
        raise SourceFormatError("Missing or invalid bilingual header")
    records = []
    blank_rows = 0
    for index, row in enumerate(rows[2:], start=3):
        if not row or not any(cell.strip() for cell in row):
            blank_rows += 1
            continue
        if len(row) != len(header):
            raise SourceFormatError(f"CSV record {index}: expected {len(header)} cells, got {len(row)}")
        records.append(row)
    if not records:
        raise SourceFormatError("No data records")
    declared = re.search(r"^#\s*Records:\s*(\d+)\s*$", "".join(lines[:offset]), re.MULTILINE)
    # Parse only the validated data section: commas inside quoted years are safe.
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows(records)
    buffer.seek(0)
    frame = pd.read_csv(buffer, dtype="string", keep_default_na=False)
    frame = frame.mask(frame.eq(""), pd.NA)
    return IngestionResult(frame, {
        "source": source, "sha256": hashlib.sha256(raw).hexdigest(),
        "encoding": selected_encoding, "delimiter": ",", "metadata_lines": offset,
        "english_header_line": offset + 1, "arabic_columns": arabic,
        "columns": header, "empty_rows_skipped": blank_rows,
        "declared_records": int(declared[1]) if declared else None,
        "record_count_matches_metadata": int(declared[1]) == len(records) if declared else None,
        "rows": len(frame), "duplicate_records": int(frame.duplicated().sum()),
        "null_counts": {name: int(count) for name, count in frame.isna().sum().items()},
    })


def read_source(path: Path, *, encoding: str = "utf-8-sig", sheet: str | int = 0) -> IngestionResult:
    raw = path.read_bytes()
    suffix = path.suffix.lower()
    if suffix == ".csv":
        try:
            text = raw.decode(encoding, errors="strict")
            # TRA exports contain a comment preamble and bilingual headers.
            if text.lstrip().startswith("#"):
                return parse_tra_csv(raw, source=str(path), encoding=encoding)
            rows = list(csv.reader(io.StringIO(text), strict=True))
        except (UnicodeError, csv.Error) as exc:
            raise SourceFormatError(f"CSV decoding/parsing failed: {exc}") from exc
    elif suffix == ".xlsx":
        from openpyxl import load_workbook

        book = load_workbook(io.BytesIO(raw), read_only=True, data_only=False)
        try:
            worksheet = book.worksheets[sheet] if isinstance(sheet, int) else book[sheet]
            rows = []
            for cells in worksheet.iter_rows():
                if any(cell.data_type == "f" for cell in cells):
                    raise SourceFormatError("Excel formulas are unsupported; provide literal source values")
                rows.append(["" if cell.value is None else str(cell.value) for cell in cells])
        finally:
            book.close()
    else:
        raise SourceFormatError("Supported inputs are .csv and .xlsx (legacy .xls is unsupported)")
    if not rows:
        raise SourceFormatError("Empty source")
    header = rows[0]
    if not all(header) or len(set(header)) != len(header):
        raise SourceFormatError("Empty or duplicate headers")
    records = []
    for index, row in enumerate(rows[1:], start=2):
        if not any(value.strip() for value in row):
            continue
        if len(row) != len(header):
            raise SourceFormatError(f"Record {index} has an invalid field count")
        records.append(row)
    frame = pd.DataFrame(records, columns=header, dtype="string")
    return IngestionResult(frame.mask(frame.eq(""), pd.NA), {
        "source": str(path), "sha256": hashlib.sha256(raw).hexdigest(),
        "format": suffix, "encoding": encoding if suffix == ".csv" else None,
        "sheet": sheet if suffix == ".xlsx" else None,
    })


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--encoding", default=None)
    args = parser.parse_args()
    result = load_tra_csv(args.path, encoding=args.encoding)
    print(json.dumps(result.inspection, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
