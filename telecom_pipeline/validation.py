"""Observed TRA traffic schema and lossless numeric validation."""
from decimal import Decimal
import re

import pandas as pd


COLUMNS = (
    "Year", "Quarter", "Outgoing International Minutes Million",
    "Incoming International Minutes Million", "Mobile Local Minutes Million",
    "Fixed Local Minutes Million", "Fixed Broadband Consumption Million Gb",
    "Mobile Broadband Consumption Million Gb", "International Internet Capacity Mbps",
)
NUMBER = re.compile(r"(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?\Z")
PERIOD_LIMITS = {"YEAR": (1900, 2100), "QUARTER": (1, 4)}


class ValidationError(ValueError):
    """An entire batch is rejected on invalid schema or values."""


def parse_number(value, column):
    """Parse exact canonical values; callers retain source-specific input handling."""
    if value is None or value is pd.NA:
        return None
    if isinstance(value, Decimal):
        number = value
    elif isinstance(value, (str, int)) and not isinstance(value, bool):
        text = str(value).strip()
        if not text:
            return None
        if not NUMBER.fullmatch(text):
            raise ValidationError(f"{column} must be a finite nonnegative decimal")
        number = Decimal(text.replace(",", ""))
    else:
        raise ValidationError(f"{column} requires source text, int, or Decimal; binary floats are unsupported")
    if not number.is_finite() or number < 0:
        raise ValidationError(f"{column} must be a finite nonnegative decimal")
    return number


def validate_period(number, column):
    """Check one parsed key against the documented project period limits."""
    lower, upper = PERIOD_LIMITS[column.upper()]
    if number is None:
        raise ValidationError(f"{column} is required")
    if number != number.to_integral_value():
        raise ValidationError(f"{column} must be integral")
    if not lower <= number <= upper:
        raise ValidationError(f"{column} outside {lower}..{upper}")
    return int(number)


def parse_period(year, quarter):
    return tuple(validate_period(parse_number(value, column), column)
                 for column, value in (("YEAR", year), ("QUARTER", quarter)))


def validate(frame: pd.DataFrame) -> tuple[list[dict], dict]:
    if tuple(frame.columns) != COLUMNS:
        raise ValidationError("Columns/order must exactly match the documented TRA traffic schema")
    if frame.empty:
        raise ValidationError("No data records")
    output, periods, unique = [], {}, set()
    nulls = {column: 0 for column in COLUMNS}
    duplicates = 0
    for index, row in enumerate(frame.itertuples(index=False, name=None), start=1):
        record = {}
        for column, value in zip(COLUMNS, row):
            if pd.isna(value) or not str(value).strip():
                nulls[column] += 1
                if column in COLUMNS[:2]:
                    raise ValidationError(f"Record {index}: {column} is required")
                record[column] = None
                continue
            try:
                # Source frames retain their existing text and missing-cell rules.
                number = parse_number(str(value).strip(), column)
            except ValidationError as exc:
                raise ValidationError(f"Record {index}: {column} must be a finite nonnegative number") from exc
            if column in COLUMNS[:2]:
                try:
                    validate_period(number, column)
                except ValidationError as exc:
                    raise ValidationError(f"Record {index}: {exc}") from exc
            # Fixed decimal text avoids binary-float rounding and equates 1 / 1.00.
            record[column] = format(number, "f").rstrip("0").rstrip(".") if "." in format(number, "f") else format(number, "f")
        key = (record["Year"], record["Quarter"])
        signature = tuple(record.values())
        if key in periods and periods[key] != signature:
            raise ValidationError(f"Conflicting records for period {key}")
        periods[key] = signature
        if signature in unique:
            duplicates += 1
        else:
            unique.add(signature)
            output.append(record)
    return output, {"rows_read": len(frame), "unique_rows": len(output),
                    "duplicate_rows": duplicates, "missing_values": nulls}
