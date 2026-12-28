"""Enforce distinct statement and branch gate percentages from coverage.py JSON."""
import json
from pathlib import Path
import sys

totals = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["totals"]
for label, numerator, denominator, minimum in (
    ("statement", "covered_lines", "num_statements", 90),
    ("branch", "covered_branches", "num_branches", 85),
):
    covered, total = totals[numerator], totals[denominator]
    if total <= 0:
        raise SystemExit(f"No {label} coverage denominator")
    actual = 100 * covered / total
    print(f"{label}: {covered}/{total} ({actual:.2f}%), required {minimum}%")
    if covered * 100 < minimum * total:
        raise SystemExit(1)
