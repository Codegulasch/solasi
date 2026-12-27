"""Wärme: Heizkörper-Thermostate (z. B. tado) anzeigen und steuern, Wärmepumpe über Sensoren anzeigen.

Die Räume sind Home-Assistant-`climate`-Entitäten. SOLASI liest Ist-/Soll-Temperatur und Heizzustand und schickt
Befehle über die normalen climate-Dienste (set_temperature, set_hvac_mode). „Auto“ gibt den Raum an den Zeitplan
des Herstellers zurück (bei tado: hvac_mode auto bzw. heat). Ein Boost setzt eine höhere Solltemperatur für einige
Minuten und stellt danach wieder auf Auto.
"""
import math
import os
import time

import fuel as fuel_mod

MAX_ROOMS = 24
MODES = ("auto", "boost", "off")
SCENES = ("auto", "comfort", "night", "away", "holiday")
PUMP_KEYS = ("power", "heat", "flow", "ret", "outdoor", "dhw")


def _s(v, n=120):
    return str(v or "").strip()[:n]


def _f(v, lo, hi, default):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x:
        return default
    return max(lo, min(hi, x))


def clean_heat(raw):
    raw = raw if isinstance(raw, dict) else {}
    rooms, seen = [], set()
    for r in raw.get("rooms") or []:
        if not isinstance(r, dict):
            continue
        climate, name = _s(r.get("climate")), _s(r.get("name"), 40)
        if not climate.startswith("climate.") or not name:
            continue
        rid = "".join(c for c in str(r.get("id") or name).lower() if c.isalnum() or c in "_-")[:30] or "raum"
        base, n = rid, 2
        while rid in seen:
            rid = f"{base}{n}"
            n += 1
        seen.add(rid)
        rooms.append({"id": rid, "name": name, "climate": climate,
                      "temp": _s(r.get("temp")), "target": _s(r.get("target")), "valve": _s(r.get("valve")), "window": _s(r.get("window")),
                      "floor": _s(r.get("floor"), 20),
                      "comfort": _f(r.get("comfort"), 5, 30, 21.0), "eco": _f(r.get("eco"), 5, 30, 17.0)})
        if len(rooms) >= MAX_ROOMS:
            break
    pump = raw.get("pump") if isinstance(raw.get("pump"), dict) else {}
    return {"rooms": rooms,
            "boost_temp": _f(raw.get("boost_temp"), 15, 30, 24.0),
            "boost_min": int(_f(raw.get("boost_min"), 5, 240, 30)),
            "holiday_temp": _f(raw.get("holiday_temp"), 5, 25, 15.0),
            "night_drop": _f(raw.get("night_drop"), 0, 8, 2.0),
            "outdoor": _s(raw.get("outdoor")),
            "sources": fuel_mod.clean_sources(raw.get("sources")),
            "prices": fuel_mod.clean_prices(raw.get("prices")),
            "price_src": fuel_mod.clean_price_src(raw.get("price_src")),
            "pump": {"name": _s(pump.get("name"), 40) or "Wärmepumpe", **{k: _s(pump.get(k)) for k in PUMP_KEYS}}}


def _num(ha, eid):
    """Zahl aus einer Entität (None, wenn fehlt/unavailable)."""
    if not eid:
        return None
    try:
        v = float(ha.state(eid))
    except (TypeError, ValueError):
        return None
    return v if v == v else None


def _watts(ha, eid):
    v = _num(ha, eid)
    if v is None:
        return None
    return v * 1000.0 if str(ha.attr(eid, "unit_of_measurement") or "").lower() == "kw" else v


def _is_on(ha, eid):
    return bool(eid) and str(ha.state(eid) or "").lower() in ("on", "open", "true")


def _words(ha, eid):
    return (eid.split(".", 1)[1] + " " + str((ha.states.get(eid, {}).get("attributes") or {}).get("friendly_name", ""))).lower()


