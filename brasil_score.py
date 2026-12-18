"""Open BRASIL: reference implementation of the BRASIL score.

BRASIL (Brazilian Risk Assessment Severity Index and Length of stay) predicts
in-hospital mortality for adults in the emergency department from seven
variables available at arrival: age, sex, respiratory rate, heart rate, oxygen
saturation, blood pressure and body temperature.

Source: Negreiros PHR, Hilgert MR, Guerra B, de Carvalho M, Morales HMP,
Marques GL. World J Emerg Med 2026;17(2):154-161.
https://doi.org/10.5847/wjem.j.1920-8642.2026.036

The point value of each variable range lives in points_table.json, copied
from Table 3 of the article. The code refuses to score with an incomplete
table, and flags values outside the published ranges instead of guessing.

This software supports clinicians; it does not replace clinical judgement, and
it must be validated on local data before any clinical use.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

VARIABLES = (
    "age",
    "sex",
    "respiratory_rate",
    "heart_rate",
    "oxygen_saturation",
    "systolic_bp",
    "temperature",
)

# Risk bands as published: green (low) up to 3 points, yellow (moderate) up to 7,
# red (high) above 7. Scores can be fractional (male sex 0.3, hypothermia 0.2).
BANDS = (("low", 3.0), ("moderate", 7.0), ("high", math.inf))


class TableError(ValueError):
    """The points table is incomplete or malformed."""


def load_table(path: str) -> Dict:
    with open(path, encoding="utf-8") as fh:
        table = json.load(fh)
    validate_table(table)
    return table


def validate_table(table: Dict) -> None:
    missing = [v for v in VARIABLES if v not in table.get("variables", {})]
    if missing:
        raise TableError(f"points table lacks variables: {', '.join(missing)}")
    for name, spec in table["variables"].items():
        if name == "sex":
            for key in ("female", "male"):
                if spec.get(key) is None:
                    raise TableError(f"points for sex={key} are not filled in")
            continue
        ranges = spec.get("ranges")
        if not ranges:
            raise TableError(f"{name}: no ranges")
        for r in ranges:
            if r.get("points") is None:
                raise TableError(
                    f"{name} range {r.get('min')}-{r.get('max')}: points not filled in; "
                    "copy them from the published table"
                )


def _points_for_value(name: str, spec: Dict, value: float) -> float:
    # Published ranges are whole numbers (temperature: one decimal), so round first.
    value = round(value, int(spec.get("decimals", 0)))
    for r in spec["ranges"]:
        lo = -math.inf if r.get("min") is None else r["min"]
        hi = math.inf if r.get("max") is None else r["max"]
        if lo <= value <= hi:
            return float(r["points"])
    raise ValueError(
        f"{name}={value} is outside the published ranges; review the patient clinically"
    )


def score_patient(patient: Dict[str, object], table: Dict) -> Tuple[float, str, Dict[str, float]]:
    """Return (total points, risk band, points per variable)."""
    breakdown: Dict[str, float] = {}
    for name in VARIABLES:
        spec = table["variables"][name]
        raw = patient.get(name)
        if raw is None or raw == "":
            raise ValueError(f"missing value for {name}")
        if name == "sex":
            key = str(raw).strip().lower()
            key = {"f": "female", "m": "male"}.get(key, key)
            if key not in ("female", "male"):
                raise ValueError(f"sex must be female/male, got {raw!r}")
            breakdown[name] = float(spec[key])
        else:
            breakdown[name] = _points_for_value(name, spec, float(raw))
    total = round(sum(breakdown.values()), 1)
    return total, risk_band(total), breakdown


def risk_band(total: float) -> str:
    if total < 0:
        raise ValueError(f"negative total {total}")
    for name, upper in BANDS:
        if total <= upper:
            return name
    return "high"


def auc(scores: Sequence[float], outcomes: Sequence[int]) -> Optional[float]:
    """Area under the ROC curve (Mann-Whitney), ties counted as half."""
    pos = [s for s, y in zip(scores, outcomes) if y == 1]
    neg = [s for s, y in zip(scores, outcomes) if y == 0]
    if not pos or not neg:
        return None
    wins = 0.0
    for p in pos:
        for n in neg:
            wins += 1.0 if p > n else 0.5 if p == n else 0.0
    return wins / (len(pos) * len(neg))


def audit(rows: Iterable[Dict[str, object]], group_by: Sequence[str]) -> List[Dict[str, object]]:
    """Discrimination of the score overall and by subgroup.

    Each row needs 'score' (int) and 'outcome' (1 = in-hospital death, 0 = alive).
    """
    rows = list(rows)
    report = [_summary("all", "all", rows)]
    for col in group_by:
        groups: Dict[str, List[Dict[str, object]]] = {}
        for r in rows:
            groups.setdefault(str(r.get(col, "")), []).append(r)
        for value, members in sorted(groups.items()):
            report.append(_summary(col, value, members))
    return report


def _summary(col: str, value: str, rows: List[Dict[str, object]]) -> Dict[str, object]:
    scores = [float(r["score"]) for r in rows]
    outcomes = [int(r["outcome"]) for r in rows]
    deaths = sum(outcomes)
    result = auc(scores, outcomes)
    return {
        "group": col,
        "value": value,
        "n": len(rows),
        "deaths": deaths,
        "mortality": round(deaths / len(rows), 4) if rows else None,
        "auc": None if result is None else round(result, 3),
    }


def _cli(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Score patients with the BRASIL score")
    parser.add_argument("--table", required=True, help="points table JSON")
    parser.add_argument("--input", required=True, help="CSV with one patient per row")
    parser.add_argument("--output", required=True, help="CSV to write with score and band")
    parser.add_argument("--audit-by", nargs="*", default=[],
                        help="columns to audit by, when the CSV has an 'outcome' column")
    args = parser.parse_args(argv)

    table = load_table(args.table)
    with open(args.input, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        total, band, _ = score_patient(r, table)
        r["score"], r["band"] = total, band
    with open(args.output, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    if args.audit_by is not None and rows and "outcome" in rows[0]:
        for line in audit(rows, args.audit_by):
            print(json.dumps(line))
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
