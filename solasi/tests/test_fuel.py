import os, sys, tempfile
os.environ.setdefault("SOLASI_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
sys.path.insert(0, os.path.dirname(__file__))
from datetime import datetime, timezone
import pytest
from aiohttp.test_utils import TestClient, TestServer
import fuel
import heat
import main as appmain
from controller import Controller, ConfigStore
from ha import HA
from test_heat import FakeHA, mk

BASE = datetime(2026, 1, 12, 12, 0, tzinfo=timezone.utc).timestamp()
OIL = {"name": "Öl", "type": "oil", "run": {"kind": "power", "entity": "sensor.brenner", "threshold": 80},
       "tanks": [{"name": "A", "capacity": 1500}, {"name": "B", "capacity": 1500}], "price": 1.1}


def mkfuel(srcs, rooms=None, outdoor=""):
    ha = FakeHA()
    cfg = heat.clean_heat({"rooms": rooms or [], "sources": srcs, "outdoor": outdoor})
    t = {"now": BASE}
    f = fuel.Fuel(ha, lambda: cfg, "x/fuel.json", clock=lambda: t["now"])
    return ha, cfg, f, t


def test_clean_sources():
    c = heat.clean_heat({"sources": [
        {"type": "oil", "name": " Kessel ", "run": {"kind": "power", "entity": "sensor.b", "threshold": 99999}, "rate": -3,
         "tanks": [{"capacity": 1500}, {"name": "B", "capacity": "x"}, "x"], "kwh": 0},
        {"type": "ufo"}, "x", {"type": "oil", "name": "Kessel", "run": {"kind": "quatsch", "entity": "sensor.q"}},
        {"type": "gas", "meter": {"entity": "sensor.gas", "factor": 0}, "tanks": [{"capacity": 100}]}]})["sources"]
    assert [s["id"] for s in c] == ["kessel", "kessel2", "gas"]
    o = c[0]
    assert o["run"]["threshold"] == 5000 and o["rate"] == 0 and o["kwh"] == 0.01 and [t["name"] for t in o["tanks"]] == ["Tank 1", "B"]
    assert o["tanks"][1]["capacity"] == 1000.0 and c[1]["run"]["kind"] == ""
    assert c[2]["tanks"] == [] and c[2]["meter"]["factor"] == 0.0001 and c[2]["unit"] if "unit" in c[2] else True
    assert len(heat.clean_heat({"sources": [{"type": "oil"}] * 9})["sources"]) == fuel.MAX_SOURCES
    assert heat.clean_heat({})["sources"] == [] and heat.clean_heat({})["night_drop"] == 2.0


def run_hours(ha, f, t, watts, hours):
    ha.states["sensor.brenner"] = {"state": str(watts), "attributes": {"unit_of_measurement": "W"}}
    for _ in range(int(hours * 120) + 1):
        f.tick()
        t["now"] += 30


def test_runtime_and_starts():
    ha, cfg, f, t = mkfuel([OIL])
    src = f.sources()[0]
    assert f.method(src) == "runtime"
    ha.states["sensor.brenner"] = {"state": "40", "attributes": {}}
    f.tick(); t["now"] += 30
    run_hours(ha, f, t, 180, 2)                       # 2 h Brenner an
    ha.states["sensor.brenner"]["state"] = "30"
    f.tick(); t["now"] += 30
    run_hours(ha, f, t, 180, 1)                       # zweiter Lauf
    v = f.source_view(src)
    assert v["starts_today"] == 2 and v["running"] is True
    day = f._day(BASE)
    assert abs(f.data["src"]["öl"]["days"][day]["run"] - 3 * 3600) < 130
    assert 7.3 < f.use_map(src)[day] < 7.7             # 3 h × 2,5 l/h
    assert f.view()["sources"][0]["unit"] == "l"


def test_power_in_kw_and_unavailable():
    ha, cfg, f, t = mkfuel([OIL])
    ha.states["sensor.brenner"] = {"state": "0.2", "attributes": {"unit_of_measurement": "kW"}}
    f.tick(); t["now"] += 30; f.tick()
    assert f.sources() and f._sd("öl")["last"]["on"] is True
    ha.states["sensor.brenner"] = {"state": "unavailable", "attributes": {}}
    t["now"] += 30; f.tick()
    assert f._sd("öl")["last"]["on"] is True            # unbekannt ändert nichts


def test_calibration_level_and_range():
    ha, cfg, f, t = mkfuel([OIL])
    src = f.sources()[0]
    sd = f._sd("öl")
    assert f.add_delivery("öl", "2026-01-01", 1200, 1.0, True)
    for d in f._range("2026-01-01", "2026-01-12", after=True):
        sd["days"][d] = {"run": 4 * 3600.0, "starts": 5}          # 4 h pro Tag, 11 Tage
    assert f.add_delivery("öl", "2026-01-12", 110, 1.2, True)
    # 110 l auf 44 h -> 2,5 l/h
    assert sd["calib"]["rate"] == 2.5 and sd["calib"]["hours"] == 44.0
    v = f.source_view(src)
    assert v["rate_used"] == 2.5 and v["price"] == 1.2
    assert v["level"]["amount"] == 2850 and v["level"]["kind"] == "delivery" and v["level"]["pct"] == 95
    assert v["avg_daily"] == 10.0 and v["range_days"] == 285
    sd["days"]["2026-01-13"] = {"run": 4 * 3600.0}
    t["now"] = BASE + 86400
    v = f.source_view(src)
    assert v["level"]["amount"] == 2840 and v["use_today"] == 10.0
    # Ablesung übernimmt: 2 Tanks addiert
    t["now"] = BASE + 86400 + 3600
    assert f.add_reading("öl", None, tanks=[600, 700])
    v = f.source_view(src)
    assert v["level"]["amount"] == 1300 and v["level"]["kind"] == "reading" and v["readings"][0]["tanks"] == [600, 700]
    assert not f.add_reading("öl", "x") and not f.add_reading("nix", 5)
    assert f.del_reading("öl", v["readings"][0]["id"]) and f.source_view(src)["level"]["kind"] == "delivery"


def test_calibration_needs_coverage():
    ha, cfg, f, t = mkfuel([OIL])
    sd = f._sd("öl")
    f.add_delivery("öl", "2026-01-01", 1200, 1.0, True)
    sd["days"]["2026-01-05"] = {"run": 20 * 3600.0}                  # nur ein Tag mit Daten: zu lückenhaft
    f.add_delivery("öl", "2026-01-12", 110, 1.2, True)
    assert sd["calib"] is None
    assert f.source_view(f.sources()[0])["rate_used"] == 2.5


def test_delivery_validation_and_delete():
    ha, cfg, f, t = mkfuel([OIL, {"type": "gas", "name": "Gas"}])
    assert not f.add_delivery("öl", "kaputt", 100) and not f.add_delivery("öl", "2026-01-01", 0)
    assert not f.add_delivery("gas", "2026-01-01", 100)             # Gas hat keinen Tank
    assert not f.add_delivery("nix", "2026-01-01", 100)
    assert f.add_delivery("öl", "2026-01-01", 500, None, False, 800)
    d = f.source_view(f.sources()[0])["deliveries"]
    assert len(d) == 1 and d[0]["level"] == 800 and d[0]["price"] is None
    assert f.source_view(f.sources()[0])["price"] == 1.1             # Preis aus der Einrichtung
    assert f.del_delivery("öl", d[0]["id"]) and not f.del_delivery("öl", "x")


def test_gradtage():
    ha, cfg, f, t = mkfuel([{"name": "Öl", "type": "oil", "tanks": [{"capacity": 3000}], "price": 1.0}])
    src = f.sources()[0]
    assert f.method(src) == "gradtage"
    f.add_delivery("öl", "2026-01-01", 1000, 1.0, True)
    f.add_delivery("öl", "2026-01-11", 300, 1.0, True)
    for i, d in enumerate(f._range("2026-01-01", "2026-01-12", after=True)):
        f.data["temps"][d] = [0.0, 4] if i < 5 else [60.0, 4]      # erste 5 Tage 0 °C, danach 15 °C
    f.data["temps"]["2026-01-12"] = [40.0, 4]                       # 10 °C
    use = f.use_map(src)
    assert round(use["2026-01-02"], 1) == 60.0 and use["2026-01-09"] == 0
    assert round(use["2026-01-12"], 1) == 30.0                        # 3 l je Gradtag
    v = f.source_view(src)
    assert v["level"]["amount"] == 2820 and v["range_days"] == 94 and v["method"] == "gradtage"
    s = f.stats(14)
    assert s["sources"][0]["use"][-1] == 30.0 and s["gt"][-1] == 10.0 and s["outdoor"][-1] == 10.0 and s["outdoor"][0] is None


def test_meter_and_integral():
    ha, cfg, f, t = mkfuel([{"type": "gas", "name": "Gas", "meter": {"entity": "sensor.gas"}, "price": 0.1, "kwh": 10},
                            {"type": "pump", "name": "WP", "run": {"kind": "power", "entity": "sensor.wp", "threshold": 50}, "price": 0.3}])
    gas, wp = f.sources()
    assert f.method(gas) == "meter" and f.method(wp) == "integral"
    ha.states["sensor.wp"] = {"state": "2000", "attributes": {"unit_of_measurement": "W"}}
    for v in ("100", "100.5", "101.2", "5", "5.4"):
        ha.states["sensor.gas"] = {"state": v, "attributes": {}}
        f.tick(); t["now"] += 30
    for _ in range(60):
        f.tick(); t["now"] += 30
    day = f._day(BASE)
    assert round(f.use_map(gas)[day], 2) == 1.6                    # Rücksetzer zählt nicht negativ
    assert 1.0 < f.use_map(wp)[day] < 1.1                           # 2 kW über ~30 min
    sv = f.source_view(gas)
    assert sv["totals"]["month"]["kwh"] == 16 and sv["totals"]["month"]["cost"] == 0.16 and sv["level"] is None


def test_hours_counter():
    ha, cfg, f, t = mkfuel([{"type": "oil", "name": "Öl", "run": {"kind": "hours", "entity": "sensor.h"}}])
    for h in (100.0, 100.5, 101.0, 101.0):
        ha.states["sensor.h"] = {"state": str(h), "attributes": {}}
        f.tick(); t["now"] += 30
    assert abs(f._sd("öl")["days"][f._day(BASE)]["run"] - 3600) < 1
    assert f._sd("öl")["last"]["on"] is False


def test_persist_roundtrip():
    ha, cfg, f, t = mkfuel([OIL])
    saved = {}
    f2 = fuel.Fuel(ha, lambda: cfg, "p", save=lambda p, o: saved.update(o), load=lambda p, d: {}, clock=lambda: BASE)
    f2.add_delivery("öl", "2026-01-01", 100, 1.0, True)
    assert saved["src"]["öl"]["dels"][0]["amount"] == 100
    f3 = fuel.Fuel(ha, lambda: cfg, "p", load=lambda p, d: saved, clock=lambda: BASE)
    assert f3.source_view(f3.sources()[0])["deliveries"][0]["amount"] == 100


@pytest.mark.asyncio
async def test_house_mode_until_and_offset():
    ha, cfg, h, t = mk(now=BASE)
    assert await h.scene("away", BASE + 3600) == 2
    assert h.view()["house"] == {"mode": "away", "until": BASE + 3600, "offset": 0.0}
    n = len(ha.calls)
    await h.tick()
    assert len(ha.calls) == n and h.house["mode"] == "away"
    t["now"] += 3601
    await h.tick()
    assert h.house == {"mode": "auto", "until": None, "offset": 0.0}
    assert ha.calls[-1][2]["hvac_mode"] == "auto"
    assert (await h.scene("night")) == 2
    assert ha.calls[-2][2]["temperature"] == 19.0                     # Komfort 21 − 2
    assert await h.scene("comfort", BASE - 5) == 2 and h.house["until"] is None   # Vergangenheit ignoriert
    ha.calls.clear()
    assert await h.set_offset(1)
    assert [c[2]["temperature"] for c in ha.calls] == [22.0, 23.0] and h.house["offset"] == 1.0
    ha.states["climate.bad"]["state"] = "off"
    ha.calls.clear()
    assert await h.set_offset(0.5)                                     # nur die Differenz (−0,5), ausgeschalteter Raum bleibt
    assert [c[2]["temperature"] for c in ha.calls] == [20.5] and h.house["offset"] == 0.5
    assert not await h.set_offset("x")
    await h.scene("away")
    assert h.house["offset"] == 0.0


@pytest.mark.asyncio
async def test_room_history_and_outdoor():
    ha, cfg, h, t = mk(now=BASE)
    cfg["outdoor"] = "weather.home"
    cfg["sources"] = []
    ha.states["weather.home"] = {"state": "cloudy", "attributes": {"temperature": 4.0}}
    for _ in range(4):
        await h.tick()
        t["now"] += 30
    assert h.view()["outdoor"] == 4.0
    s = h.fuel.stats(2)
    wz = s["rooms"][0]
    assert wz["cur"][-1] == 20.4 and wz["target"][-1] == 21.0 and wz["heat_min"][-1] == 2 and wz["cur"][0] is None
    assert s["outdoor"][-1] == 4.0 and s["gt"][-1] == 16.0


@pytest.mark.asyncio
async def test_api_fuel(tmp_path):
    store = ConfigStore(str(tmp_path / "s.json"))
    ctrl = Controller(None, store); ha = HA("ws://x", "t"); ctrl.ha = ha
    ha.states = {"climate.wz": {"entity_id": "climate.wz", "state": "heat", "attributes": {"current_temperature": 20, "temperature": 21}},
                 "sensor.brenner": {"entity_id": "sensor.brenner", "state": "0", "attributes": {}}}

    async def cs(d, s, data):
        pass
    ha.call_service = cs
    async with TestClient(TestServer(appmain.build_app(ctrl, store, ha))) as c:
        assert (await (await c.get("/api/heat/fuel")).json())["off"]
        assert (await (await c.get("/api/heat/stats")).json())["off"]
        cfg = await (await c.get("/api/config")).json()
        cfg["modules"]["heat"] = True
        cfg["heat"]["rooms"] = [{"name": "Wohnzimmer", "climate": "climate.wz"}]
        cfg["heat"]["sources"] = [{"type": "oil", "name": "Öl", "run": {"kind": "power", "entity": "sensor.brenner"}, "tanks": [{"capacity": 1500}, {"capacity": 1500}]}]
        assert (await (await c.post("/api/config", json=cfg)).json())["ok"]
        r = await (await c.get("/api/heat/fuel")).json()
        assert r["sources"][0]["id"] == "öl" and r["sources"][0]["level"] is None and r["sources"][0]["capacity"] == 3000
        assert (await c.post("/api/heat/delivery", json={"source": "öl", "date": "bla", "amount": 5})).status == 400
        r = await (await c.post("/api/heat/delivery", json={"source": "öl", "date": "2026-01-02", "amount": 1500, "price": 1.05, "full": True})).json()
        assert r["ok"] and r["sources"][0]["level"]["amount"] == 2850 and r["sources"][0]["deliveries"][0]["price"] == 1.05
        did = r["sources"][0]["deliveries"][0]["id"]
        r = await (await c.post("/api/heat/reading", json={"source": "öl", "tanks": [500, 550]})).json()
        assert r["sources"][0]["level"]["amount"] == 1050 and r["sources"][0]["level"]["kind"] == "reading"
        assert (await c.post("/api/heat/reading", json={"source": "öl"})).status == 400
        r = await (await c.post("/api/heat/delivery/delete", json={"source": "öl", "id": did})).json()
        assert r["ok"] and r["sources"][0]["deliveries"] == []
        s = await (await c.get("/api/heat/stats?days=7")).json()
        assert len(s["days"]) == 7 and s["sources"][0]["id"] == "öl" and s["rooms"][0]["id"] == "wohnzimmer"
        assert len((await (await c.get("/api/heat/stats?days=x")).json())["days"]) == 30
        r = await (await c.post("/api/heat/scene", json={"scene": "away", "until": 4102444800})).json()
        assert r["house"]["mode"] == "away" and r["house"]["until"] == 4102444800
        r = await (await c.post("/api/heat/offset", json={"offset": 1.5})).json()
        assert r["house"]["offset"] == 1.5
        assert (await c.post("/api/heat/offset", json={"offset": "x"})).status == 400
        tr = await (await c.get("/api/heat/trace?hours=2&room=wohnzimmer")).json()
        assert tr["step"] == 900 and len(tr["points"]) == 8 and set(tr["points"][0]) >= {"t", "house", "outdoor", "burner", "cur", "target", "heat"}
        assert len((await (await c.get("/api/heat/trace?hours=x")).json())["points"]) == 96
        cfg["heat"]["rooms"][0]["floor"] = "EG"
        assert (await (await c.post("/api/config", json=cfg)).json())["ok"]
        assert (await (await c.get("/api/heat")).json())["rooms"][0]["floor"] == "EG"


@pytest.mark.asyncio
async def test_api_power_curve(tmp_path):
    from datetime import datetime, timedelta, timezone
    store = ConfigStore(str(tmp_path / "s.json"))
    ctrl = Controller(None, store); ha = HA("ws://x", "t"); ctrl.ha = ha
    ha.states = {"sensor.brenner": {"entity_id": "sensor.brenner", "state": "0.2", "attributes": {"unit_of_measurement": "kW"}}}
    now = datetime.now(timezone.utc)

    async def hist(ids, a, b):
        return [[{"entity_id": "sensor.brenner", "state": "0.01", "last_changed": (now - timedelta(hours=7)).isoformat()},
                 {"entity_id": "sensor.brenner", "state": "unavailable", "last_changed": (now - timedelta(hours=4)).isoformat()},
                 {"entity_id": "sensor.brenner", "state": "0.2", "last_changed": (now - timedelta(hours=1)).isoformat()}]]
    ha.history = hist
    async with TestClient(TestServer(appmain.build_app(ctrl, store, ha))) as c:
        cfg = await (await c.get("/api/config")).json()
        cfg["modules"]["heat"] = True
        cfg["heat"]["sources"] = [{"type": "oil", "name": "Öl", "run": {"kind": "power", "entity": "sensor.brenner", "threshold": 90}},
                                  {"type": "gas", "name": "Gas"}]
        assert (await (await c.post("/api/config", json=cfg)).json())["ok"]
        r = await (await c.get("/api/heat/power?source=öl&hours=6")).json()
        assert len(r["points"]) == 72 and r["threshold"] == 90
        assert r["points"][0] == 10 and r["points"][-1] == 200               # kW → W, „unavailable“ ändert nichts
        r = await (await c.get("/api/heat/power?source=gas")).json()
        assert r["points"] == [] and r["error"]
        ha.history = None
        r = await (await c.get("/api/heat/power?source=öl")).json()
        assert r["points"] == [] and "nicht lesbar" in r["error"]


@pytest.mark.asyncio
async def test_api_modules_saved_at_once(tmp_path):
    store = ConfigStore(str(tmp_path / "s.json"))
    ctrl = Controller(None, store); ha = HA("ws://x", "t"); ctrl.ha = ha
    async with TestClient(TestServer(appmain.build_app(ctrl, store, ha))) as c:
        cfg = await (await c.get("/api/config")).json()
        cfg["goals"]["mode"] = "autarky"
        assert (await (await c.post("/api/config", json=cfg)).json())["ok"]
        r = await (await c.post("/api/modules", json={"heat": True, "hogs": False, "quatsch": True})).json()
        assert r["ok"] and r["modules"]["heat"] is True and r["modules"]["hogs"] is False and "quatsch" not in r["modules"]
        assert r["modules"]["steer"] is True
        again = ConfigStore(str(tmp_path / "s.json"))                  # steht wirklich auf der Platte
        assert again.cfg["modules"]["heat"] is True and again.cfg["modules"]["hogs"] is False
        assert again.cfg["goals"]["mode"] == "autarky"                 # andere Einstellungen bleiben
        assert (await c.post("/api/modules", data="kaputt")).status in (200, 400)


def test_hourly_run_heatmap():
    ha, cfg, f, t = mkfuel([OIL])
    ha.states["sensor.brenner"] = {"state": "0", "attributes": {}}
    f.tick(); t["now"] += 30
    run_hours(ha, f, t, 200, 2)
    h = f.stats(2)["sources"][0]["hours"]
    assert len(h["dates"]) == 14 and h["rows"][-1] is not None and h["rows"][0] is None
    assert round(sum(h["rows"][-1])) in (119, 120, 121) and sum(1 for m in h["rows"][-1] if m > 0) <= 3
    ha2, cfg2, f2, t2 = mkfuel([dict(OIL, run={"kind": "", "entity": ""})])
    f2.tick()
    assert f2.stats(2)["sources"][0]["hours"] is None


def test_trace_and_warmup_time():
    rooms = [{"name": "Wohnzimmer", "climate": "climate.wz"}]
    ha, cfg, f, t = mkfuel([OIL], rooms=rooms)
    rid = cfg["rooms"][0]["id"]

    def view(cur, heating):
        return [{"id": rid, "online": True, "cur": cur, "target": 21.0, "mode": "auto", "heating": heating}]
    assert f.warm(rid) is None
    for _ in range(3):
        for i in range(61):                                   # 30 Minuten heizen: 18 → 19 °C
            f.tick(view(18.0 + i / 60.0, True))
            t["now"] += 30
        f.tick(view(19.0, False))
        t["now"] += 30
        for _ in range(10):                                   # Pause
            f.tick(view(19.0, False))
            t["now"] += 30
    assert f.warm(rid) in (29, 30, 31)
    f.tick(view(5.0, True)); t["now"] += 30
    f.tick(view(5.1, True)); t["now"] += 30
    f.tick(view(5.1, False))                                  # zu kurz / zu wenig Anstieg: zählt nicht
    assert len(f.data["warm"][rid]) == 3
    tr = f.trace(2, rid)
    assert len(tr["points"]) == 8 and tr["points"][-1]["cur"] is not None and any(p["heat"] for p in tr["points"])
    assert tr["points"][-1]["house"] is not None and tr["points"][-1]["target"] == 21.0
    assert len(f.trace(1000)["points"]) == fuel.TRACE_KEEP * fuel.TRACE_STEP // 3600 * 4


def test_trace_is_pruned_and_persisted():
    saved = {}
    ha, cfg, f, t = mkfuel([OIL])
    f._save = lambda path, data: saved.update(data)
    for _ in range(fuel.TRACE_KEEP + 30):
        f.tick([])
        t["now"] += fuel.TRACE_STEP
    assert len(f.data["trace"]) == fuel.TRACE_KEEP
    f.flush()
    assert len(saved["trace"]) == fuel.TRACE_KEEP and "warm" in saved


def test_heating_curve():
    ha, cfg, f, t = mkfuel([OIL], outdoor="")
    src = f.sources()[0]
    sd = f._sd(src["id"])
    d0 = datetime.fromtimestamp(BASE, f._tz()).date()
    assert f.curve()["a"] is None
    from datetime import timedelta
    for i in range(1, 25):
        d = (d0 - timedelta(days=i)).strftime("%Y-%m-%d")
        temp = -2.0 + i * 0.7                                 # -1,3 … 14,8 °C
        f.data["temps"][d] = [temp * 10, 10]
        use = max(0.0, 17 - temp) * 0.8                        # Liter
        sd["days"][d] = {"run": use / 2.5 * 3600.0}
    c = f.curve()
    assert c["n"] == 24 and abs(c["b"] - (-0.8 * 9.96)) < 0.2 and abs(c["a"] - 17 * 0.8 * 9.96) < 3 and c["r2"] > 0.98
    assert len(c["points"]) == 24 and c["points"][0][2] < c["points"][-1][2]
    s = f.stats(30)
    assert s["curve"]["n"] == 24 and s["gt_prev"] == 0
    assert s["sources"][0]["total"]["prev_kwh"] is None


def test_clean_prices_levels():
    c = heat.clean_heat({"prices": [{"fuel": "oil", "price": 1.05, "from": "2026-10-01"}, {"fuel": "oil", "price": 0.9, "from": "x"},
                                    {"fuel": "ufo", "price": 1}, {"fuel": "gas", "price": 0}, "x", {"fuel": "pellet", "price": 0.33, "from": "2026-01-01"}],
                         "price_src": [{"fuel": "oil", "entity": "sensor.oel", "factor": 0.01}, {"fuel": "oil", "entity": "sensor.zwei"}, {"fuel": "gas"}, {"fuel": "x", "entity": "sensor.y"}],
                         "sources": [{"type": "pellet", "name": "Ofen", "levels": {"entity": "sensor.stufe", "min": 0.85, "max": 2.7, "steps": 99}, "power_kw": 8}]})
    assert [(p["fuel"], p["from"]) for p in c["prices"]] == [("oil", ""), ("oil", "2026-10-01"), ("pellet", "2026-01-01")]
    assert c["price_src"] == [{"fuel": "oil", "entity": "sensor.oel", "factor": 0.01}]
    lv = c["sources"][0]["levels"]
    assert lv["steps"] == 12 and lv["entity"] == "sensor.stufe" and c["sources"][0]["power_kw"] == 8
    assert heat.clean_heat({})["prices"] == [] and heat.clean_heat({})["sources"] == []


def test_price_history_and_live_source():
    ha, cfg, f, t = mkfuel([OIL])
    src = f.sources()[0]
    sd = f._sd(src["id"])
    day = f._day(BASE)
    assert f.price_on(src, sd, day) == 1.1                   # Altwert aus der Einstellung
    cfg["prices"] = [{"fuel": "oil", "price": 1.0, "from": "2026-01-01"}, {"fuel": "oil", "price": 1.2, "from": "2026-01-11"}]
    assert f.price_on(src, sd, "2026-01-05") == 1.0 and f.price_on(src, sd, "2026-01-12") == 1.2 and f.price_on(src, sd, "2025-12-31") == 1.1
    f.add_delivery(src["id"], "2026-01-08", 1000, price=1.05)
    assert f.price_on(src, sd, "2026-01-09") == 1.05 and f.price_on(src, sd, "2026-01-12") == 1.2   # jüngster Preis gilt
    cfg["price_src"] = [{"fuel": "oil", "entity": "sensor.oelpreis", "factor": 0.01}]
    ha.states["sensor.oelpreis"] = {"state": "98.0", "attributes": {}}
    f.tick()
    assert f.data["prices"]["oil"][day] == 0.98
    assert f.price_on(src, sd, day) == 0.98                    # Live-Wert vom Tag ist jünger als die Liste
    pi = f.price_info()[0]
    assert pi["fuel"] == "oil" and pi["now"] == 0.98 and pi["origin"] == "Live-Quelle" and pi["live"] == 0.98 and pi["unit"] == "l"
    ha.states["sensor.oelpreis"]["state"] = "unavailable"
    f.tick()
    assert f.data["prices"]["oil"][day] == 0.98
    # Kosten je Tag nutzen den Preis des Tages
    sd["days"]["2026-01-05"] = {"run": 3600.0}
    sd["days"]["2026-01-12"] = {"run": 3600.0}
    assert f._totals(src, sd, f.use_map(src), "2026-01-01", "2026-01-31")["cost"] == round(2.5 * 1.0 + 2.5 * 0.98, 2)


def test_pellet_levels_and_factor():
    ofen = {"name": "Ofen", "type": "pellet", "run": {"kind": "state", "entity": "climate.ofen"}, "rate": 1.8,
            "levels": {"entity": "sensor.stufe", "min": 0.8, "max": 2.8, "steps": 5}, "tanks": [{"name": "Lager", "capacity": 1000}]}
    ha, cfg, f, t = mkfuel([ofen])
    src = f.sources()[0]
    ha.states["climate.ofen"] = {"state": "off", "attributes": {}}
    ha.states["sensor.stufe"] = {"state": "1", "attributes": {}}
    assert f.level_active(src) and f.level_rate(src) == 0.8
    ha.states["sensor.stufe"]["state"] = "P5"
    assert f.level_rate(src) == 2.8
    ha.states["sensor.stufe"]["state"] = "3"
    assert abs(f.level_rate(src) - 1.8) < 1e-9
    ha.states["sensor.stufe"]["state"] = "kaputt"
    assert abs(f.level_rate(src) - 1.8) < 1e-9
    ha.states["climate.ofen"]["state"] = "heat"
    ha.states["sensor.stufe"]["state"] = "5"
    f.tick(); t["now"] += 30
    for _ in range(120):                                       # 1 h Stufe 5
        f.tick(); t["now"] += 30
    ha.states["sensor.stufe"]["state"] = "1"
    for _ in range(120):                                       # 1 h Stufe 1
        f.tick(); t["now"] += 30
    use = list(f.use_map(src).values())
    assert abs(sum(use) - (2.8 + 0.8)) < 0.1
    sd = f._sd(src["id"])
    day = f._day(t["now"] - 60)
    assert "lu" in sd["days"][day]
    # Kalibrierung: zwei Ablesungen mit weniger Verbrauch als geschätzt → Faktor < 1
    f.add_reading(src["id"], 900, ts=BASE - 3 * 86400)
    sd["days"][f._day(BASE - 2 * 86400)] = {"run": 10 * 3600.0, "lu": 24.0, "lr": 10 * 3600.0}
    sd["days"][f._day(BASE - 1 * 86400)] = {"run": 10 * 3600.0, "lu": 24.0, "lr": 10 * 3600.0}
    sd["days"][f._day(BASE)] = {"run": 0.0}
    f.add_reading(src["id"], 900 - 36, ts=BASE + 1)
    assert sd["calib"] and abs(sd["calib"]["factor"] - 0.75) < 0.05 and sd["calib"]["kind"] == "reading"
    assert abs(f.use_map(src)[f._day(BASE - 2 * 86400)] - 24.0 * sd["calib"]["factor"]) < 0.01


def test_calibration_from_readings():
    ha, cfg, f, t = mkfuel([OIL])
    src = f.sources()[0]
    sd = f._sd(src["id"])
    d = [f._day(BASE - i * 86400) for i in (4, 3, 2, 1, 0)]
    f.add_reading(src["id"], 0, tanks=[1400, 1400], ts=BASE - 4 * 86400)
    for x in d[1:]:
        sd["days"][x] = {"run": 8 * 3600.0}                     # 4 Tage × 8 h
    f.add_reading(src["id"], 0, tanks=[1400, 1300], ts=BASE)     # 100 l verbraucht → 3,1 l/h
    assert sd["calib"]["kind"] == "reading" and abs(sd["calib"]["rate"] - 100 / 32.0) < 0.05
    f.add_reading(src["id"], 0, tanks=[1400, 1299.9], ts=BASE + 60)   # nur ~0 l verbraucht: zu wenig, bleibt beim alten Wert
    assert abs(sd["calib"]["rate"] - 100 / 32.0) < 0.05


@pytest.mark.asyncio
async def test_api_prices_roundtrip(tmp_path):
    store = ConfigStore(str(tmp_path / "s.json"))
    ctrl = Controller(None, store); ha = HA("ws://x", "t"); ctrl.ha = ha
    ha.states = {"sensor.oel": {"entity_id": "sensor.oel", "state": "101", "attributes": {}}}
    async with TestClient(TestServer(appmain.build_app(ctrl, store, ha))) as c:
        cfg = await (await c.get("/api/config")).json()
        cfg["modules"]["heat"] = True
        cfg["heat"]["sources"] = [{"type": "oil", "name": "Öl", "tanks": [{"capacity": 1500}]}]
        cfg["heat"]["prices"] = [{"fuel": "oil", "price": 1.04, "from": "2026-10-01"}]
        cfg["heat"]["price_src"] = [{"fuel": "oil", "entity": "sensor.oel", "factor": 0.01}]
        assert (await (await c.post("/api/config", json=cfg)).json())["ok"]
        r = await (await c.get("/api/heat/fuel")).json()
        p = r["prices"][0]
        assert p["fuel"] == "oil" and p["live"] == 1.01 and p["unit"] == "l" and r["sources"][0]["price"] == 1.04
        assert (await (await c.get("/api/config")).json())["heat"]["prices"][0]["price"] == 1.04
