"""Startet das echte SOLASI gegen einen simulierten Home Assistant (erfundenes Haus) und zeichnet die API-Antworten auf."""
import asyncio, json, math, os, random, sys, tempfile, time
from datetime import datetime, timedelta
REPO, OUT = sys.argv[1], sys.argv[2]
DATA = tempfile.mkdtemp()
os.environ.update(SOLASI_DATA=DATA, SOLASI_ALLOW_ALL="1", SOLASI_VERSION="2.12.2")
sys.path[:0] = [os.path.join(REPO, "solasi/app"), os.path.join(REPO, "solasi/tests")]
import util
from util import set_timezone, now_local, save_json
set_timezone("Europe/Berlin")
from mock_ha import MockHA
from ha import HA
from controller import Controller, ConfigStore
from dayline import DayLine
import hogs as H, heat as heat_mod, main as appmain
from aiohttp.test_utils import TestClient, TestServer
random.seed(7)

def glocke(h, m, b): return math.exp(-(((h - m) / b) ** 2))
def solar(h): return max(0.0, 1550 * math.sin(math.pi * (h - 7.6) / 9.2)) if 7.6 < h < 16.8 else 0.0
def last(h): return 260 + 40 * math.sin(h * 2.3) + 900 * glocke(h, 7, .5) + 1500 * glocke(h, 12.3, .45) + 1100 * glocke(h, 18.8, 1.1) + 250 * glocke(h, 21.5, 1.3)

def tag(faktor):
    soc, out = 38.0, []
    for i in range(288):
        h = i / 12
        s, v = solar(h) * faktor, last(h) + random.uniform(-25, 25)
        rest = s - v
        akku = min(rest, 1600) if rest > 0 and soc < 99 else (-min(-rest, 800) if rest < 0 and soc > 15 else 0)
        soc = max(15, min(99, soc + akku / 12 / 10000 * 100))
        out.append(dict(pv=s, house=v, bat=max(-akku, 0), chg=max(akku, 0), imp=max(v - s + akku, 0), exp=max(s - v - akku, 0), soc=soc))
    return out

DEVS = [("kuehl", "Kühlschrank", "🧊", lambda h: 85 if int(h * 3) % 2 else 3), ("wasch", "Waschmaschine", "🧺", lambda h: 1900 * glocke(h, 10.2, .25) + 180 * glocke(h, 11, .5) + 1),
        ("trock", "Trockner", "👕", lambda h: 1400 * glocke(h, 11.9, .45)), ("pc", "Büro-PC", "🖥️", lambda h: 165 if 8.5 < h < 17 else 6),
        ("tv", "Fernseher", "📺", lambda h: 110 if 19 < h < 23 else 2), ("spuel", "Spülmaschine", "🍽️", lambda h: 1700 * glocke(h, 12.8, .2) + 1)]
ROOMS = [("wz", "Wohnzimmer", 21.3, 21, 34, "EG"), ("kue", "Küche", 20.2, 20, 0, "EG"), ("buero", "Büro", 20.6, 21, 46, "OG"),
         ("schlaf", "Schlafzimmer", 17.8, 18, 0, "OG"), ("kind", "Kinderzimmer", 20.8, 21, 12, "OG"), ("bad", "Bad", 22.4, 23, 58, "OG")]