def siblings(ha, climate):
    """Findet die eigenen Sensoren des Thermostats (z. B. tado CE: Temperatur, Ziel, Heizung %, Fenster).

    Die climate-Entität liefert im Automatikbetrieb teils falsche Werte; die Geräte-Sensoren stimmen.
    Zugeordnet wird über den gemeinsamen Anfang der Entitäts-ID bzw. des Anzeigenamens."""
    obj = climate.split(".", 1)[1]
    fn = str((ha.states.get(climate, {}).get("attributes") or {}).get("friendly_name", "")).lower().strip()
    out = {}
    for eid, st in ha.states.items():
        dom = eid.split(".", 1)[0]
        if dom not in ("sensor", "binary_sensor") or eid == climate:
            continue
        o = eid.split(".", 1)[1]
        name = str((st.get("attributes") or {}).get("friendly_name", "")).lower()
        if not (o.startswith(obj + "_") or (fn and name.startswith(fn + " "))):
            continue
        a = st.get("attributes") or {}
        dc, unit, w = a.get("device_class"), a.get("unit_of_measurement"), o + " " + name
        tgt = any(k in w for k in ("target", "ziel", "soll", "setpoint"))
        if dom == "binary_sensor":
            if dc == "window" or any(k in w for k in ("window", "fenster")):
                out.setdefault("window", eid)
            elif dc == "connectivity" or any(k in w for k in ("connection", "verbindung")):
                out.setdefault("conn", eid)
        elif tgt and unit in ("°C", "°F", None, "") and any(k in w for k in ("temp", "ziel", "soll")):
            out.setdefault("target", eid)
        elif dc == "temperature" or (unit == "°C" and any(k in w for k in ("temperature", "temperatur"))):
            out.setdefault("temp", eid)
        elif dc == "humidity":
            out.setdefault("hum", eid)
        elif unit == "%" and any(k in w for k in ("heating", "heizung", "valve", "ventil")):
            out.setdefault("valve", eid)
    return out


def _pct(v):
    return None if v is None else max(0, min(100, int(round(v))))


