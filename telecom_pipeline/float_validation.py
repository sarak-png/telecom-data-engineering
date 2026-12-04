"""User-run SELECT-only FLOAT validation CLI; calculations live in precision.py."""
import argparse
import json
from pathlib import Path
import sys

from .precision import validate_conversion
from .snowflake_readonly import ReadOnlyError


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", type=Path, default=Path("data/raw/tra-open-data-traffic.csv"))
    parser.add_argument("--live-read-only", action="store_true")
    parser.add_argument("--diagnostics", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = validate_conversion(args.path, allow_live=args.live_read_only)
        print(json.dumps(report, sort_keys=True, indent=2))
        return 2 if report["status"] == "REQUIRES_REVIEW" else 0
    except ReadOnlyError as error:
        result = {"status": "ERROR", "error_code": str(error), "publication_allowed": False}
        if args.diagnostics and error.diagnostics is not None:
            result["diagnostics"] = error.diagnostics
    except KeyboardInterrupt:
        result = {"status": "ERROR", "error_code": "INTERRUPTED", "publication_allowed": False}
    except (ValueError, LookupError):
        result = {"status": "ERROR", "error_code": "INVALID_SOURCE", "publication_allowed": False}
    except OSError:
        result = {"status": "ERROR", "error_code": "LOCAL_FILE_ERROR", "publication_allowed": False}
    except Exception:
        result = {"status": "ERROR", "error_code": "FLOAT_VALIDATION_FAILED", "publication_allowed": False}
    print(json.dumps(result), file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
