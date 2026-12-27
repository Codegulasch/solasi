import os, tempfile, time
from datetime import datetime
import pytest
os.environ.setdefault("SOLASI_DATA", tempfile.mkdtemp())
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
import dayline as dl
import meterhist as mh
from util import now_local


def ts(date, hh, mm=0):
    return datetime.strptime(f"{date} {hh}:{mm}", "%Y-%m-%d %H:%M").replace(tzinfo=now_local().tzinfo).timestamp()


def test_add_get_and_slots(tmp_path):
    d = dl.DayLine(str(tmp_path))
    d.add(ts("2026-10-18", 12, 30), {"pv": 3000, "house": 500, "bat": 0, "imp": 0, "chg": 100, "soc": 71.26})
    day = d.get("2026-10-18")
    assert day["pv"][150] == 3000 and day["soc"][150] == 71.3 and day["pv"][149] is None
    d2 = dl.DayLine(str(tmp_path))                                   # von der Platte geladen
    assert d2.get("2026-10-18")["house"][150] == 500 and d2.dates() == ["2026-10-18"]
    assert d2.get("2026-10-17") is None and d2.get("../x") is None


def test_prune_keeps_latest(tmp_path):
    d = dl.DayLine(str(tmp_path), keep=3)
    for i in range(1, 7):
        d.add(ts(f"2026-10-{i:02d}", 10), {"pv": 1, "house": 1})
    assert d.dates() == ["2026-10-04", "2026-10-05", "2026-10-06"]


def test_seed_only_when_empty(tmp_path):
    d = dl.DayLine(str(tmp_path))
    pts = [[ts("2026-10-18", 9), 100, 200, 0], [ts("2026-10-18", 9, 5), 150, 210, 5]]
    d.seed(pts)
    assert d.get("2026-10-18")["pv"][108:110] == [100, 150]
    d.seed([[ts("2026-10-19", 9), 1, 1, 1]])
    assert d.dates() == ["2026-10-18"]


def test_summarize(tmp_path):
    d = dl.DayLine(str(tmp_path))
    for i in range(0, 288):
        h = i / 12
        d.add(ts("2026-10-18", i * 5 // 60, i * 5 % 60), {"pv": 2000 if 8 <= h < 16 else 0, "house": 600, "bat": 600 if (h >= 16 and h < 20) else 0,
                                                          "imp": 600 if h >= 20 else 0, "chg": 0, "soc": 80 if h < 20 else 16})
    s = dl.summarize(d.get("2026-10-18"), 16)
    assert round(s["pv_kwh"], 2) == 16.0 and round(s["house_kwh"], 1) == 14.4
    assert s["pv_peak"] == {"w": 2000, "at": "08:00"} and s["last_imp"] == "23:55"
    assert s["empty_from"] == "20:00" and 0.8 < s["autarky"] < 0.9


def test_hourly_night_and_leak():
    rows = [{"start": ts("2026-10-18", h) * 1000, "change": 0.001 if h < 5 else 0.01} for h in range(24)]   # 1 l/h in der Nacht
    hrs = mh.hourly_from_stats(rows)["2026-10-18"]
    nb = mh.night_base(hrs)
    assert round(nb["min"] * 1000) == 1
    assert mh.leak_found(hrs, 0.0005) and not mh.leak_found(hrs, 0.002)
    hrs[2] = 0.0
    assert not mh.leak_found(hrs, 0.0)                               # eine ruhige Stunde = kein Dauerverbrauch
    hrs[3] = None
    assert mh.night_base(hrs) is None


@pytest.mark.asyncio
async def test_api_and_leak_notification(tmp_path, monkeypatch):
    import main as appmain
    from aiohttp.test_utils import TestClient, TestServer
    from controller import Controller, ConfigStore
    from ha import HA
    store = ConfigStore(str(tmp_path / "s.json"))
    store.cfg["meters"]["items"] = [{"entity": "sensor.wasser", "name": "Wasser", "leak": True, "leak_lph": 5}]
    ctrl = Controller(None, store); ha = HA("ws://x", "t"); ctrl.ha = ha
    ctrl.dayline = dl.DayLine(str(tmp_path / "dl"))
    ctrl.dayline.add(time.time(), {"pv": 100, "house": 300, "bat": 0, "imp": 0, "chg": 0, "soc": 50})
    today = now_local().strftime("%Y-%m-%d")
    ha.states["sensor.wasser"] = {"state": "1", "attributes": {"unit_of_measurement": "m³"}}
    rows = [{"start": ts(today, h) * 1000, "change": 0.01} for h in range(0, 5)]     # 10 l/h in jeder Nachtstunde

    async def fake_call(msg, timeout=0):
        return {"sensor.wasser": rows}
    ha.call = fake_call
    sent = []

    class N:
        async def send(self, title, msg, tag="x"):
            sent.append((title, msg))
    ctrl.notifier = N()
    async with TestClient(TestServer(appmain.build_app(ctrl, store, ha))) as c:
        j = await (await c.get("/api/dayline")).json()
        assert j["ok"] and j["has"] and j["date"] == today and j["sum"]["points"] == 1 and len(j["pv"]) == 288
        assert (await c.get("/api/dayline?date=2026-01-01")).status == 200
        assert (await (await c.get("/api/dayline?date=2026-01-01")).json())["has"] is False
        assert (await c.get("/api/dayline?date=../etc")).status == 400
        w = await (await c.get(f"/api/meter_hourly?entity=sensor.wasser&date={today}")).json()
        assert w["ok"] and w["unit"] == "l" and w["hours"][0] == 10 and w["total"] == 50 and w["leak"] and w["night"]["min"] == 10
        assert (await c.get("/api/meter_hourly?entity=sensor.x")).status == 400
    monkeypatch.setattr("controller.now_local", lambda: datetime.strptime(today + " 07:00", "%Y-%m-%d %H:%M").replace(tzinfo=now_local().tzinfo))
    await ctrl.leak_check()
    await ctrl.leak_check()                                           # nur einmal pro Tag melden
    assert len(sent) == 1 and "Leck" in sent[0][0]
    ctrl.leak_sent.clear(); rows[2]["change"] = 0.0
    await ctrl.leak_check()
    assert len(sent) == 1                                             # eine ruhige Nachtstunde: kein Verdacht


