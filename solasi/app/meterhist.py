"""Tagesverbrauch eines Zählers aus dem Verlauf von Home Assistant (für die Kachel-Statistik)."""
from datetime import datetime, timezone

from util import now_local


def _tz():
    return now_local().tzinfo or timezone.utc


def _local_date(ts):
    return datetime.fromtimestamp(ts, _tz()).strftime("%Y-%m-%d")


def _f(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v == v else None


def daily_from_stats(rows):
    """rows: [{start, change}] der Langzeitstatistik (stündlich) -> {datum: verbrauch}."""
    out = {}
    for r in rows or []:
        c = _f(r.get("change"))
        st = r.get("start")
        if c is None or st is None:
            continue
        ts = st / 1000.0 if isinstance(st, (int, float)) else datetime.fromisoformat(str(st).replace("Z", "+00:00")).timestamp()
        d = _local_date(ts)
        out[d] = out.get(d, 0.0) + max(c, 0.0)
    return out


def daily_from_history(points):
    """points: [(ts, state)] -> {datum: verbrauch} aus der Differenz der Tagesendstände.
    Zählerrückgänge (Tausch, Reset) zählen nicht negativ."""
    last = {}
    first = {}
    for ts, state in sorted(points or []):
        v = _f(state)
        if v is None:
            continue
        d = _local_date(ts)
        first.setdefault(d, v)
        last[d] = v
    out, prev = {}, None
    for d in sorted(last):
        base = prev if prev is not None else first[d]
        out[d] = max(last[d] - base, 0.0)
        prev = last[d]
    return out


def fill(daily, days):
    """Lückenlos die letzten `days` Tage (fehlende Tage = None), älteste zuerst."""
    from datetime import timedelta
    today = now_local().date()
    res = []
    for i in range(days - 1, -1, -1):
        d = (today - timedelta(days=i)).strftime("%Y-%m-%d")
        v = daily.get(d)
        res.append({"date": d, "value": None if v is None else round(v, 4)})
    return res


LITERS = {"m³": 1000.0, "m3": 1000.0, "l": 1.0, "L": 1.0, "liter": 1.0}
NIGHT = range(0, 5)          # 00:00 bis 05:00 Uhr


def hourly_from_stats(rows):
    """rows: [{start, change}] (stündlich) -> {Datum: [24 Werte oder None]} in der Einheit des Zählers."""
    out = {}
    for r in rows or []:
        c = _f(r.get("change"))
        st = r.get("start")
        if c is None or st is None:
            continue
        ts = st / 1000.0 if isinstance(st, (int, float)) else datetime.fromisoformat(str(st).replace("Z", "+00:00")).timestamp()
        dt = datetime.fromtimestamp(ts, _tz())
        d = dt.strftime("%Y-%m-%d")
        arr = out.setdefault(d, [None] * 24)
        arr[dt.hour] = (arr[dt.hour] or 0.0) + max(c, 0.0)
    return out


def night_base(hours):
    """Nachtgrundlast: (Minimum, Mittel) der Stunden 00–05 Uhr; None, wenn Stunden fehlen."""
    vals = [hours[h] for h in NIGHT if h < len(hours)]
    if not vals or any(v is None for v in vals):
        return None
    return {"min": min(vals), "avg": sum(vals) / len(vals)}


def leak_found(hours, threshold):
    """Leck-Verdacht: in jeder Nachtstunde fließt mehr als `threshold` (gleiche Einheit wie hours)."""
    nb = night_base(hours)
    return bool(nb and nb["min"] > threshold)
