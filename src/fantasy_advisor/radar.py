"""Explicit, testable ordering and copy for the clause radar.

Four groups, in priority order:

A. Unlocked right now (largest daily rise first).
B. Unlocking within 24 h (soonest first, rise before fall inside a slot).
C. Locked further away (unlock date, then trend).
D. No clause or no usable data (always last, visually separated).

Nothing here mutates game state and no value is fabricated: a missing clause
or an unreadable date lands in group D with an honest label.
"""

from __future__ import annotations

from math import ceil

from .formatting import seconds_until

GROUP_LABELS = {
    "A": "Desbloqueada ahora",
    "B": "Se desbloquea en menos de 24 h",
    "C": "Bloqueada más adelante",
    "D": "Sin cláusula o sin datos",
}
_GROUP_ORDER = {"A": 0, "B": 1, "C": 2, "D": 3}


def _trend(player: dict) -> float:
    for key in ("dailyChange", "trend7d", "valueChange"):
        value = player.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return float(value)
    return 0.0


def radar_group(player: dict, now: str | None = None) -> str:
    clause = player.get("buyoutClause")
    if not isinstance(clause, (int, float)) or isinstance(clause, bool) or clause <= 0:
        return "D"
    if player.get("shielded") or not player.get("clauseLockedUntil"):
        return "D" if player.get("shielded") else "A"
    remaining = seconds_until(player.get("clauseLockedUntil"), now)
    if remaining is None:
        return "D"
    if remaining <= 0:
        return "A"
    if remaining <= 86400:
        return "B"
    return "C"


def _recovery_days(player: dict) -> float:
    """Linear days needed to recover the clause overprice.

    Lower is better; a clause at or below league value is a 0-day recovery and
    a player whose price is not rising gets infinity (bottom of its group).
    No figure is invented: missing values simply rank last.
    """
    clause = player.get("buyoutClause")
    value = player.get("value")
    if not isinstance(clause, (int, float)) or isinstance(clause, bool):
        return float("inf")
    if (not isinstance(value, (int, float)) or isinstance(value, bool)
            or value <= 0):
        return float("inf")
    premium = float(clause) - float(value)
    if premium <= 0:
        return 0.0
    trend = _trend(player)
    if trend <= 0:
        return float("inf")
    return premium / trend


def radar_sort_key(player: dict, now: str | None = None):
    """Return a total-order key; the first card is always the best unlocked one."""
    group = radar_group(player, now)
    remaining = seconds_until(player.get("clauseLockedUntil"), now)
    remaining = remaining if remaining is not None and remaining > 0 else 0
    trend = _trend(player)
    average = float(player.get("averagePoints") or 0)
    signals = len(player.get("signals") or [])
    recovery = _recovery_days(player)
    if group == "A":
        # Best clause quality first: immediate profit (0 days) before a long
        # overprice such as the old "898-day" card that used to lead the list.
        return (_GROUP_ORDER[group], recovery, -trend, -average, -signals,
                str(player.get("name") or ""))
    if group == "B":
        return (_GROUP_ORDER[group], remaining, recovery, -trend, -average,
                str(player.get("name") or ""))
    if group == "C":
        return (_GROUP_ORDER[group], remaining, recovery, -trend, -average,
                str(player.get("name") or ""))
    return (_GROUP_ORDER[group], 0, recovery, -trend, -average,
            str(player.get("name") or ""))


def radar_action(player: dict, now: str | None = None) -> str:
    group = radar_group(player, now)
    return {
        "A": "Ver ficha y clausular",
        "B": "Vigilar · se abre pronto",
        "C": "Esperar a que se desbloquee",
        "D": "Sin cláusula utilizable",
    }[group]


