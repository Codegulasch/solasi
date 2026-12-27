"""Tagesverlauf in 5-Minuten-Schritten (Solar, Haus, Speicher, Netz, Ladestand) – eine Datei je Tag."""
import os
from datetime import datetime, timedelta

from util import load_json, now_local, save_json

STEP = 300
N = 288
KEYS = ("pv", "house", "bat", "imp", "chg", "soc")     # bat = Abgabe der Speicher, chg = Laden der Speicher
KEEP_DAYS = 400


def _num(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x and abs(x) != float("inf") else None


def slot_of(dt):
    return min((dt.hour * 60 + dt.minute) // 5, N - 1)


class DayLine:
    def __init__(self, folder, clock=now_local, keep=KEEP_DAYS):
        self.folder, self.clock, self.keep = folder, clock, keep
        self._cache = {}

    def _path(self, date):
        return os.path.join(self.folder, date + ".json")

    @staticmethod
    def _valid(date):
        try:
            datetime.strptime(date, "%Y-%m-%d")
            return True
        except (TypeError, ValueError):
            return False

    def _load(self, date):
        if date in self._cache:
            return self._cache[date]
        raw = load_json(self._path(date), None) if self._valid(date) else None
        if not isinstance(raw, dict):
            return None
        day = {k: (list(raw.get(k) or [])[:N] + [None] * N)[:N] for k in KEYS}
        day["bf"] = (list(raw.get("bf") or [])[:N] + [None] * N)[:N]
        self._cache[date] = day
        return day

    def add(self, ts, vals):
        """Trägt einen Punkt ein. ts: Sekunden (Epoche), vals: {pv, house, bat, imp, chg, soc} (None = unbekannt)."""
        dt = datetime.fromtimestamp(ts, self.clock().tzinfo)
        date = dt.strftime("%Y-%m-%d")
        day = self._load(date)
        fresh = day is None
        if fresh:
            day = {k: [None] * N for k in KEYS}
            day["bf"] = [None] * N
            self._cache[date] = day
        i = slot_of(dt)
        for k in KEYS:
            v = _num(vals.get(k))
            day[k][i] = None if v is None else round(v, 1 if k == "soc" else 0)
        day["bf"][i] = None                                       # eigene Aufzeichnung
        save_json(self._path(date), {"d": date, **day})
        if fresh:
            self.prune()

    def fill(self, slots):
        """Füllt leere Felder aus rekonstruierten Werten. slots: [(ts, {pv, house, bat, chg, imp, soc})].
        Eigene Aufzeichnungen werden nie überschrieben. -> Anzahl gefüllter Felder."""
        n, touched = 0, {}
        for ts, vals in slots:
            dt = datetime.fromtimestamp(ts, self.clock().tzinfo)
            date = dt.strftime("%Y-%m-%d")
            day = self._load(date)
            if day is None:
                day = {k: [None] * N for k in KEYS}
                day["bf"] = [None] * N
                self._cache[date] = day
            i = slot_of(dt)
            if day["house"][i] is not None or day["pv"][i] is not None or day["bf"][i]:
                continue
            got = {k: _num(vals.get(k)) for k in KEYS}
            if got["house"] is None and got["pv"] is None:
                continue
            for k in KEYS:
                day[k][i] = None if got[k] is None else round(got[k], 1 if k == "soc" else 0)
            day["bf"][i] = 1
            touched[date] = day
            n += 1
        for date, day in touched.items():
            save_json(self._path(date), {"d": date, **day})
        if touched:
            self.prune()
        return n

    def dates(self):
        try:
            names = os.listdir(self.folder)
        except OSError:
            return []
        return sorted(n[:-5] for n in names if n.endswith(".json") and self._valid(n[:-5]))

    def prune(self):
        for d in self.dates()[:-self.keep]:
            try:
                os.remove(self._path(d))
            except OSError:
                pass
            self._cache.pop(d, None)
        for d in [d for d in self._cache if len(self._cache) > 4][:-4]:
            self._cache.pop(d, None)

    def get(self, date):
        return self._load(date)

    def seed(self, points):
        """Übernimmt den bisherigen 24-Stunden-Verlauf [[ts, pv, house, bat]], falls noch keine Daten da sind."""
        if self.dates():
            return
        for p in points or []:
            if len(p) >= 3:
                self.add(p[0], {"pv": p[1], "house": p[2], "bat": p[3] if len(p) > 3 else None})


def _at(i):
    return f"{i * 5 // 60:02d}:{i * 5 % 60:02d}"


def summarize(day, empty_soc=None):
    """Summen (kWh), Spitzen mit Uhrzeit, Autarkie und 'Speicher leer ab' eines Tages."""
    def wh(k):
        return sum(v for v in day[k] if v is not None) * 5 / 60.0

    def peak(k):
        best = max(((v, -i) for i, v in enumerate(day[k]) if v is not None), default=None)
        best = None if best is None else (best[0], -best[1])
        return None if best is None or best[0] <= 0 else {"w": best[0], "at": _at(best[1])}

    house, imp = wh("house"), wh("imp")
    last_imp = max((i for i, v in enumerate(day["imp"]) if v is not None and v > 50), default=None)
    empty = None
    if empty_soc is not None:
        # erste Zeit nach der letzten Entladung, ab der der Ladestand am Minimum liegt
        for i, v in enumerate(day["soc"]):
            if v is not None and v <= empty_soc and any((b or 0) > 0 for b in day["bat"][:i]):
                empty = _at(i)
                break
    return {"pv_kwh": wh("pv") / 1000, "house_kwh": house / 1000, "imp_kwh": imp / 1000,
            "bat_kwh": wh("bat") / 1000, "chg_kwh": wh("chg") / 1000,
            "pv_peak": peak("pv"), "house_peak": peak("house"),
            "last_imp": None if last_imp is None else _at(last_imp),
            "autarky": None if house <= 0 else max(0.0, min(1.0, 1 - imp / house)),
            "empty_from": empty,
            "points": sum(1 for v in day["house"] if v is not None)}
