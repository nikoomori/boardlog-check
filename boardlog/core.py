"""Strict readers and deterministic voltage checks."""

import csv
import json
import re
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from typing import TextIO


class InputError(ValueError):
    """An invalid record makes a complete verdict impossible."""


@dataclass(frozen=True)
class Point:
    id: str
    net: str
    low: Decimal
    high: Decimal


@dataclass(frozen=True)
class Plan:
    name: str
    points: tuple[Point, ...]


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InputError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def _label(value, where):
    if not isinstance(value, str):
        raise InputError(f"{where}: expected text")
    value = value.strip()
    if not value or len(value) > 96 or not value.isprintable():
        raise InputError(f"{where}: expected 1..96 printable characters")
    return value


def _number(value, where):
    # Fixed notation bounds precision, avoiding rounded threshold comparisons.
    if not isinstance(value, str) or not re.fullmatch(
        r"[+-]?[0-9]{1,9}(?:\.[0-9]{1,9})?", value.strip()
    ):
        raise InputError(f"{where}: expected a decimal string with up to 9+9 digits")
    return Decimal(value.strip())


def _format(value):
    if not value:
        return "0"
    return format(value.normalize(), "f")


def load_plan(stream: TextIO) -> Plan:
    try:
        obj = json.load(stream, object_pairs_hook=_object)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise InputError(f"invalid plan: {exc}") from exc
    if not isinstance(obj, dict) or set(obj) != {"name", "points"}:
        raise InputError("plan needs exactly name and points")
    if not isinstance(obj["points"], list) or not obj["points"]:
        raise InputError("points must be a nonempty list")
    seen = set()
    points = []
    for n, entry in enumerate(obj["points"], 1):
        where = f"points[{n}]"
        required = {"id", "net", "min_v", "max_v"}
        if not isinstance(entry, dict) or set(entry) != required:
            raise InputError(f"{where}: expected id, net, min_v and max_v")
        key = _label(entry["id"], where)
        if key in seen:
            raise InputError(f"{where}: duplicate point {key!r}")
        seen.add(key)
        low = _number(entry["min_v"], f"{key}.min_v")
        high = _number(entry["max_v"], f"{key}.max_v")
        if low >= high:
            raise InputError(f"{key}: min_v must be below max_v")
        points.append(Point(key, _label(entry["net"], where), low, high))
    return Plan(_label(obj["name"], "name"), tuple(points))


def _runs(plan: Plan, stream: TextIO):
    ids = {point.id for point in plan.points}
    reader = csv.reader(stream, strict=True)
    runs = {}
    try:
        header = next(reader, None)
        if header != ["run", "point", "value", "unit"]:
            raise InputError("expected CSV header run,point,value,unit")
        for row in reader:
            if not row:
                continue
            where = f"CSV line {reader.line_num}"
            if len(row) != 4:
                raise InputError(f"{where}: expected four columns")
            run = _label(row[0], where)
            key = _label(row[1], where)
            if key not in ids:
                raise InputError(f"{where}: unplanned point {key!r}")
            readings = runs.setdefault(run, {})
            if key in readings:
                raise InputError(f"{where}: duplicate {run!r}/{key!r}")
            value = _number(row[2], where)
            unit = row[3].strip()
            if unit not in ("V", "mV"):
                raise InputError(f"{where}: unit must be V or mV")
            readings[key] = value if unit == "V" else value / 1000
    except csv.Error as exc:
        raise InputError(f"CSV line {reader.line_num}: {exc}") from exc
    if not runs:
        raise InputError("no measurements")
    return runs


def evaluate(plan: Plan, stream: TextIO) -> dict:
    """Report every planned point of every observed run, in plan order."""
    results = []
    totals = Counter()
    for run, readings in _runs(plan, stream).items():
        for point in plan.points:
            v = readings.get(point.id)
            delta = None
            if v is None:
                status = "MISSING"
            elif v < point.low:
                status, delta = "LOW", v - point.low
            elif v > point.high:
                status, delta = "HIGH", v - point.high
            else:
                status, delta = "PASS", Decimal(0)
            totals[status] += 1
            results.append({
                "run": run, "point": point.id, "net": point.net,
                "min_v": _format(point.low), "max_v": _format(point.high),
                "value_v": None if v is None else _format(v),
                "outside_v": None if delta is None else _format(delta),
                "status": status,
            })
    return {
        "name": plan.name,
        "ok": totals["PASS"] == len(results),
        "counts": {k: totals[k] for k in ("PASS", "LOW", "HIGH", "MISSING")},
        "results": results,
    }
