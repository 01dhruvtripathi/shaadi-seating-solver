"""Physical warmth field calculation for Shaadi Seating Solver.

Pure Python stdlib only. Compatible with Python 3.10-3.12.
"""

from __future__ import annotations

from typing import Any

from solver.config import DEFAULT_CONFIG, SolverConfig
from solver.models import Fixture, Table, Venue


def _fixture_weight(fixture: Fixture, config: SolverConfig) -> float:
    """Return effective fixture weight, falling back to config defaults."""
    if fixture.weight is not None:
        return float(fixture.weight)
    if fixture.type == "heater":
        return config.warmth.heater_weight
    if fixture.type == "door":
        return config.warmth.door_weight
    if fixture.type == "window":
        return config.warmth.window_weight
    raise ValueError(f"Unknown fixture type: {fixture.type!r}")


def warmth_at_point(
    x: float,
    y: float,
    venue: Venue,
    config: SolverConfig = DEFAULT_CONFIG,
) -> float:
    """Compute physical warmth at (x, y) from enabled venue fixtures.

    Formula:
        sum_{heaters} w / (1 + d^2) - sum_{doors, windows} w / (1 + d^2)
    where d is Euclidean distance in meters and w is fixture.weight when set,
    otherwise the matching default from config.warmth.
    """
    score = 0.0
    for fixture in venue.fixtures:
        if not fixture.enabled:
            continue
        dx = x - fixture.x
        dy = y - fixture.y
        d2 = dx * dx + dy * dy
        contrib = _fixture_weight(fixture, config) / (1.0 + d2)
        if fixture.type == "heater":
            score += contrib
        elif fixture.type in ("door", "window"):
            score -= contrib
        else:
            raise ValueError(f"Unknown fixture type: {fixture.type!r}")
    return score


def classify_zone(
    warmth: float,
    config: SolverConfig = DEFAULT_CONFIG,
) -> str:
    """Classify a warmth score into 'warm', 'neutral', or 'draughty'."""
    if warmth >= config.warmth.warm_threshold:
        return "warm"
    if warmth <= config.warmth.draughty_threshold:
        return "draughty"
    return "neutral"


def compute_table_warmth(
    tables: list[Table],
    venue: Venue,
    config: SolverConfig = DEFAULT_CONFIG,
) -> list[Table]:
    """Return new Table instances with warmth and zone computed from venue."""
    result: list[Table] = []
    for table in tables:
        w = warmth_at_point(table.x, table.y, venue, config)
        zone = classify_zone(w, config)
        result.append(
            Table(
                id=table.id,
                x=table.x,
                y=table.y,
                capacity=table.capacity,
                accessible=table.accessible,
                near_aisle=table.near_aisle,
                warmth=w,
                zone=zone,
                label=table.label,
            )
        )
    return result


def compute_warmth_grid(
    venue: Venue,
    nx: int = 24,
    ny: int = 18,
    config: SolverConfig = DEFAULT_CONFIG,
) -> dict[str, Any]:
    """Sample a 2D warmth grid across the venue (row-major: values[y_idx][x_idx]).

    Returns a dict with keys: x_coords, y_coords, values, min_val, max_val.
    """
    if nx <= 0 or ny <= 0:
        raise ValueError(f"Grid dimensions must be positive, got nx={nx}, ny={ny}")

    x_coords = [round((i + 0.5) * venue.width_m / nx, 4) for i in range(nx)]
    y_coords = [round((j + 0.5) * venue.height_m / ny, 4) for j in range(ny)]

    values: list[list[float]] = []
    min_val: float | None = None
    max_val: float | None = None
    for y in y_coords:
        row: list[float] = []
        for x in x_coords:
            val = round(warmth_at_point(x, y, venue, config), 4)
            row.append(val)
            if min_val is None or val < min_val:
                min_val = val
            if max_val is None or val > max_val:
                max_val = val
        values.append(row)

    return {
        "x_coords": x_coords,
        "y_coords": y_coords,
        "values": values,
        "min_val": 0.0 if min_val is None else min_val,
        "max_val": 0.0 if max_val is None else max_val,
    }
