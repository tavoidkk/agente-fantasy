"""Estimate where a FutbolFantasy price is heading from its daily values.

Only the numbers FF already publishes are used (``current_value`` and
``value_1d``/``value_2d``/``value_3d``/``value_7d``). The projection is linear
and always labelled as an estimate: it never claims a guaranteed floor.

Phases:
  subiendo    price rose in the last 24 h
  frenando    price fell, but less than the day before (possible rebound)
  acelerando  price fell and the fall is not slowing down
  estable     movement below the noise threshold
"""

from __future__ import annotations

import math

MAX_DAYS = 30
FLAT_PCT = 0.1


def _number(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _euros(value: float | int) -> str:
    return f"{round(value):,}".replace(",", ".") + " €"


def _pct(value: float) -> str:
    return f"{value:+.2f}%"


def price_trend(player: dict | None) -> dict | None:
    """Return an explainable trend for one FF player, or ``None`` without data."""
    if not player:
        return None
    current = _number(player.get("current_value"))
    yesterday = _number(player.get("value_1d"))
    if current is None or yesterday is None or yesterday <= 0:
        return None
    daily = current - yesterday
    two_days = _number(player.get("value_2d"))
    three_days = _number(player.get("value_3d"))
    week = _number(player.get("value_7d"))
    if two_days is not None:
        previous_daily = yesterday - two_days
    elif three_days is not None:
        previous_daily = (yesterday - three_days) / 2.0
    else:
        previous_daily = None
    acceleration = daily - previous_daily if previous_daily is not None else None
    pct = _number(player.get("pct_1d"))
    if pct is None:
        pct = daily / yesterday * 100.0
    week_average = (current - week) / 7.0 if week is not None else None
    confidence = ("Alta" if acceleration is not None and three_days is not None and week is not None
                  else "Media" if acceleration is not None else "Baja")

    days_to_flat = None
    estimated_floor = None
    if abs(pct) < FLAT_PCT:
        direction, phase, label = "flat", "estable", "Precio estable"
        summary = f"Sin cambio relevante en las últimas 24 h ({_pct(pct)})."
    elif daily > 0:
        direction, phase = "up", "subiendo"
        if acceleration is not None and acceleration < 0:
            label = "Sube, pero menos que antes"
        else:
            label = "Precio al alza"
        summary = f"Sube {_euros(daily)}/día ({_pct(pct)})."
        if week_average is not None:
            summary += f" Media semanal {_euros(week_average)}/día."
        if acceleration is not None and acceleration < 0 and previous_daily is not None:
            summary += f" Ayer subía {_euros(previous_daily)}."
    elif daily < 0 and acceleration is not None and acceleration > 0:
        direction, phase, label = "down", "frenando", "Baja menos que antes"
        raw_days = -daily / acceleration
        if raw_days <= MAX_DAYS:
            days_to_flat = max(1, math.ceil(raw_days))
            estimated_floor = (current + raw_days * daily
                               + acceleration * raw_days * (raw_days - 1) / 2.0)
            summary = (f"Baja {_euros(-daily)}/día y el ritmo se frena "
                       f"(ayer bajaba {_euros(-previous_daily)}). "
                       f"Dejaría de bajar en ≈{days_to_flat} días; "
                       f"suelo estimado {_euros(estimated_floor)}.")
        else:
            summary = (f"Baja {_euros(-daily)}/día y el ritmo se frena, pero muy "
                       "despacio: más de 30 días para estabilizarse.")
    else:
        direction, phase = "down", "acelerando"
        if acceleration is None:
            label = "Baja sin freno confirmado"
            summary = f"Baja {_euros(-daily)}/día ({_pct(pct)}); faltan datos para saber si frena."
        elif acceleration < 0:
            label = "La caída se acelera"
            summary = (f"Baja {_euros(-daily)}/día y el ritmo empeora "
                       f"(ayer bajaba {_euros(-previous_daily)}). Sin señal de giro.")
        else:
            label = "La caída no se frena"
            summary = (f"Baja {_euros(-daily)}/día al mismo ritmo que ayer "
                       f"({_euros(-previous_daily)}). Sin señal de giro.")

    return {
        "direction": direction,
        "phase": phase,
        "label": label,
        "dailyChange": round(daily),
        "dailyPct": round(pct, 2),
        "previousDailyChange": round(previous_daily) if previous_daily is not None else None,
        "acceleration": round(acceleration) if acceleration is not None else None,
        "daysToFlat": days_to_flat,
        "estimatedFloor": round(estimated_floor) if estimated_floor is not None else None,
        "weekAverageChange": round(week_average, 2) if week_average is not None else None,
        "confidence": confidence,
        "summary": summary,
        "basis": "lineal",
    }