def radar_why(player: dict) -> str:
    """One short, evidence-backed sentence explaining why the card is here."""
    signals = [str(value) for value in (player.get("signals") or []) if value]
    if signals:
        return " · ".join(signals[:2])
    trend = player.get("priceTrend") or {}
    if trend.get("label"):
        return str(trend["label"])
    clause = player.get("buyoutClause")
    value = player.get("value")
    if isinstance(clause, (int, float)) and isinstance(value, (int, float)) and value > 0:
        if clause <= value:
            return "Cláusula igual o inferior al valor de liga"
        return f"Cláusula {clause - value:+,} € frente al valor de liga"
    return "Datos insuficientes para priorizarlo"


def clause_advice(player: dict, now: str | None = None) -> dict:
    """Buy recommendation for a clause, driven by the FF price trend.

    The output is deliberately conservative: an accelerating fall or a large
    overprice is never presented as a good purchase, and every reason names
    the estimate it relies on.
    """
    clause = player.get("buyoutClause")
    if not isinstance(clause, (int, float)) or isinstance(clause, bool) or clause <= 0:
        return {"action": "No disponible", "tone": "muted",
                "reason": "Sin cláusula publicada."}
    if player.get("shielded"):
        return {"action": "No disponible", "tone": "muted",
                "reason": "Jugador protegido: no se puede clausular."}
    if player.get("clauseLockedUntil"):
        remaining = seconds_until(player.get("clauseLockedUntil"), now)
        if remaining is not None and remaining > 0:
            return {"action": "No disponible", "tone": "muted",
                    "reason": "Cláusula bloqueada; espera a que se desbloquee."}
    value = player.get("value")
    if not isinstance(value, (int, float)) or isinstance(value, bool) or value <= 0:
        return {"action": "No disponible", "tone": "muted",
                "reason": "Falta el valor de liga para comparar la cláusula."}
    trend = player.get("priceTrend") or {}
    phase = trend.get("phase")
    premium = float(clause) - float(value)
    if premium <= 0:
        if phase == "acelerando":
            return {"action": "Esperar", "tone": "watch",
                    "reason": "La cláusula ya está por debajo del valor, pero el precio "
                              "cae con fuerza: espera a que frene antes de pagar."}
        if phase == "frenando":
            days = trend.get("daysToFlat")
            reason = "Cláusula por debajo del valor y la caída se frena"
            reason += f" en ≈{days} días" if days else ""
            reason += ": el descuento se estrecha, compra pronto si lo quieres."
            return {"action": "Comprar con cautela", "tone": "good", "reason": reason}
        return {"action": "Comprar", "tone": "good",
                "reason": "Cláusula igual o inferior al valor de liga; no hay sobreprecio."}
    if phase == "subiendo":
        daily = trend.get("dailyChange") or 0
        if daily > 0:
            days = ceil(premium / daily)
            if days <= 7:
                return {"action": "Vigilar", "tone": "watch",
                        "reason": f"Sobreprecio recuperable en ≈{days} días si mantiene la subida."}
            return {"action": "No comprar", "tone": "bad",
                    "reason": f"Sobreprecio alto: tardaría ≈{days} días en recuperarse "
                              "con la subida actual."}
        return {"action": "Vigilar", "tone": "watch",
                "reason": "Sobreprecio con precio al alza, pero sin variación diaria "
                          "para estimar la recuperación."}
    if phase == "frenando":
        days = trend.get("daysToFlat")
        if days:
            return {"action": "Esperar", "tone": "watch",
                    "reason": f"El precio baja y se frena: si deja de caer en ≈{days} días, "
                              "revisa el sobreprecio."}
        return {"action": "No comprar", "tone": "bad",
                "reason": "Sobreprecio con caída muy lenta: no compensa pagarlo ahora."}
    if phase == "acelerando":
        return {"action": "No comprar", "tone": "bad",
                "reason": "El precio cae y la caída no se frena: el sobreprecio puede "
                          "reducirse, pero hoy no compensa."}
    return {"action": "No comprar", "tone": "bad",
            "reason": "Sobreprecio sin tendencia de subida que lo recupere."}