class Heat:
    def __init__(self, ha, get_cfg, path, save=None, load=None, clock=time.time):
        self.ha, self.get_cfg, self.path, self.clock = ha, get_cfg, path, clock
        self._save, self._load = save, load
        self.boost = {}                                       # Raum-ID → Ende (Unix-Zeit)
        self.house = {"mode": "auto", "until": None, "offset": 0.0}
        if load:
            raw = load(path, {})
            b = raw.get("boost") if isinstance(raw, dict) else None
            if isinstance(b, dict):
                self.boost = {str(k): float(v) for k, v in b.items() if isinstance(v, (int, float))}
            h = raw.get("house") if isinstance(raw, dict) else None
            if isinstance(h, dict):
                self.house = {"mode": h.get("mode") if h.get("mode") in SCENES else "auto",
                              "until": float(h["until"]) if isinstance(h.get("until"), (int, float)) else None,
                              "offset": _f(h.get("offset"), -5, 5, 0.0)}
        self.fuel = fuel_mod.Fuel(ha, self.cfg, os.path.join(os.path.dirname(path) or ".", "fuel.json"), save=save, load=load, clock=clock)

    # ---------- Ansicht ----------
    def cfg(self):
        return self.get_cfg() or {}

    def room_view(self, r):
        ha = self.ha
        st = ha.state(r["climate"])
        online = st is not None and st not in ("unavailable", "unknown")
        sib = siblings(ha, r["climate"]) if online else {}
        if online and sib.get("conn") and str(ha.state(sib["conn"])).lower() in ("off", "disconnected", "false"):
            online = False
        cur = ha.attr(r["climate"], "current_temperature")
        cur = float(cur) if isinstance(cur, (int, float)) else None
        for eid in (r.get("temp"), sib.get("temp")):
            if eid and _num(ha, eid) is not None:
                cur = _num(ha, eid)
                break
        tgt = ha.attr(r["climate"], "temperature")
        tgt = float(tgt) if isinstance(tgt, (int, float)) else None
        for eid in (r.get("target"), sib.get("target")):
            if eid and _num(ha, eid) is not None:
                tgt = _num(ha, eid)
                break
        action = str(ha.attr(r["climate"], "hvac_action") or "")
        valve = _pct(_num(ha, r["valve"] or sib.get("valve")))
        if valve is not None:
            action = "heating" if valve > 0 else "idle"
        win = _is_on(ha, r["window"] or sib.get("window")) or bool(ha.attr(r["climate"], "open_window"))
        left = self.boost.get(r["id"], 0) - self.clock()
        if not online:
            mode = "offline"
        elif st == "off":
            mode = "off"
        elif left > 0:
            mode = "boost"
        else:
            mode = "auto"
        heating = online and mode != "off" and (action == "heating" or (action == "" and cur is not None and tgt is not None and cur < tgt - 0.2))
        return {"id": r["id"], "name": r["name"], "climate": r["climate"], "online": online,
                "cur": cur, "target": tgt, "mode": mode, "heating": bool(heating), "valve": valve, "window": bool(win),
                "boost_left": int(math.ceil(left / 60)) if left > 0 else 0, "comfort": r["comfort"], "eco": r["eco"],
                "preset": str(ha.attr(r["climate"], "preset_mode") or ""), "floor": r.get("floor", ""),
                "warm_min": self.fuel.warm(r["id"])}

    def pump_view(self):
        p = (self.cfg().get("pump")) or {}
        if not any(p.get(k) for k in PUMP_KEYS):
            return None
        ha = self.ha
        power, heat = _watts(ha, p.get("power", "")), _watts(ha, p.get("heat", ""))
        cop = round(heat / power, 1) if power and power > 50 and heat is not None and heat >= 0 else None
        return {"name": p.get("name") or "Wärmepumpe", "power": power, "heat": heat, "cop": cop,
                "flow": _num(ha, p.get("flow", "")), "ret": _num(ha, p.get("ret", "")),
                "outdoor": _num(ha, p.get("outdoor", "")), "dhw": _num(ha, p.get("dhw", ""))}

    def view(self):
        c = self.cfg()
        rooms = [self.room_view(r) for r in c.get("rooms") or []]
        return {"rooms": rooms, "heating": sum(1 for r in rooms if r["heating"]),
                "boost_temp": c.get("boost_temp", 24.0), "boost_min": c.get("boost_min", 30),
                "holiday_temp": c.get("holiday_temp", 15.0), "night_drop": c.get("night_drop", 2.0),
                "house": dict(self.house), "outdoor": self.fuel.outdoor_temp(), "pump": self.pump_view(),
                "has_sources": bool(c.get("sources"))}

    # ---------- Befehle ----------
    def _room(self, rid):
        for r in self.cfg().get("rooms") or []:
            if r["id"] == rid:
                return r
        return None

    def _persist(self):
        if self._save:
            self._save(self.path, {"boost": self.boost, "house": self.house})

    async def _target(self, r, temp):
        await self.ha.call_service("climate", "set_temperature", {"entity_id": r["climate"], "temperature": round(float(temp) * 2) / 2})

    async def _mode(self, r, mode):
        await self.ha.call_service("climate", "set_hvac_mode", {"entity_id": r["climate"], "hvac_mode": mode})

    async def set_target(self, rid, temp):
        """Solltemperatur von Hand setzen (beendet einen Boost)."""
        r = self._room(rid)
        if not r:
            return False
        temp = _f(temp, 5, 30, None)
        if temp is None:
            return False
        if self.boost.pop(rid, None) is not None:
            self._persist()
        if self.ha.state(r["climate"]) == "off":
            await self._mode(r, "heat")
        await self._target(r, temp)
        return True

    async def set_mode(self, rid, mode):
        r = self._room(rid)
        if not r or mode not in MODES:
            return False
        c = self.cfg()
        if mode == "boost":
            if self.ha.state(r["climate"]) == "off":
                await self._mode(r, "heat")
            await self._target(r, c.get("boost_temp", 24.0))
            self.boost[rid] = self.clock() + 60 * int(c.get("boost_min", 30))
            self._persist()
            return True
        if self.boost.pop(rid, None) is not None:
            self._persist()
        await self._mode(r, "off" if mode == "off" else "auto")
        return True

    async def scene(self, name, until=None):
        """Haus-Modus: setzt alle Räume. `until` (Unix-Zeit): danach zurück auf Automatik."""
        if name not in SCENES:
            return 0
        c = self.cfg()
        n = 0
        for r in c.get("rooms") or []:
            self.boost.pop(r["id"], None)
            if name == "auto":
                await self._mode(r, "auto")
            else:
                if self.ha.state(r["climate"]) == "off":
                    await self._mode(r, "heat")
                temp = {"comfort": r["comfort"], "night": max(5.0, r["comfort"] - c.get("night_drop", 2.0)), "away": r["eco"],
                        "holiday": c.get("holiday_temp", 15.0)}[name]
                await self._target(r, temp)
            n += 1
        until = float(until) if isinstance(until, (int, float)) and until > self.clock() and name != "auto" else None
        self.house = {"mode": name, "until": until, "offset": 0.0}
        self._persist()
        return n

    async def set_offset(self, offset):
        """Alle Räume um einen Betrag wärmer oder kälter stellen (Boost- und Aus-Räume bleiben)."""
        x = _f(offset, -5, 5, None)
        if x is None:
            return False
        x = round(x * 2) / 2
        delta = x - self.house.get("offset", 0.0)
        if delta:
            for r in self.cfg().get("rooms") or []:
                v = self.room_view(r)
                if v["online"] and v["mode"] not in ("off", "boost") and v["target"] is not None:
                    await self._target(r, max(5.0, min(30.0, v["target"] + delta)))
        self.house["offset"] = x
        self._persist()
        return True

    async def tick(self):
        """Abgelaufene Boosts beenden, Haus-Modus zurücknehmen, Verläufe und Brennstoff aufzeichnen."""
        now = self.clock()
        u = self.house.get("until")
        if u and u <= now:
            await self.scene("auto")
        try:
            self.fuel.tick([self.room_view(r) for r in self.cfg().get("rooms") or []])
        except Exception:  # noqa: BLE001
            import logging
            logging.getLogger("solasi").exception("Wärme-Aufzeichnung")
        done = [k for k, v in self.boost.items() if v <= now]
        for k in done:
            r = self._room(k)
            self.boost.pop(k, None)
            if r and self.ha.state(r["climate"]) not in (None, "off", "unavailable"):
                await self._mode(r, "auto")
        if done:
            self._persist()
        return done