def test_dayline_add_uses_fixed_slots_without_gaps(tmp_path):
    from controller import Controller, ConfigStore
    ctrl = Controller(None, ConfigStore(str(tmp_path / "s.json")))
    ctrl.dayline = dl.DayLine(str(tmp_path / "dl"))
    base = ts("2026-10-18", 10) // 300 * 300
    t = base
    for _ in range(40):                       # Zyklen mit 5,2 s Takt über ~3,5 Minuten und Versatz: kein Feld darf fehlen
        ctrl._dayline_add(100, 300, 0, 0, 50, now=t)
        t += 5.2
    # Takt von 301 s: jedes Feld bekommt trotzdem einen Wert
    for k in range(1, 8):
        ctrl._dayline_add(200, 400, 0, 0, 50, now=base + 301 * k)
    day = ctrl.dayline.get("2026-10-18")
    i0 = (10 * 60) // 5
    filled = [day["house"][i0 + k] for k in range(0, 7)]
    assert all(v is not None for v in filled), filled




def _cfg():
    import json, subprocess
    from controller import DEFAULT_CONFIG
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    cfg["grid"]["entity"] = "sensor.netz"
    u = cfg["units"][0]
    u.update(name="A", num="number.a", dir="select.a", soc="sensor.a_soc", pv="sensor.a_pv", power="sensor.a_pwr", power_basis="battery", capacity_kwh=5)
    return cfg


def test_backfill_rebuild_values():
    import backfill as bf
    cfg = _cfg()
    t0 = 1_800_000_000 // 300 * 300
    hist = {"sensor.netz": [(t0 - 100, "200")], "sensor.a_pv": [(t0 - 100, "500")], "sensor.a_pwr": [(t0 - 100, "-300")],
            "sensor.a_soc": [(t0 - 100, "60")]}
    rows = bf.rebuild(cfg, hist, t0, t0 + 900)
    assert len(rows) == 3
    r = rows[0]
    assert r["pv"] == 500 and r["imp"] == 200 and r["chg"] == 300 and r["bat"] == 0 and r["soc"] == 60
    assert r["house"] == 400          # Netz 200 + ins Haus 200 (500 PV - 300 Laden)
    assert bf.wanted(cfg)[0] == "sensor.netz"


@pytest.mark.asyncio
async def test_backfill_fills_gaps_only(tmp_path):
    from controller import Controller, ConfigStore
    store = ConfigStore(str(tmp_path / "s.json"))
    store.cfg.update(_cfg())
    ctrl = Controller(None, store)
    ctrl.dayline = dl.DayLine(str(tmp_path / "dl"))
    t1 = int(time.time() // 300) * 300
    t0 = t1 - 3600
    own_ts = t0 + 150 + 300 * 2
    ctrl.dayline.add(own_ts, {"pv": 111, "house": 222, "bat": 0, "imp": 0, "chg": 0, "soc": 50})   # eigene Aufzeichnung bleibt

    class H:
        api_url = "http://x"
        connected = True

        async def history(self, ids, start, end):
            iso = lambda t: datetime.fromtimestamp(t).astimezone().isoformat()  # noqa: E731
            mk = lambda eid, v: [{"entity_id": eid, "state": v, "last_changed": iso(t0 - 300)}]  # noqa: E731
            return [mk("sensor.netz", "200"), mk("sensor.a_pv", "500"), mk("sensor.a_pwr", "-300"), mk("sensor.a_soc", "60")]
    ctrl.ha = H()
    n = await ctrl.backfill_dayline(1)
    assert n >= 11                                              # 12 Felder minus das eigene (und evtl. ein Randfeld)
    dt = datetime.fromtimestamp(own_ts)
    day = ctrl.dayline.get(dt.strftime("%Y-%m-%d"))
    i = dl.slot_of(dt.astimezone(now_local().tzinfo))
    assert day["house"][i] == 222 and not day["bf"][i]
    assert day["house"][i - 1] == 400 and day["bf"][i - 1] == 1
    assert await ctrl.backfill_dayline(1) == 0                  # zweiter Lauf füllt nichts mehr