async def main():
    now = now_local(); today = now.strftime("%Y-%m-%d"); ts = time.time()
    nslot = (now.hour * 60 + now.minute) // 5
    dl = DayLine(os.path.join(DATA, "dayline"))
    stats = {}; heute = None
    for d in range(120, -1, -1):
        day = now - timedelta(days=d); date = day.strftime("%Y-%m-%d")
        t = tag(1.0 if d == 0 else random.uniform(.35, 1.15))
        n = nslot if d == 0 else 288
        if d == 0: heute = t
        mid = day.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        if d < 14:
            dl.fill([(mid + i * 300 + 150, t[i]) for i in range(n)])
        keys = dict(pv="pv", house="house", imp="imp", exp="exp", bat_dis="bat", bat_chg="chg")
        stats[date] = {**{k: sum(x[v] for x in t[:n]) / 12 for k, v in keys.items()}, "secs": n * 300}
    save_json(os.path.join(DATA, "stats.json"), {"days": stats})
    trend = []
    for i in range(288, 0, -1):
        z = now - timedelta(minutes=5 * i)
        x = heute[(z.hour * 60 + z.minute) // 5]
        trend.append([int(z.timestamp()), round(x["pv"]), round(x["house"]), round(x["bat"])])
    save_json(os.path.join(DATA, "trend.json"), {"p": trend})
    hg = H.Hogs(os.path.join(DATA, "hogs.db"))
    mid = now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    for d in range(14, -1, -1):
        base = mid - d * 86400
        for m in range(0, 1440 if d else nslot * 5):
            h = m / 60
            vals = {i: max(0, f(h) * random.uniform(.93, 1.07)) for i, _, _, f in DEVS}
            vals[H.HOUSE] = last(h)
            hg.sample(vals, ts=base + m * 60)
    hg.flush()

    # Brennstoff: Ölheizung mit drei Monaten Laufzeit
    fdays, temps, trace = {}, {}, {}
    for d in range(100, -1, -1):
        date = (now - timedelta(days=d)).strftime("%Y-%m-%d")
        aussen = 3 + 9 * (d / 100) + random.uniform(-3, 3)
        lauf = max(1500, (15 - aussen) * 720 + 3500) * (nslot / 288 if d == 0 else 1)
        hr = [round(lauf / 24 * (2.6 if 5 <= h < 9 else 1.5 if 17 <= h < 22 else .5)) for h in range(24)]
        if d == 0: hr = [v if h <= now.hour else 0 for h, v in enumerate(hr)]
        fdays[date] = {"run": lauf, "starts": 5 + int(lauf / 2400), "hr": hr}
        temps[date] = [aussen * 24, 24]
    for i in range(200):
        t = ts - (199 - i) * 900; h = datetime.fromtimestamp(t, now.tzinfo).hour
        trace[str(int(t // 900))] = {"o": round(3.5 + 2.5 * math.sin((h - 9) / 24 * 6.28), 1), "bn": 1 if (i % 7 < 3 or 5 <= h < 8) else 0,
            "r": {r[0]: [round(r[2] + .6 * math.sin(i / 9 + k), 1), r[3] if 6 <= h < 22 else r[3] - 2, 1 if i % 9 < 4 and r[4] else 0] for k, r in enumerate(ROOMS)}}
    deld = (now - timedelta(days=75))
    save_json(os.path.join(DATA, "fuel.json"), {"temps": temps, "trace": trace, "warm": {r[0]: [38, 42, 45, 40] for r in ROOMS},
        "rooms": {(now - timedelta(days=d)).strftime("%Y-%m-%d"): {r[0]: [100, 100 * (r[2] + random.uniform(-.5, .5)), 100 * r[3], r[4] * 200, 100] for r in ROOMS} for d in range(30)},
        "src": {"oel": {"days": fdays, "dels": [{"id": "d1", "date": deld.strftime("%Y-%m-%d"), "ts": deld.timestamp(), "amount": 2200, "price": 1.04, "full": True}], "reads": [], "calib": None, "last": {"on": True}}}})

    m = MockHA(); url = await m.start()
    def st(e, v, unit="", dc="", name="", **a):
        attrs = dict(a)
        if unit: attrs["unit_of_measurement"] = unit
        if dc: attrs["device_class"] = dc
        attrs["friendly_name"] = name or e.split(".")[1].replace("_", " ").title()
        m.set_state(e, v, attrs, broadcast=m.subs != [])
    x = heute[max(nslot - 1, 0)]
    UNITS = [("dach", "Dach", 74, .62, 5.0), ("garage", "Garage", 58, .38, 5.0)]
    st("sensor.netz", 6, "W", "power", "Netzleistung")
    for k, name, soc, anteil, cap in UNITS:
        pv = round(x["pv"] * anteil)
        st(f"sensor.soc_{k}", soc, "%", "battery", f"{name} Ladestand")
        st(f"number.leistung_{k}", 0, "W", "", f"{name} Leistung", min=0, max=800, step=1)
        st(f"select.richtung_{k}", "discharge", name=f"{name} Richtung", options=["charge", "discharge"])
        st(f"select.modus_{k}", "third_party_control", name=f"{name} Modus", options=["self_consumption", "third_party_control"])
        st(f"sensor.ab_{k}", round(x["house"] * anteil), "W", "power", f"{name} Abgabe")
        st(f"sensor.lad_{k}", max(0, round((x["pv"] - x["house"]) * anteil)), "W", "power", f"{name} Laden")
        st(f"sensor.pv_{k}", pv, "W", "power", f"{name} Solar")
    st("switch.heizstab", "off", name="Heizstab"); st("switch.wallbox", "on", name="Wallbox"); st("number.wallbox_a", 8, "A", name="Wallbox Strom", min=6, max=16, step=1)
    for p, w in (("l1", .46), ("l2", .31), ("l3", .23)):
        st(f"sensor.phase_{p}", round(x["house"] * w), "W", "power", f"Phase {p.upper()}")
    for i, name, icon, f in DEVS:
        st(f"sensor.steckdose_{i}", round(f(now.hour + now.minute / 60)), "W", "power", name)
    st("sensor.wasser", 552.618, "m³", "water", "Wasserzähler"); st("sensor.strom", 13141.74, "kWh", "energy", "Stromzähler")
    st("sensor.aussen", 4.5, "°C", "temperature", "Außentemperatur")
    for rid, name, cur, tgt, valve, floor in ROOMS:
        st(f"climate.{rid}", "auto", name=name, current_temperature=cur, temperature=tgt, hvac_action="heating" if valve else "idle", hvac_modes=["off", "auto", "heat"], min_temp=5, max_temp=30)
        st(f"sensor.{rid}_heizung", valve, "%", "", f"{name} Heizung")
    st("sensor.brenner", 220, "W", "power", "Heizkessel")

    store = ConfigStore(os.path.join(DATA, "s.json")); c = store.cfg
    c["enabled"], c["dry_run"] = True, False
    c["grid"]["entity"] = "sensor.netz"
    for i, (k, name, soc, anteil, cap) in enumerate(UNITS):
        c["units"][i].update(name=name, num=f"number.leistung_{k}", dir=f"select.richtung_{k}", soc=f"sensor.soc_{k}", mode=f"select.modus_{k}",
                             real_dis=f"sensor.ab_{k}", real_chg=f"sensor.lad_{k}", pv=f"sensor.pv_{k}", capacity_kwh=cap)
    c["control"].update(min_gap=1, heartbeat=2, total_max_dis=1600)
    s = c["surplus"]; s["enabled"], s["dry_run"] = True, False
    s["slots"][0].update(name="Wallbox", ent="switch.wallbox", num="number.wallbox_a", unit_w=230, pmin=6, pmax=16)
    s["slots"][1].update(name="Heizstab", ent="switch.heizstab")
    c["hogs"] = {"devices": [{"id": i, "name": n, "icon": ic, "power": f"sensor.steckdose_{i}"} for i, n, ic, _ in DEVS]}
    c["meters"]["items"] = [{"entity": "sensor.wasser", "name": "Wasser", "icon": "wasser", "color": "water", "daily": True, "leak": True},
                            {"entity": "sensor.strom", "name": "Stromzähler", "icon": "zaehler", "color": "zaehl", "daily": True}]
    c["modules"]["heat"] = True
    c["phases"].update(enabled=True, fuse_a=35, sensors={p: {"power": f"sensor.phase_{p.lower()}", "voltage": "", "current": ""} for p in ("L1", "L2", "L3")})
    c["heat"] = heat_mod.clean_heat({"outdoor": "sensor.aussen",
        "rooms": [{"id": r[0], "name": r[1], "climate": f"climate.{r[0]}", "floor": r[5], "comfort": r[3], "eco": r[3] - 3} for r in ROOMS],
        "sources": [{"id": "oel", "name": "Heizöl", "type": "oil", "run": {"kind": "power", "entity": "sensor.brenner", "threshold": 80}, "rate": 2.1,
                     "tanks": [{"name": "Tank 1", "capacity": 1500}, {"name": "Tank 2", "capacity": 1500}]}],
        "prices": [{"fuel": "oil", "price": 1.04, "from": ""}]})
    store.save(c)

    ctrl = Controller(None, store)
    ha = HA(url, "TOKEN", on_entity_event=ctrl.on_entity_event, api_url=m.api_url, on_connected=ctrl.post_connect); ctrl.ha = ha
    ctrl.card.update(installed=True, target="/homeassistant/www/solasi/solasi-card.js", url="/local/solasi/solasi-card.js")
    ctrl.card_version = "2.12.2"
    tasks = [asyncio.create_task(ha.run()), asyncio.create_task(ctrl.run())]
    async with TestClient(TestServer(appmain.build_app(ctrl, store, ha))) as cl:
        for i in range(30):
            await asyncio.sleep(1)
            st("sensor.netz", random.randint(-12, 18), "W", "power", "Netzleistung")
        await cl.post("/api/goals/mode", json={"id": "balanced"})
        for i in range(8):
            await asyncio.sleep(1)
            st("sensor.netz", random.randint(-12, 18), "W", "power", "Netzleistung")
        paths = ["config", "status", "entities", "me", "goals", "learn", "mqtt", "card", "selfcheck", "defaults", "locks", "watchdog", "notify/services", "report",
                 "accounts", "discover", "stats?days=1", "stats?days=7", "stats?days=30", "stats?days=90", "stats?days=365", "dayline", "hogs", "hogs/day",
                 "hogs/discover", "heat", "heat/discover", "heat/fuel", "heat/trace?hours=24", "heat/stats?days=30", "heat/power?source=oel&hours=6", "phases/discover"]
        for r in ROOMS: paths.append(f"heat/trace?hours=24&room={r[0]}")
        for d in DEVS: paths.append(f"hogs/curve?dev={d[0]}")
        out = {}
        for p in paths:
            res = await cl.get("/api/" + p)
            if res.status == 200 and "json" in res.content_type:
                out[p] = await res.json()
            else:
                print("fehlt:", p, res.status)
        out["_jetzt"] = time.time()
        out["_tag"] = [[round(q["pv"]), round(q["house"]), round(q["soc"], 1)] for q in heute]
    for t in tasks: t.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    await ha.close(); await m.stop()
    blob = json.dumps(out, ensure_ascii=False, separators=(",", ":")).replace(DATA, "/data")
    open(OUT, "w").write("window.DEMO_DATEN=" + blob + ";\n")
    s = out["status"]
    print({k: s.get(k) for k in ("grid_w", "pv_w", "house_w", "bat_w", "avg_soc", "want")}, len(blob))
    print([(e["level"], e["msg"]) for e in s["events"]][:12])

asyncio.run(main())
