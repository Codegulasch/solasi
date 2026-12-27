"""Wärmeerzeuger und Brennstoff: Laufzeit, Lieferungen, Tankstand, Verbrauch, Kosten, Gradtage, Verläufe.

Ein Erzeuger (Öl, Gas, Pellets, Wärmepumpe, Fernwärme, Strom) bekommt seinen Verbrauch aus der besten
vorhandenen Quelle:
  meter     – ein Zähler in Home Assistant (m³, kWh, Liter): Tagesdifferenzen
  integral  – Leistung (W) eines kWh-Erzeugers, über die Zeit aufsummiert
  runtime   – Laufzeit (Leistung über Schwelle, Status oder Betriebsstundenzähler) mal Durchsatz je Stunde;
              der Durchsatz kalibriert sich an Volltank-Lieferungen selbst
  gradtage  – nur Lieferungen und Außentemperatur: der Verbrauch zwischen zwei Volltank-Lieferungen
              wird nach Heizgradtagen auf die Tage verteilt
Alles landet in denselben Größen (Einheit, kWh, Kosten), damit die Statistik für jede Anlage gleich aussieht.
"""
import math
import re
import time
from datetime import datetime, timedelta

from util import now_local

MAX_SOURCES = 4
KEEP_DAYS = 800
SAVE_EVERY = 300
HEAT_LIMIT = 15.0       # ab dieser Tagesmitteltemperatur wird nicht geheizt
ROOM_TEMP = 20.0
FULL_FILL = 0.95        # Tank gilt als „voll“ bei 95 % (Überfüllschutz)
TRACE_STEP = 900        # Raster des Tagesverlaufs (Sekunden)
TRACE_KEEP = 200        # ~50 Stunden
WARM_KEEP = 40          # gemerkte Heizläufe je Raum
GAP = 120.0             # längere Lücken zwischen zwei Messungen zählen nicht als Laufzeit

TYPES = {
    "oil": {"name": "Heizöl", "unit": "l", "kwh": 9.96, "rate": 2.5, "tank": True},
    "gas": {"name": "Gas", "unit": "m³", "kwh": 10.0, "rate": 2.0, "tank": False},
    "pellet": {"name": "Pellets", "unit": "kg", "kwh": 4.8, "rate": 4.0, "tank": True},
    "pump": {"name": "Wärmepumpe", "unit": "kWh", "kwh": 1.0, "rate": 0.0, "tank": False},
    "district": {"name": "Fernwärme", "unit": "kWh", "kwh": 1.0, "rate": 0.0, "tank": False},
    "electric": {"name": "Strom-Heizung", "unit": "kWh", "kwh": 1.0, "rate": 0.0, "tank": False},
}
RUN_KINDS = ("", "power", "state", "hours")
ON_STATES = ("on", "heat", "heating", "true", "running", "active", "open")
TEMP_KEYS = ("boiler", "flow", "ret", "dhw")


def _s(v, n=120):
    return str(v or "").strip()[:n]


def _f(v, lo, hi, default):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or abs(x) == float("inf"):
        return default
    return max(lo, min(hi, x))


