import asyncio, os, sys, tempfile
os.environ.setdefault("SOLASI_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
sys.path.insert(0, os.path.dirname(__file__))
import pytest
from aiohttp.test_utils import TestClient, TestServer
import heat
import main as appmain
from controller import Controller, ConfigStore, module_on, clean_modules
from ha import HA


class FakeHA:
    def __init__(self):
        self.states, self.calls, self.connected = {}, [], True

    def state(self, e):
        s = self.states.get(e)
        return None if s is None else s["state"]

    def attr(self, e, n, d=None):
        s = self.states.get(e)
        return d if not s else (s.get("attributes") or {}).get(n, d)

    async def call_service(self, d, s, data):
        self.calls.append((d, s, data))


def mkcfg(**kw):
    return heat.clean_heat({"rooms": [
        {"name": "Wohnzimmer", "climate": "climate.wz", "comfort": 21, "eco": 17},
        {"name": "Bad", "climate": "climate.bad", "valve": "sensor.bad_valve", "window": "binary_sensor.bad_win"}], **kw})


def mk(now=1000.0):
    ha = FakeHA()
    ha.states = {"climate.wz": {"state": "heat", "attributes": {"current_temperature": 20.4, "temperature": 21, "hvac_action": "heating"}},
                 "climate.bad": {"state": "auto", "attributes": {"current_temperature": 22.0, "temperature": 22, "hvac_action": "idle"}},
                 "sensor.bad_valve": {"state": "0", "attributes": {}}, "binary_sensor.bad_win": {"state": "off", "attributes": {}}}
    cfg = mkcfg()
    t = {"now": now}
    h = heat.Heat(ha, lambda: cfg, "x", clock=lambda: t["now"])
    return ha, cfg, h, t


def test_clean_heat():
    c = heat.clean_heat({"rooms": [{"name": "A", "climate": "climate.a"}, {"name": "B", "climate": "sensor.kaputt"}, {"name": "", "climate": "climate.c"},
                                  {"name": "A", "climate": "climate.a2", "comfort": 99, "eco": "x"}, "x"],
                         "boost_temp": 99, "boost_min": 0, "pump": {"power": " sensor.p "}})
    assert [r["id"] for r in c["rooms"]] == ["a", "a2"]
    assert c["rooms"][1]["comfort"] == 30 and c["rooms"][1]["eco"] == 17
    assert c["boost_temp"] == 30 and c["boost_min"] == 5 and c["pump"]["power"] == "sensor.p" and c["pump"]["name"] == "Wärmepumpe"
    assert heat.clean_heat("x")["rooms"] == []


def test_modules():
    assert module_on({}, "hogs") is True and module_on({"modules": {"hogs": False}}, "hogs") is False
    m = clean_modules({"hogs": 0, "heat": 1, "unbekannt": True})
    assert m["hogs"] is False and m["heat"] is True and m["steer"] is True and "unbekannt" not in m


def test_view():
    ha, cfg, h, _ = mk()
    v = h.view()
    wz, bad = v["rooms"]
    assert wz["heating"] and wz["cur"] == 20.4 and wz["target"] == 21 and wz["mode"] == "auto"
    assert not bad["heating"] and bad["valve"] == 0 and not bad["window"]
    assert v["heating"] == 1 and v["pump"] is None
    ha.states["binary_sensor.bad_win"]["state"] = "on"
    ha.states["climate.wz"]["state"] = "unavailable"
    v = h.view()
    assert v["rooms"][1]["window"] and v["rooms"][0]["mode"] == "offline" and not v["rooms"][0]["heating"]


def test_pump():
    ha, cfg, h, _ = mk()
    cfg["pump"].update(power="sensor.pw", heat="sensor.hw", flow="sensor.vl")
    ha.states.update({"sensor.pw": {"state": "0.5", "attributes": {"unit_of_measurement": "kW"}},
                      "sensor.hw": {"state": "1750", "attributes": {"unit_of_measurement": "W"}}, "sensor.vl": {"state": "34.2", "attributes": {}}})
    p = h.pump_view()
    assert p["power"] == 500 and p["heat"] == 1750 and p["cop"] == 3.5 and p["flow"] == 34.2 and p["ret"] is None
    ha.states["sensor.pw"] = {"state": "10", "attributes": {"unit_of_measurement": "W"}}
    assert h.pump_view()["cop"] is None            # Standby: kein COP


@pytest.mark.asyncio
async def test_commands_and_boost():
    ha, cfg, h, t = mk()
    assert await h.set_target("wohnzimmer", 22.3)
    assert ha.calls[-1] == ("climate", "set_temperature", {"entity_id": "climate.wz", "temperature": 22.5})
    assert not await h.set_target("gibtsnicht", 20) and not await h.set_target("wohnzimmer", "x")
    assert await h.set_mode("bad", "boost")
    assert ha.calls[-1][2]["temperature"] == 24.0 and h.view()["rooms"][1]["mode"] == "boost" and h.view()["rooms"][1]["boost_left"] == 30
    n = len(ha.calls)
    assert await h.tick() == [] and len(ha.calls) == n
    t["now"] += 31 * 60
    assert await h.tick() == ["bad"]
    assert ha.calls[-1] == ("climate", "set_hvac_mode", {"entity_id": "climate.bad", "hvac_mode": "auto"})
    assert h.view()["rooms"][1]["mode"] == "auto"
    assert await h.set_mode("bad", "off") and ha.calls[-1][2]["hvac_mode"] == "off"
    assert await h.set_target("bad", 20)                      # aus → erst wieder an
    ha.states["climate.bad"]["state"] = "off"
    ha.calls.clear()
    await h.set_target("bad", 20)
    assert ha.calls[0][1] == "set_hvac_mode" and ha.calls[0][2]["hvac_mode"] == "heat" and ha.calls[1][1] == "set_temperature"
    assert not await h.set_mode("bad", "quatsch")


@pytest.mark.asyncio
async def test_scenes():
    ha, cfg, h, _ = mk()
    assert await h.scene("away") == 2
    assert [c[2]["temperature"] for c in ha.calls] == [17.0, 17.0]
    ha.calls.clear()
    await h.scene("comfort")
    assert [c[2]["temperature"] for c in ha.calls] == [21.0, 21.0]
    ha.calls.clear()
    await h.scene("holiday")
    assert ha.calls[0][2]["temperature"] == 15.0
    ha.calls.clear()
    await h.scene("auto")
    assert all(c[1] == "set_hvac_mode" and c[2]["hvac_mode"] == "auto" for c in ha.calls)
    assert await h.scene("quatsch") == 0


def test_boost_persist(tmp_path):
    ha, cfg, h, t = mk()
    store = {}
    h2 = heat.Heat(ha, lambda: cfg, "p", save=lambda p, o: store.update(o), load=lambda p, d: {"boost": {"bad": 5000.0}}, clock=lambda: 1000.0)
    assert h2.boost == {"bad": 5000.0}


@pytest.mark.asyncio
async def test_api(tmp_path):
    store = ConfigStore(str(tmp_path / "s.json"))
    ctrl = Controller(None, store); ha = HA("ws://x", "t"); ctrl.ha = ha
    calls = []

    async def cs(d, s, data):
        calls.append((d, s, data))
    ha.call_service = cs
    ha.states = {"climate.wz": {"entity_id": "climate.wz", "state": "heat", "attributes": {"friendly_name": "WZ", "current_temperature": 20, "temperature": 21}},
                 "climate.k": {"entity_id": "climate.k", "state": "heat", "attributes": {"friendly_name": "Küche"}}}
    async with TestClient(TestServer(appmain.build_app(ctrl, store, ha))) as c:
        r = await (await c.get("/api/heat")).json()
        assert r["off"] and r["rooms"] == []                     # Modul standardmäßig aus
        cfg = await (await c.get("/api/config")).json()
        assert cfg["modules"]["heat"] is False and cfg["modules"]["hogs"] is True
        cfg["modules"]["heat"] = True
        cfg["heat"]["rooms"] = [{"name": "Wohnzimmer", "climate": "climate.wz"}, {"name": "", "climate": "climate.x"}]
        assert (await (await c.post("/api/config", json=cfg)).json())["ok"]
        r = await (await c.get("/api/heat")).json()
        assert [x["id"] for x in r["rooms"]] == ["wohnzimmer"] and r["rooms"][0]["cur"] == 20
        d = await (await c.get("/api/heat/discover")).json()
        assert [x["entity"] for x in d["climates"]] == ["climate.k"]
        r = await c.post("/api/heat/room", json={"id": "wohnzimmer", "temp": 22})
        assert r.status == 200 and calls[-1][1] == "set_temperature"
        assert (await c.post("/api/heat/room", json={"id": "nix", "temp": 22})).status == 400
        r = await c.post("/api/heat/room", json={"id": "wohnzimmer", "mode": "boost"})
        assert (await r.json())["rooms"][0]["mode"] == "boost"
        assert (await c.post("/api/heat/scene", json={"scene": "away"})).status == 200
        assert (await c.post("/api/heat/scene", json={"scene": "x"})).status == 400


def test_tado_siblings():
    """tado CE: climate-Attribute stimmen im Automatikbetrieb nicht, die Geräte-Sensoren schon."""
    ha = FakeHA()
    ha.states = {
        "climate.wohnzimmer": {"state": "auto", "attributes": {"friendly_name": "Wohnzimmer", "current_temperature": 22.0, "temperature": 25, "hvac_action": "heating"}},
        "sensor.wohnzimmer_temperatur": {"state": "19.3", "attributes": {"friendly_name": "Wohnzimmer Temperatur", "device_class": "temperature", "unit_of_measurement": "°C"}},
        "sensor.wohnzimmer_ziel": {"state": "19.0", "attributes": {"friendly_name": "Wohnzimmer Ziel", "unit_of_measurement": "°C"}},
        "sensor.wohnzimmer_luftfeuchtigkeit": {"state": "49", "attributes": {"friendly_name": "Wohnzimmer Luftfeuchtigkeit", "device_class": "humidity", "unit_of_measurement": "%"}},
        "sensor.wohnzimmer_heizung": {"state": "0.0", "attributes": {"friendly_name": "Wohnzimmer Heizung", "unit_of_measurement": "%"}},
        "binary_sensor.wohnzimmer_fenster": {"state": "on", "attributes": {"friendly_name": "Wohnzimmer Fenster", "device_class": "window"}},
        "binary_sensor.wohnzimmer_verbindung": {"state": "on", "attributes": {"friendly_name": "Wohnzimmer Verbindung", "device_class": "connectivity"}},
    }
    sib = heat.siblings(ha, "climate.wohnzimmer")
    assert sib["temp"] == "sensor.wohnzimmer_temperatur" and sib["target"] == "sensor.wohnzimmer_ziel"
    assert sib["valve"] == "sensor.wohnzimmer_heizung" and sib["window"] == "binary_sensor.wohnzimmer_fenster"
    cfg = heat.clean_heat({"rooms": [{"name": "Wohnzimmer", "climate": "climate.wohnzimmer"}]})
    h = heat.Heat(ha, lambda: {"heat": cfg}, os.path.join(tempfile.mkdtemp(), "heat.json"))
    v = h.room_view(cfg["rooms"][0])
    assert v["cur"] == 19.3 and v["target"] == 19.0 and v["valve"] == 0 and not v["heating"] and v["window"]
    # manuell gesetzter Sensor hat Vorrang
    ha.states["sensor.x"] = {"state": "18.5", "attributes": {}}
    cfg["rooms"][0]["temp"] = "sensor.x"
    assert h.room_view(cfg["rooms"][0])["cur"] == 18.5
    ha.states["binary_sensor.wohnzimmer_verbindung"]["state"] = "off"
    assert h.room_view(cfg["rooms"][0])["online"] is False