def _num(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x and abs(x) != float("inf") else None


def clean_sources(raw):
    out, seen = [], set()
    for s in raw if isinstance(raw, list) else []:
        if not isinstance(s, dict) or s.get("type") not in TYPES:
            continue
        typ = s["type"]
        t = TYPES[typ]
        name = _s(s.get("name"), 40) or t["name"]
        sid = "".join(c for c in str(s.get("id") or name).lower() if c.isalnum() or c in "_-")[:30] or typ
        base, n = sid, 2
        while sid in seen:
            sid = f"{base}{n}"
            n += 1
        seen.add(sid)
        run = s.get("run") if isinstance(s.get("run"), dict) else {}
        kind = run.get("kind") if run.get("kind") in RUN_KINDS else ""
        rent = _s(run.get("entity"))
        meter = s.get("meter") if isinstance(s.get("meter"), dict) else {}
        tanks = []
        if t["tank"]:
            for i, x in enumerate(s.get("tanks") if isinstance(s.get("tanks"), list) else []):
                if isinstance(x, dict):
                    tanks.append({"name": _s(x.get("name"), 30) or f"Tank {i + 1}", "capacity": _f(x.get("capacity"), 50, 50000, 1000.0)})
            tanks = tanks[:4]
        temps = s.get("temps") if isinstance(s.get("temps"), dict) else {}
        lv = s.get("levels") if isinstance(s.get("levels"), dict) else {}
        out.append({"id": sid, "name": name, "type": typ,
                    "run": {"kind": kind if rent else "", "entity": rent, "threshold": _f(run.get("threshold"), 0, 5000, 80.0)},
                    "rate": _f(s.get("rate"), 0, 50, t["rate"]),
                    "meter": {"entity": _s(meter.get("entity")), "factor": _f(meter.get("factor"), 0.0001, 10000, 1.0)},
                    "kwh": _f(s.get("kwh"), 0.01, 50, t["kwh"]),
                    "price": _f(s.get("price"), 0, 100, 0.0),
                    "power_kw": _f(s.get("power_kw"), 0, 5000, 0.0),
                    "levels": {"entity": _s(lv.get("entity")), "min": _f(lv.get("min"), 0, 50, 0.85), "max": _f(lv.get("max"), 0, 50, 2.7),
                               "steps": int(_f(lv.get("steps"), 2, 12, 5))},
                    "tanks": tanks,
                    "temps": {k: _s(temps.get(k)) for k in TEMP_KEYS}})
        if len(out) >= MAX_SOURCES:
            break
    return out


def valid_date(d):
    try:
        datetime.strptime(str(d), "%Y-%m-%d")
        return True
    except ValueError:
        return False


def clean_prices(raw):
    """Preisliste je Brennstoff mit „gültig ab“: [{fuel, price, from}] (Preis je Einheit, bei Pellets je kg)."""
    out = []
    for p in raw if isinstance(raw, list) else []:
        if not isinstance(p, dict) or p.get("fuel") not in TYPES:
            continue
        price = _f(p.get("price"), 0, 100, None)
        if price is None or price <= 0:
            continue
        frm = str(p.get("from") or "")
        out.append({"fuel": p["fuel"], "price": round(price, 4), "from": frm if valid_date(frm) else ""})
    out.sort(key=lambda x: (x["fuel"], x["from"]))
    return out[:80]


def clean_price_src(raw):
    """Live-Preisquelle je Brennstoff: eine Home-Assistant-Entität (z. B. von einem Preisportal) mal Faktor."""
    out, seen = [], set()
    for p in raw if isinstance(raw, list) else []:
        if not isinstance(p, dict) or p.get("fuel") not in TYPES or p["fuel"] in seen:
            continue
        ent = _s(p.get("entity"))
        if not ent:
            continue
        seen.add(p["fuel"])
        out.append({"fuel": p["fuel"], "entity": ent, "factor": _f(p.get("factor"), 0.0001, 10000, 1.0)})
    return out


def _r(v, n=2):
    return None if v is None else round(v, n)


class Fuel:
    def __init__(self, ha, get_cfg, path, save=None, load=None, clock=time.time):
        self.ha, self.get_cfg, self.path, self.clock = ha, get_cfg, path, clock
        self._save, self._load = save, load
        self.data = {"temps": {}, "rooms": {}, "src": {}, "trace": {}, "warm": {}, "prices": {}}
        self._runs = {}
        if load:
            raw = load(path, {})
            if isinstance(raw, dict):
                for k in self.data:
                    if isinstance(raw.get(k), dict):
                        self.data[k] = raw[k]
        self._last_ts = None
        self._last_save = 0.0
        self._dirty = False

    # ---------- Grundlagen ----------
    def cfg(self):
        return self.get_cfg() or {}

    def sources(self):
        return self.cfg().get("sources") or []

    def source(self, sid):
        for s in self.sources():
            if s["id"] == sid:
                return s
        return None

    def _tz(self):
        return now_local().tzinfo

    def _day(self, ts):
        return datetime.fromtimestamp(ts, self._tz()).strftime("%Y-%m-%d")

    def _hour(self, ts):
        return datetime.fromtimestamp(ts, self._tz()).hour

    def _noon(self, date):
        d = datetime.strptime(date, "%Y-%m-%d").replace(hour=12, tzinfo=self._tz())
        return d.timestamp()

    @staticmethod
    def _valid(date):
        try:
            datetime.strptime(str(date), "%Y-%m-%d")
            return True
        except ValueError:
            return False

    @staticmethod
    def _range(a, b, after=False):
        """Datumsliste von a bis b (a nur, wenn after=False)."""
        d0 = datetime.strptime(a, "%Y-%m-%d").date() + timedelta(days=1 if after else 0)
        d1 = datetime.strptime(b, "%Y-%m-%d").date()
        out = []
        while d0 <= d1:
            out.append(d0.strftime("%Y-%m-%d"))
            d0 += timedelta(days=1)
        return out

    def _sd(self, sid):
        d = self.data["src"].setdefault(sid, {})
        d.setdefault("days", {})
        d.setdefault("dels", [])
        d.setdefault("reads", [])
        d.setdefault("calib", None)
        d.setdefault("last", {})
        return d

    def method(self, src):
        if src["meter"]["entity"]:
            return "meter"
        if src["run"]["entity"]:
            if TYPES[src["type"]]["unit"] == "kWh" and src["run"]["kind"] == "power":
                return "integral"
            if TYPES[src["type"]]["rate"] > 0 or src["rate"] > 0:
                return "runtime"
        if TYPES[src["type"]]["tank"]:
            return "gradtage"
        return "none"

    def rate(self, src, sd):
        c = sd.get("calib")
        return c["rate"] if c and c.get("rate") else src["rate"]

    def price_on(self, src, sd, day):
        """Gültiger Preis je Einheit an einem Tag: der jüngste Preis bis dahin – aus Lieferung, Preisliste oder Live-Quelle."""
        c = []
        for d in sd["dels"]:
            if d.get("price") and d["date"] <= day:
                c.append((d["date"], 3, d["price"]))
        for p in self.cfg().get("prices") or []:
            if p["fuel"] == src["type"] and (p["from"] or "0000-00-00") <= day:
                c.append((p["from"] or "0000-00-00", 2, p["price"]))
        for d, v in (self.data["prices"].get(src["type"]) or {}).items():
            if d <= day:
                c.append((d, 1, v))
        if c:
            return max(c)[2]
        return src["price"]

    def price(self, src, sd):
        return self.price_on(src, sd, self._day(self.clock()))

    def price_info(self):
        """Je Brennstoff, der gebraucht wird: heutiger Preis, woher er kommt, Live-Wert."""
        out, today = [], self._day(self.clock())
        cfg = self.cfg()
        for typ in dict.fromkeys(s["type"] for s in self.sources()):
            src = next(s for s in self.sources() if s["type"] == typ)
            sd = self._sd(src["id"])
            now = self.price_on(src, sd, today)
            origin = "none"
            cands = []
            for d in sd["dels"]:
                if d.get("price") and d["date"] <= today:
                    cands.append((d["date"], 3, "Lieferung", d["price"]))
            for p in cfg.get("prices") or []:
                if p["fuel"] == typ and (p["from"] or "0000-00-00") <= today:
                    cands.append((p["from"] or "0000-00-00", 2, "Preisliste", p["price"]))
            for d, v in (self.data["prices"].get(typ) or {}).items():
                if d <= today:
                    cands.append((d, 1, "Live-Quelle", v))
            since = None
            if cands:
                m = max(cands)
                origin, since = m[2], (m[0] if m[0] != "0000-00-00" else None)
            elif src["price"]:
                origin = "Einstellung"
            ps = next((x for x in cfg.get("price_src") or [] if x["fuel"] == typ), None)
            live = None
            if ps:
                v = _num(self.ha.state(ps["entity"]))
                live = None if v is None else round(v * ps["factor"], 4)
            out.append({"fuel": typ, "name": TYPES[typ]["name"], "unit": TYPES[typ]["unit"], "now": _r(now, 4) if now else None,
                        "origin": origin, "since": since, "live": live,
                        "entity": ps["entity"] if ps else "", "factor": ps["factor"] if ps else 1.0})
        return out

    def capacity(self, src):
        return sum(t["capacity"] for t in src["tanks"])

    # ---------- Messwerte ----------
    def _watts(self, eid):
        v = _num(self.ha.state(eid))
        if v is None:
            return None
        return v * 1000.0 if str(self.ha.attr(eid, "unit_of_measurement") or "").lower() == "kw" else v

    def outdoor_temp(self):
        eid = self.cfg().get("outdoor") or ""
        if not eid:
            return None
        if eid.startswith("weather."):
            return _num(self.ha.attr(eid, "temperature"))
        return _num(self.ha.state(eid))

    def _dirty_save(self, force=False):
        self._dirty = True
        ts = self.clock()
        if self._save and (force or ts - self._last_save >= SAVE_EVERY):
            self._prune()
            self._save(self.path, self.data)
            self._last_save, self._dirty = ts, False

    def flush(self):
        if self._dirty:
            self._dirty_save(True)

    def _prune(self):
        keep = (datetime.fromtimestamp(self.clock(), self._tz()) - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d")
        for k in ("temps", "rooms"):
            for d in [d for d in self.data[k] if d < keep]:
                del self.data[k][d]
        for log in self.data["prices"].values():
            for d in [d for d in log if d < keep]:
                del log[d]
        for sd in self.data["src"].values():
            for d in [d for d in sd.get("days", {}) if d < keep]:
                del sd["days"][d]

    # ---------- Aufzeichnung ----------
    def tick(self, room_views=None):
        ts = self.clock()
        day = self._day(ts)
        dt = 0.0 if self._last_ts is None else max(0.0, min(ts - self._last_ts, GAP))
        self._last_ts = ts
        for src in self.sources():
            sd = self._sd(src["id"])
            last, dd = sd["last"], sd["days"].setdefault(day, {})
            method, run = self.method(src), src["run"]
            if run["kind"]:
                on = None
                if run["kind"] == "power":
                    w = self._watts(run["entity"])
                    on = None if w is None else w >= run["threshold"]
                    if method == "integral" and w is not None and w > 0:
                        dd["use"] = dd.get("use", 0.0) + w / 1000.0 * dt / 3600.0
                elif run["kind"] == "state":
                    st = self.ha.state(run["entity"])
                    on = None if st in (None, "unavailable", "unknown") else str(st).lower() in ON_STATES
                else:
                    h = _num(self.ha.state(run["entity"]))
                    if h is not None:
                        prev = last.get("hours")
                        if prev is not None and 0 < h - prev <= 2:
                            dd["run"] = dd.get("run", 0.0) + (h - prev) * 3600.0
                            hr = dd.setdefault("hr", [0.0] * 24)
                            hr[self._hour(ts)] += (h - prev) * 3600.0
                            on = True
                        elif prev is not None:
                            on = False
                        last["hours"] = h
                if on is not None:
                    if on and run["kind"] != "hours":
                        dd["run"] = dd.get("run", 0.0) + dt
                        hr = dd.setdefault("hr", [0.0] * 24)
                        hr[self._hour(ts)] += dt
                        lr = self.level_rate(src)
                        if lr is not None:
                            dd["lu"] = dd.get("lu", 0.0) + lr * dt / 3600.0
                            dd["lr"] = dd.get("lr", 0.0) + dt
                    if on and last.get("on") is False:
                        dd["starts"] = dd.get("starts", 0) + 1
                    last["on"] = on
                dd.setdefault("run", 0.0)
            m = src["meter"]
            if m["entity"]:
                v = _num(self.ha.state(m["entity"]))
                if v is not None:
                    v *= m["factor"]
                    prev = last.get("meter")
                    if prev is not None and 0 <= v - prev <= 1e6:
                        dd["use"] = dd.get("use", 0.0) + (v - prev)
                    last["meter"] = v
                dd.setdefault("use", 0.0)
            elif method == "integral":
                dd.setdefault("use", 0.0)
        for ps in self.cfg().get("price_src") or []:
            v = _num(self.ha.state(ps["entity"]))
            if v is not None and 0 < v * ps["factor"] < 100:
                self.data["prices"].setdefault(ps["fuel"], {})[day] = round(v * ps["factor"], 4)
        t = self.outdoor_temp()
        if t is not None:
            tt = self.data["temps"].setdefault(day, [0.0, 0])
            tt[0] += t
            tt[1] += 1
        if room_views:
            rd = self.data["rooms"].setdefault(day, {})
            for v in room_views:
                if not v.get("online"):
                    continue
                x = rd.setdefault(v["id"], [0, 0.0, 0.0, 0.0, 0])      # n, Ist-Summe, Soll-Summe, Heizsekunden, n Soll
                if v.get("cur") is not None:
                    x[0] += 1
                    x[1] += v["cur"]
                if v.get("target") is not None and v.get("mode") != "off":
                    x[4] += 1
                    x[2] += v["target"]
                if v.get("heating"):
                    x[3] += dt
        self._trace(ts, room_views)
        self._dirty_save()

    # ---------- Tagesverlauf (15-Minuten-Raster) und Aufheizzeit ----------
    def _trace(self, ts, room_views):
        key = str(int(ts // TRACE_STEP))
        b = self.data["trace"].setdefault(key, {})
        o = self.outdoor_temp()
        if o is not None:
            b["o"] = round(o, 1)
        if any(s["last"].get("on") for s in (self._sd(x["id"]) for x in self.sources())):
            b["bn"] = 1
        elif self.sources():
            b.setdefault("bn", 0)
        rr = b.setdefault("r", {})
        seen = set()
        for v in room_views or []:
            seen.add(v["id"])
            on = bool(v.get("online"))
            old = rr.get(v["id"]) or [None, None, 0]
            rr[v["id"]] = [None if not on or v.get("cur") is None else round(v["cur"], 1),
                           None if not on or v.get("target") is None or v.get("mode") == "off" else round(v["target"], 1),
                           1 if (v.get("heating") or old[2]) else 0]
            self._warm_step(ts, v)
        if len(self.data["trace"]) > TRACE_KEEP:
            for k in sorted(self.data["trace"], key=int)[:len(self.data["trace"]) - TRACE_KEEP]:
                del self.data["trace"][k]

    def _warm_step(self, ts, v):
        """Misst, wie lange ein Raum für ein Grad braucht: ein Heizlauf von Anfang bis Ende."""
        rid, run = v["id"], self._runs.get(v["id"])
        if v.get("heating") and v.get("online") and v.get("cur") is not None:
            if run is None:
                self._runs[rid] = [ts, v["cur"], ts, v["cur"]]
            else:
                run[2], run[3] = ts, v["cur"]
            return
        if run is not None:
            del self._runs[rid]
            dur, rise = run[2] - run[0], run[3] - run[1]
            if dur >= 600 and rise >= 0.3:
                smp = self.data["warm"].setdefault(rid, [])
                smp.append(round(max(5.0, min(600.0, dur / 60.0 / rise)), 1))
                del smp[:-WARM_KEEP]

    def warm(self, rid):
        """Minuten je Grad (Mittelwert der Heizläufe) oder None, solange zu wenig gemessen wurde."""
        smp = sorted(self.data["warm"].get(rid) or [])
        if len(smp) < 3:
            return None
        return round(smp[len(smp) // 2])

    def trace(self, hours=24, room=None):
        """Verlauf der letzten Stunden: Haus-Ø, Außen, Brenner und – wenn gewünscht – ein Raum."""
        hours = int(max(1, min(int(hours), TRACE_KEEP * TRACE_STEP // 3600)))
        now = int(self.clock() // TRACE_STEP)
        n = hours * 3600 // TRACE_STEP
        pts = []
        for i in range(now - n + 1, now + 1):
            b = self.data["trace"].get(str(i))
            if not b:
                pts.append({"t": i * TRACE_STEP, "house": None, "outdoor": None, "burner": None, "cur": None, "target": None, "heat": None})
                continue
            cur = [x[0] for x in (b.get("r") or {}).values() if x[0] is not None]
            r = (b.get("r") or {}).get(room) if room else None
            pts.append({"t": i * TRACE_STEP, "house": round(sum(cur) / len(cur), 1) if cur else None, "outdoor": b.get("o"),
                        "burner": b.get("bn"), "cur": r[0] if r else None, "target": r[1] if r else None, "heat": r[2] if r else None})
        return {"step": TRACE_STEP, "points": pts}

    # ---------- Verbrauch ----------
    def _gt(self, day):
        t = self.data["temps"].get(day)
        if not t or not t[1]:
            return None
        m = t[0] / t[1]
        return max(0.0, ROOM_TEMP - m) if m < HEAT_LIMIT else 0.0

    def _gt_estimate(self, sd):
        dels = sorted(sd["dels"], key=lambda x: (x["date"], x["ts"]))
        fulls = [d for d in dels if d.get("full")]
        est, k = {}, None
        for a, b in zip(fulls, fulls[1:]):
            amount = sum(d["amount"] for d in dels if (d["date"], d["ts"]) > (a["date"], a["ts"]) and (d["date"], d["ts"]) <= (b["date"], b["ts"]))
            days = self._range(a["date"], b["date"], after=True)
            if not days or amount <= 0:
                continue
            gts = [self._gt(d) or 0.0 for d in days]
            tot = sum(gts)
            w = gts if tot > 0 else [1.0] * len(days)
            for d, wi in zip(days, w):
                est[d] = amount * wi / sum(w)
            if tot > 0:
                k = amount / tot
        if fulls and k:
            today = self._day(self.clock())
            if fulls[-1]["date"] < today:
                for d in self._range(fulls[-1]["date"], today, after=True):
                    g = self._gt(d)
                    if g is not None:
                        est[d] = k * g
        return est

    def level_active(self, src):
        return bool(src["levels"]["entity"]) and src["run"]["kind"] in ("power", "state")

    def level_rate(self, src):
        """Durchsatz je Stunde bei der gerade laufenden Leistungsstufe (linear zwischen Minimum und Maximum)."""
        if not self.level_active(src):
            return None
        lv = src["levels"]
        st = self.ha.state(lv["entity"])
        m = re.search(r"\d+(?:[.,]\d+)?", str(st or ""))
        n = float(m.group(0).replace(",", ".")) if m else None
        if n is None or lv["steps"] < 2:
            return (lv["min"] + lv["max"]) / 2.0
        n = max(1.0, min(float(lv["steps"]), n))
        return lv["min"] + (lv["max"] - lv["min"]) * (n - 1.0) / (lv["steps"] - 1.0)

    def _run_use(self, src, sd, v, factor=None):
        """Verbrauch eines Tages aus der Laufzeit: je Stufe gemessen, der Rest mit dem mittleren Stufen-Durchsatz."""
        if self.level_active(src) and "lu" in v:
            f = factor if factor is not None else ((sd.get("calib") or {}).get("factor") or 1.0)
            avg = (src["levels"]["min"] + src["levels"]["max"]) / 2.0
            return (v["lu"] + max(0.0, v.get("run", 0.0) - v.get("lr", 0.0)) / 3600.0 * avg) * f
        if self.level_active(src):
            f = factor if factor is not None else ((sd.get("calib") or {}).get("factor") or 1.0)
            return v["run"] / 3600.0 * (src["levels"]["min"] + src["levels"]["max"]) / 2.0 * f
        return v["run"] / 3600.0 * self.rate(src, sd)

    def use_map(self, src):
        """Verbrauch je Tag in der Einheit des Brennstoffs (nur Tage mit Daten)."""
        sd = self._sd(src["id"])
        m = self.method(src)
        if m in ("meter", "integral"):
            return {d: v["use"] for d, v in sd["days"].items() if "use" in v}
        if m == "runtime":
            return {d: self._run_use(src, sd, v) for d, v in sd["days"].items() if "run" in v}
        if m == "gradtage":
            return self._gt_estimate(sd)
        return {}

    def _anchors(self, src, sd):
        """Zeitpunkte mit bekanntem Tankstand: Volltank-Lieferung, Lieferung mit Stand danach, Ablesung."""
        cap = self.capacity(src)
        out = []
        for d in sd["dels"]:
            lvl = d.get("level")
            if lvl is None and d.get("full") and cap:
                lvl = cap * FULL_FILL
            if lvl is not None:
                out.append((d["ts"], float(lvl), d["date"], "delivery"))
        for r in sd["reads"]:
            out.append((r["ts"], float(r["level"]), self._day(r["ts"]), "reading"))
        return sorted(out)

    def _recalibrate(self, src, sd):
        """Durchsatz aus den beiden jüngsten Tankständen und der Laufzeit dazwischen (Lieferung oder Ablesung)."""
        if self.method(src) != "runtime":
            return
        anc = self._anchors(src, sd)
        if len(anc) < 2:
            return
        a, b = anc[-2], anc[-1]
        amount = a[1] + sum(d["amount"] for d in sd["dels"] if a[0] < d["ts"] <= b[0]) - b[1]
        days = self._range(a[2], b[2], after=True)
        cap = self.capacity(src)
        if not days or amount <= 0 or (cap and amount < 0.03 * cap):
            return
        have = [(d, sd["days"][d]) for d in days if d in sd["days"] and "run" in sd["days"][d]]
        if len(have) < 0.8 * len(days):
            return
        hours = sum(x["run"] for _, x in have) / 3600.0
        if hours < 8:
            return
        if self.level_active(src):
            pred = sum(self._run_use(src, sd, x, factor=1.0) for _, x in have)
            if pred <= 0:
                return
            sd["calib"] = {"factor": round(max(0.4, min(2.5, amount / pred)), 3), "hours": round(hours, 1), "amount": round(amount, 1), "at": b[2], "kind": b[3]}
        else:
            sd["calib"] = {"rate": round(max(0.2, min(30.0, amount / hours)), 2), "hours": round(hours, 1), "amount": round(amount, 1), "at": b[2], "kind": b[3]}

    def _level(self, src, sd, use):
        cap = self.capacity(src)
        refs = []
        for d in sd["dels"]:
            lvl = d.get("level")
            if lvl is None and d.get("full") and cap:
                lvl = cap * FULL_FILL
            if lvl is not None:
                refs.append((d["ts"], lvl, "delivery", d["date"]))
        for r in sd["reads"]:
            refs.append((r["ts"], r["level"], "reading", self._day(r["ts"])))
        if not refs:
            return None
        _, lvl, kind, rdate = max(refs)
        since = sum(v for d, v in use.items() if d > rdate and v)
        rem = max(0.0, lvl - since)
        if cap:
            rem = min(rem, cap)
        return {"amount": round(rem), "ref": round(lvl), "kind": kind, "at": rdate, "since": round(since, 1),
                "pct": round(100 * rem / cap) if cap else None}

    def _avg_daily(self, use, days=14):
        today = self._day(self.clock())
        vals = []
        d = datetime.strptime(today, "%Y-%m-%d").date()
        for i in range(1, days + 1):
            v = use.get((d - timedelta(days=i)).strftime("%Y-%m-%d"))
            if v is not None:
                vals.append(v)
        return sum(vals) / len(vals) if len(vals) >= 3 else None

    def _totals(self, src, sd, use, start, end):
        tot = sum(v for d, v in use.items() if start <= d <= end and v)
        cost = sum(v * self.price_on(src, sd, d) for d, v in use.items() if start <= d <= end and v)
        return {"use": round(tot, 1), "kwh": round(tot * src["kwh"]), "cost": round(cost, 2)}

    # ---------- Ansichten ----------
    def source_view(self, src):
        sd = self._sd(src["id"])
        t = TYPES[src["type"]]
        use = self.use_map(src)
        today = self._day(self.clock())
        d0 = datetime.strptime(today, "%Y-%m-%d").date()
        month, year = today[:8] + "01", today[:5] + "01-01"
        yago = (d0 - timedelta(days=365)).strftime("%Y-%m-%d")
        dd = sd["days"].get(today, {})
        level = self._level(src, sd, use) if t["tank"] else None
        avg = self._avg_daily(use)
        rng = None
        if level and avg and avg > 0:
            rng = round(level["amount"] / avg)
        price = self.price(src, sd)
        temps = {}
        for k in TEMP_KEYS:
            e = src["temps"].get(k)
            temps[k] = _num(self.ha.state(e)) if e else None
        run = src["run"]
        power = self._watts(run["entity"]) if run["kind"] == "power" else None
        return {"id": src["id"], "name": src["name"], "type": src["type"], "unit": t["unit"], "kwh_per_unit": src["kwh"],
                "method": self.method(src), "tank": t["tank"], "rate": src["rate"], "rate_used": _r(self.rate(src, sd)),
                "calib": sd.get("calib"), "level_rate": _r(self.level_rate(src), 2), "levels_on": self.level_active(src), "running": sd["last"].get("on"), "power": _r(power, 0),
                "run_today_min": round(dd.get("run", 0.0) / 60.0) if "run" in dd else None, "starts_today": dd.get("starts") if "run" in dd else None,
                "use_today": _r(use.get(today)), "avg_daily": _r(avg), "range_days": rng, "price": price,
                "level": level, "capacity": self.capacity(src) or None,
                "tanks": [{"name": x["name"], "capacity": x["capacity"]} for x in src["tanks"]],
                "temps": temps,
                "totals": {"month": self._totals(src, sd, use, month, today), "year": self._totals(src, sd, use, year, today),
                           "last365": self._totals(src, sd, use, (d0 - timedelta(days=364)).strftime("%Y-%m-%d"), today),
                           "prev365": self._totals(src, sd, use, (d0 - timedelta(days=729)).strftime("%Y-%m-%d"), yago) if any(d <= yago for d in use) else None},
                "deliveries": [{k: d.get(k) for k in ("id", "date", "amount", "price", "full", "level")} for d in sorted(sd["dels"], key=lambda x: (x["date"], x["ts"]), reverse=True)[:30]],
                "readings": [{"id": r["id"], "at": r["ts"], "level": r["level"], "tanks": r.get("tanks")} for r in sorted(sd["reads"], key=lambda x: x["ts"], reverse=True)[:30]]}

    def view(self):
        return {"outdoor": _r(self.outdoor_temp(), 1), "sources": [self.source_view(s) for s in self.sources()], "prices": self.price_info()}

    def _hours(self, sd, n=14):
        """Laufzeit je Stunde (Minuten) der letzten n Tage – für die Heatmap „Wann läuft der Erzeuger?“."""
        d1 = datetime.strptime(self._day(self.clock()), "%Y-%m-%d").date()
        dates = [(d1 - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(n - 1, -1, -1)]
        rows = []
        for d in dates:
            hr = (sd["days"].get(d) or {}).get("hr")
            rows.append([round(x / 60.0, 1) for x in hr] if hr else None)
        if not any(rows):
            return None
        return {"dates": dates, "rows": rows}

    def curve(self, days=365):
        """Heizkennlinie: Tagesenergie über Außentemperatur, linear angepasst unterhalb der Heizgrenze."""
        d1 = datetime.strptime(self._day(self.clock()), "%Y-%m-%d").date()
        dates = [(d1 - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(days - 1, -1, -1)]
        uses = [(self.use_map(s), s["kwh"]) for s in self.sources()]
        pts = []
        for d in dates:
            t = self.data["temps"].get(d)
            if not t or not t[1]:
                continue
            vals = [u[d] * k for u, k in uses if u.get(d) is not None]
            if vals:
                pts.append([round(t[0] / t[1], 1), round(sum(vals), 1), d])
        fit = [p for p in pts if p[0] < HEAT_LIMIT and p[2] != self._day(self.clock())]
        out = {"points": pts[-120:], "a": None, "b": None, "r2": None, "n": len(fit)}
        if len(fit) >= 7:
            mx, my = sum(p[0] for p in fit) / len(fit), sum(p[1] for p in fit) / len(fit)
            sxx = sum((p[0] - mx) ** 2 for p in fit)
            if sxx > 1.0:
                b = sum((p[0] - mx) * (p[1] - my) for p in fit) / sxx
                a = my - b * mx
                ss = sum((p[1] - my) ** 2 for p in fit)
                res = sum((p[1] - (a + b * p[0])) ** 2 for p in fit)
                out.update({"a": round(a, 2), "b": round(b, 3), "r2": round(1 - res / ss, 2) if ss > 0 else None})
        return out

    def stats(self, days=30):
        days = int(max(1, min(int(days), KEEP_DAYS)))
        d1 = datetime.strptime(self._day(self.clock()), "%Y-%m-%d").date()
        dates = [(d1 - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(days - 1, -1, -1)]
        temps = []
        for d in dates:
            t = self.data["temps"].get(d)
            temps.append(round(t[0] / t[1], 1) if t and t[1] else None)
        out = {"days": dates, "outdoor": temps, "gt": [_r(self._gt(d), 1) for d in dates], "sources": [], "rooms": []}
        for src in self.sources():
            sd = self._sd(src["id"])
            use = self.use_map(src)
            price = self.price(src, sd)
            ser = [None if use.get(d) is None else round(use[d], 2) for d in dates]
            cost = [None if v is None else round(v * self.price_on(src, sd, d), 2) for v, d in zip(ser, dates)]
            prev = None
            pdates = [(datetime.strptime(d, "%Y-%m-%d").date() - timedelta(days=365)).strftime("%Y-%m-%d") for d in dates]
            pv = [use.get(d) for d in pdates]
            if any(v is not None for v in pv):
                prev = round(sum(v for v in pv if v), 1)
            tot = sum(v for v in ser if v)
            out["sources"].append({"id": src["id"], "name": src["name"], "type": src["type"], "unit": TYPES[src["type"]]["unit"],
                                   "method": self.method(src), "use": ser, "hours": self._hours(sd),
                                   "kwh": [None if v is None else round(v * src["kwh"], 1) for v in ser],
                                   "cost": cost,
                                   "total": {"use": round(tot, 1), "kwh": round(tot * src["kwh"]), "cost": round(sum(c for c in cost if c), 2), "prev_use": prev,
                                             "prev_kwh": None if prev is None else round(prev * src["kwh"])}})
        pd = [(datetime.strptime(d, "%Y-%m-%d").date() - timedelta(days=365)).strftime("%Y-%m-%d") for d in dates]
        out["gt_prev"] = round(sum(self._gt(d) or 0 for d in pd), 1)
        out["curve"] = self.curve()
        for r in self.cfg().get("rooms") or []:
            cur, tgt, heat = [], [], []
            for d in dates:
                x = (self.data["rooms"].get(d) or {}).get(r["id"])
                cur.append(round(x[1] / x[0], 1) if x and x[0] else None)
                tgt.append(round(x[2] / x[4], 1) if x and len(x) > 4 and x[4] else None)
                heat.append(round(x[3] / 60.0) if x else None)
            out["rooms"].append({"id": r["id"], "name": r["name"], "cur": cur, "target": tgt, "heat_min": heat})
        return out

    # ---------- Eingaben ----------
    def add_delivery(self, sid, date, amount, price=None, full=False, level=None):
        src = self.source(sid)
        if not src or not TYPES[src["type"]]["tank"] or not self._valid(date):
            return False
        amount = _f(amount, 0, 200000, None)
        if not amount:
            return False
        sd = self._sd(sid)
        same = sum(1 for d in sd["dels"] if d["date"] == date)
        item = {"id": f"{int(self.clock() * 1000):x}{same}", "date": date, "ts": self._noon(date) + same,
                "amount": round(amount, 1), "price": _f(price, 0, 100, 0.0) or None, "full": bool(full)}
        lv = _f(level, 0, 500000, None) if level not in (None, "") else None
        if lv is not None and not full:
            item["level"] = round(lv)
        sd["dels"].append(item)
        self._recalibrate(src, sd)
        self._dirty_save(True)
        return True

    def del_delivery(self, sid, did):
        src = self.source(sid)
        if not src:
            return False
        sd = self._sd(sid)
        n = len(sd["dels"])
        sd["dels"] = [d for d in sd["dels"] if d["id"] != did]
        if len(sd["dels"]) == n:
            return False
        self._recalibrate(src, sd)
        self._dirty_save(True)
        return True

    def add_reading(self, sid, level, tanks=None, ts=None):
        src = self.source(sid)
        if not src or not TYPES[src["type"]]["tank"]:
            return False
        tl = [x for x in (_f(t, 0, 500000, None) for t in (tanks or [])) if x is not None]
        lvl = sum(tl) if tl else _f(level, 0, 500000, None)
        if lvl is None:
            return False
        ts = ts or self.clock()
        sd = self._sd(sid)
        sd["reads"].append({"id": f"{int(ts * 1000):x}", "ts": ts, "level": round(lvl), "tanks": [round(x) for x in tl] or None})
        sd["reads"] = sd["reads"][-200:]
        self._recalibrate(src, sd)
        self._dirty_save(True)
        return True

    def del_reading(self, sid, rid):
        if not self.source(sid):
            return False
        sd = self._sd(sid)
        n = len(sd["reads"])
        sd["reads"] = [r for r in sd["reads"] if r["id"] != rid]
        if len(sd["reads"]) == n:
            return False
        self._recalibrate(self.source(sid), sd)
        self._dirty_save(True)
        return True
