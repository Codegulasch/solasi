"""SOLASI – Home-Assistant-Add-on (Ingress-Oberfläche + Regelung für Anker SOLIX)."""
import asyncio
import time
import logging
import os
import signal
from datetime import datetime, timedelta, timezone

from aiohttp import web

import copy
import accounts as acc
import update as upd

import discover
import goals
import hogs
import meterhist
import replay
import selfcheck
from controller import Controller, ConfigStore, module_on, clean_modules
from ha import HA
from util import data_path, now_local

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("solasi")

HERE = os.path.dirname(os.path.abspath(__file__))
HA_URL = os.environ.get("HA_WS_URL", "ws://supervisor/core/websocket")
TOKEN = os.environ.get("SUPERVISOR_TOKEN", "")
CONFIG_PATH = os.environ.get("SOLASI_CONFIG", "/data/settings.json")
PORT = int(os.environ.get("PORT", "8099"))
DIRECT_PORT = int(os.environ.get("SOLASI_DIRECT_PORT", "8100"))
HA_API_URL = os.environ.get("HA_API_URL", "http://supervisor/core/api")


RESTART_CODE = 75           # boot.py startet SOLASI bei diesem Code neu (lokales Update, Zurücksetzen)
STOP_EVENT = None
RESTART = {"requested": False}
CONFIRM_AFTER_S = 60        # so lange muss ein lokal eingespielter Stand laufen, bis er als stabil gilt


def schedule_restart(delay=1.0):
    """Beendet SOLASI geordnet (Speicher werden freigegeben) und meldet dem Startprogramm, dass neu gestartet werden soll."""
    RESTART["requested"] = True
    loop = asyncio.get_event_loop()
    if STOP_EVENT is not None:
        loop.call_later(delay, STOP_EVENT.set)


async def confirm_later():
    await asyncio.sleep(CONFIRM_AFTER_S)
    if upd.confirm():
        log.info("Lokaler Stand läuft stabil und ist bestätigt")


def read_version():
    """Version aus der Umgebung (Docker-Build), sonst aus config.yaml (Entwicklung/Tests), sonst „dev“."""
    v = os.environ.get("SOLASI_VERSION")
    if v:
        return v
    try:
        with open(os.path.join(HERE, "..", "config.yaml"), encoding="utf-8") as f:
            for line in f:
                if line.startswith("version:"):
                    return line.split(":", 1)[1].strip().strip("\"'")
    except OSError:
        pass
    return "dev"


VERSION = read_version()
CARD_SRC = os.path.join(HERE, "card", "solasi-card.js")
# Mögliche Einhängepunkte der Home-Assistant-Konfiguration im Container
CONFIG_DIRS = os.environ.get("SOLASI_CONFIG_DIRS", "/homeassistant:/config:/ha_config").split(":")
CARD_BASE_URL = "/local/solasi/solasi-card.js"
# Ingress-Anfragen kommen ausschließlich vom Supervisor-Proxy
ALLOWED = {"172.30.32.2", "127.0.0.1", "::1"}
if os.environ.get("SOLASI_ALLOW_ALL"):
    ALLOWED = None


@web.middleware
async def guard(request, handler):
    if ALLOWED is not None and request.remote not in ALLOWED:
        return web.Response(status=403, text="Zugriff nur über Home Assistant")
    return await handler(request)


def card_text(src=CARD_SRC):
    """Dashboard-Karte mit eingesetzter Version."""
    with open(src, encoding="utf-8") as f:
        return f.read().replace("__VERSION__", VERSION)


def install_card(dirs=None, src=CARD_SRC):
    """Kopiert die Dashboard-Karte nach <config>/www/solasi/. Liefert (Zielpfad|None, www_neu_angelegt)."""
    for base in dirs or CONFIG_DIRS:
        if not os.path.isfile(os.path.join(base, "configuration.yaml")) and not os.path.isdir(os.path.join(base, ".storage")):
            continue
        www = os.path.join(base, "www")
        created = not os.path.isdir(www)
        try:
            target_dir = os.path.join(www, "solasi")
            os.makedirs(target_dir, exist_ok=True)
            target = os.path.join(target_dir, "solasi-card.js")
            with open(target, "w", encoding="utf-8") as f:
                f.write(card_text(src))
            return target, created
        except OSError as e:
            log.warning("Karte konnte nicht nach %s kopiert werden: %s", base, e)
    return None, False


LOGIN_HTML = """<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SOLASI – Anmelden</title>
<style>body{font-family:system-ui,sans-serif;background:#f4f6f8;display:flex;min-height:100vh;align-items:center;justify-content:center;margin:0}form{background:#fff;padding:28px;border-radius:16px;box-shadow:0 8px 30px rgba(0,0,0,.12);width:min(340px,92vw)}h1{margin:0 0 4px}p{color:#667;margin:0 0 16px;font-size:.9rem}input,button{width:100%;box-sizing:border-box;padding:12px;margin-top:10px;font-size:1rem;border-radius:10px;border:1px solid #ccd}button{background:#1b7f5c;color:#fff;border:0;font-weight:700;cursor:pointer}#e{color:#b00020;min-height:1.2em;margin-top:10px;font-size:.9rem}</style>
<form id="f"><h1>☀️ SOLASI</h1><p>__INFO__</p><input id="n" placeholder="Name" autocomplete="username" autofocus><input id="p" type="password" placeholder="Passwort" autocomplete="current-password"><button>Anmelden</button><div id="e"></div></form>
<script>f.onsubmit=async e=>{e.preventDefault();const r=await fetch("api/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({name:n.value,password:p.value})});const j=await r.json();if(j.ok)location.reload();else e_.textContent=j.error};const e_=document.getElementById("e");</script></html>"""


def make_direct_middleware(accounts):
    @web.middleware
    async def direct_auth(request, handler):
        path = request.path
        if path in ("/api/login", "/api/logout"):
            return await handler(request)
        user = accounts.user_for(request.cookies.get("solasi_session"))
        if user is None and not accounts.has_any():
            user = {"name": "", "role": "owner"}        # ohne Konten: offener Zugang wie bei PrintDock (jeder im Netz = Besitzer)
        if user is None:
            if path.startswith("/api/") or path.endswith(".js"):
                return web.json_response({"ok": False, "error": "Bitte anmelden"}, status=401)
            return web.Response(text=LOGIN_HTML.replace("__INFO__", "Melde dich an."), content_type="text/html", headers={"Cache-Control": "no-store"})
        if not acc.allowed(user["role"], request.method, path):
            return web.json_response({"ok": False, "error": "Dafür fehlt deiner Rolle die Berechtigung"}, status=403)
        request["user"], request["role"] = user["name"], user["role"]
        return await handler(request)
    return direct_auth


def build_app(ctrl, store, ha, accounts=None, direct=False):
    routes = web.RouteTableDef()
    accounts = accounts if accounts is not None else acc.AccountStore(data_path("accounts.json"))

    @routes.post("/api/login")
    async def login(request):
        body = await request.json()
        tok, err = accounts.login(body.get("name"), body.get("password"), request.remote or "")
        if not tok:
            return web.json_response({"ok": False, "error": err}, status=429 if err and "Zu viele" in err else 401)
        r = web.json_response({"ok": True})
        r.set_cookie("solasi_session", tok, max_age=acc.SESSION_S, httponly=True, samesite="Lax")
        return r

    @routes.post("/api/logout")
    async def logout(request):
        accounts.logout(request.cookies.get("solasi_session"))
        r = web.json_response({"ok": True})
        r.del_cookie("solasi_session")
        return r

    @routes.get("/api/me")
    async def me(request):
        return web.json_response({"name": request.get("user") or ("Offener Zugang" if direct else "Home Assistant"),
                                  "role": request.get("role") or "owner", "direct": direct,
                                  "open": direct and not accounts.has_any(), "roles": acc.ROLES})

    @routes.get("/api/accounts")
    async def accounts_get(_):
        return web.json_response({"users": accounts.list(), "roles": acc.ROLES})

    @routes.post("/api/accounts")
    async def accounts_post(request):
        b = await request.json()
        name = str(b.get("name") or "")
        err = accounts.create(name, b.get("password"), b.get("role")) if b.get("create") else \
            (accounts.set_password(name, b["password"]) if b.get("password") else None) or \
            (accounts.set_role(name, b["role"]) if b.get("role") else None)
        if err:
            return web.json_response({"ok": False, "error": err}, status=400)
        ctrl.event("info", f"Konto „{name}“ " + ("angelegt" if b.get("create") else "geändert"))
        return web.json_response({"ok": True, "users": accounts.list()})

    @routes.delete("/api/accounts/{name}")
    async def accounts_del(request):
        name = request.match_info["name"]
        err = accounts.delete(name)
        if err:
            return web.json_response({"ok": False, "error": err}, status=400)
        ctrl.event("info", f"Konto „{name}“ gelöscht")
        return web.json_response({"ok": True, "users": accounts.list()})

    @routes.get("/")
    async def index(_):
        return web.FileResponse(os.path.join(HERE, "static", "index.html"),
                                headers={"Cache-Control": "no-store"})

    @routes.get("/api/update")
    async def update_get(_):
        return web.json_response({**upd.status(), "direct": direct, "restart_code": RESTART_CODE})

    def _update_allowed(request):
        """Code einspielen darf nur der Besitzer über Home Assistant (Ingress), nie über den direkten Port."""
        if direct or request.app.get("direct", True):
            return web.json_response({"ok": False, "error": "Updates sind nur über die Home-Assistant-Oberfläche möglich, nicht über den direkten Zugang"}, status=403)
        return None

    @routes.post("/api/update/upload")
    async def update_upload(request):
        denied = _update_allowed(request)
        if denied is not None:    # aiohttp-Antworten gelten als „falsch“, deshalb ausdrücklich prüfen
            return denied
        if request.content_length and request.content_length > upd.MAX_ZIP:
            return web.json_response({"ok": False, "error": "Die Datei ist größer als 25 MB"}, status=413)
        data = await request.read()
        info, err = upd.validate(data)
        if not info:
            return web.json_response({"ok": False, "error": err}, status=400)
        stage, err = await upd.stage_and_test(data, info)
        if not stage:
            return web.json_response({"ok": False, "error": err}, status=400)
        upd.install(stage, info)
        ctrl.event("info", f"Lokales Update {info['version']} eingespielt ({len(info['files'])} Dateien), SOLASI startet neu")
        schedule_restart(1.5)
        return web.json_response({"ok": True, "version": info["version"], "files": len(info["files"]), "restart": True})

    @routes.post("/api/update/rollback")
    async def update_rollback(request):
        denied = _update_allowed(request)
        if denied is not None:    # aiohttp-Antworten gelten als „falsch“, deshalb ausdrücklich prüfen
            return denied
        try:
            body = await request.json()
        except Exception:  # noqa: BLE001
            body = {}
        to = "previous" if body.get("to") == "previous" else "image"
        ok, text = upd.rollback(to)
        if not ok:
            return web.json_response({"ok": False, "error": text}, status=400)
        ctrl.event("info", f"Lokales Update: {text}")
        schedule_restart(1.5)
        return web.json_response({"ok": True, "text": text, "restart": True})

    @routes.get("/api/status")
    async def status(_):
        st = dict(ctrl.status)
        st.setdefault("connected", ha.connected)
        st["enabled"] = store.cfg["enabled"]
        st["dry_run"] = store.cfg["dry_run"]
        st["safety"] = dict(ctrl.safety)
        st["events"] = list(ctrl.events)[:80]
        st["app"] = {"version": VERSION, "image_version": os.environ.get("SOLASI_IMAGE_VERSION") or VERSION,
                     "overlay": os.environ.get("SOLASI_OVERLAY") == "1"}
        st["mode_id"] = goals.active_mode(store.cfg)
        m = goals.mode_by_id(store.cfg, st["mode_id"]) if st["mode_id"] else None
        st["mode_name"] = m["name"] if m else ""
        st["mode_icon"] = m.get("icon", "") if m else ""
        st["mode_effect"] = goals.effect(store.cfg, st.get("units"))
        return web.json_response(st)

    @routes.get("/api/defaults")
    async def defaults_get(_):
        """Vorlagen für neu angelegte Elemente (z. B. weiterer Speicher)."""
        from controller import default_unit
        return web.json_response({"unit": default_unit("Speicher")})

    @routes.get("/api/discover")
    async def discover_get(_):
        """Erkennt Speicher und Netz-Sensoren in Home Assistant (Einrichtungs-Assistent)."""
        return web.json_response(discover.discover(ha.states or {}, store.cfg))

    def _hog_filter(q):
        def iv(k, d=None):
            try:
                return int(q.get(k))
            except (TypeError, ValueError):
                return d
        wd = [int(x) for x in (q.get("wd") or "").split(",") if x.strip().isdigit() and 0 <= int(x) <= 6]
        return iv("days", 7), iv("from"), iv("to"), wd

    @routes.get("/api/hogs")
    async def hogs_get(request):
        """Rangliste der Stromfresser für Zeitraum, Uhrzeit und Wochentage."""
        days, tf, tt, wd = _hog_filter(request.query)
        devs = (store.cfg.get("hogs") or {}).get("devices") or []
        res = ctrl.hogs.rank(devs, days, tf, tt, wd, float((store.cfg.get("prices") or {}).get("import_ct", 35.0)))
        res["info"] = ctrl.hogs.info()
        res["configured"] = len(devs)
        res["profile"] = {d["id"]: ctrl.hogs.profile(d["id"], days, tf, tt, wd) for d in devs[:40]}
        return web.json_response(res)

    @routes.get("/api/hogs/curve")
    async def hogs_curve(request):
        q = request.query
        dev = q.get("dev") or ""
        ok = {d["id"] for d in (store.cfg.get("hogs") or {}).get("devices") or []} | {hogs.HOUSE}
        if dev not in ok:
            return web.json_response({"error": "unbekanntes Gerät"}, status=400)
        try:
            res = int(q.get("res") or 60)
            day = q.get("day") or None
            if day:
                datetime.strptime(day, "%Y-%m-%d")
            cmp_day = q.get("cmp") or None
            if cmp_day:
                datetime.strptime(cmp_day, "%Y-%m-%d")
        except ValueError:
            return web.json_response({"error": "ungültiger Parameter"}, status=400)
        out = {"dev": dev, "res": res, "points": ctrl.hogs.curve(dev, day, res)}
        if cmp_day:
            out["compare"] = ctrl.hogs.curve(dev, cmp_day, res)
        return web.json_response(out)

    @routes.get("/api/hogs/day")
    async def hogs_day(request):
        q = request.query
        devs = (store.cfg.get("hogs") or {}).get("devices") or []
        info = ctrl.hogs.info()
        today = now_local().strftime("%Y-%m-%d")
        day = q.get("date") or today
        try:
            datetime.strptime(day, "%Y-%m-%d")
        except ValueError:
            return web.json_response({"error": "ungültiges Datum"}, status=400)
        dev = q.get("dev") or None
        if dev and dev not in {d["id"] for d in devs}:
            return web.json_response({"error": "unbekanntes Gerät"}, status=400)
        res = ctrl.hogs.day_overview(devs[:40], day, dev, float((store.cfg.get("prices") or {}).get("import_ct", 35.0)))
        res["today"] = today
        res["first"] = datetime.fromtimestamp(info["since"], now_local().tzinfo).strftime("%Y-%m-%d") if info.get("since") else None
        return web.json_response(res)

    @routes.get("/api/hogs/discover")
    async def hogs_discover(_):
        """Leistungssensoren (W/kW) in Home Assistant, die als Stromfresser in Frage kommen."""
        have = {d["power"] for d in (store.cfg.get("hogs") or {}).get("devices") or []}
        out = []
        for eid, st in (ha.states or {}).items():
            if not eid.startswith("sensor."):
                continue
            a = st.get("attributes") or {}
            if a.get("device_class") != "power" and a.get("unit_of_measurement") not in ("W", "kW"):
                continue
            if eid in have or eid.startswith("sensor.solasi_"):
                continue
            out.append({"entity": eid, "name": a.get("friendly_name") or eid, "w": st.get("state"), "unit": a.get("unit_of_measurement") or "W"})
        out.sort(key=lambda x: x["name"].lower())
        return web.json_response({"sensors": out[:300]})

    @routes.get("/api/heat")
    async def heat_get(_):
        if not module_on(store.cfg, "heat"):
            return web.json_response({"rooms": [], "heating": 0, "pump": None, "off": True})
        return web.json_response(ctrl.heat.view())

    @routes.get("/api/heat/discover")
    async def heat_discover(_):
        """Thermostate (climate) und Messwerte, die für Räume und Wärmepumpe in Frage kommen."""
        have = {r["climate"] for r in (store.cfg.get("heat") or {}).get("rooms") or []}
        out = []
        for eid, st in (ha.states or {}).items():
            if eid.startswith("climate.") and eid not in have:
                a = st.get("attributes") or {}
                out.append({"entity": eid, "name": a.get("friendly_name") or eid, "temp": a.get("current_temperature")})
        out.sort(key=lambda x: x["name"].lower())
        return web.json_response({"climates": out[:100]})

    async def _heat_body(req):
        try:
            b = await req.json()
        except Exception:  # noqa: BLE001
            b = {}
        return b if isinstance(b, dict) else {}

    @routes.post("/api/heat/room")
    async def heat_room(req):
        b = await _heat_body(req)
        rid = str(b.get("id") or "")
        try:
            if "temp" in b:
                ok = await ctrl.heat.set_target(rid, b["temp"])
            else:
                ok = await ctrl.heat.set_mode(rid, str(b.get("mode") or ""))
        except Exception as e:  # noqa: BLE001
            return web.json_response({"ok": False, "error": f"Home Assistant: {e}"}, status=502)
        if not ok:
            return web.json_response({"ok": False, "error": "Raum oder Wert unbekannt"}, status=400)
        ctrl.event("info", f"Wärme: {rid} {'→ ' + str(b['temp']) + ' °C' if 'temp' in b else '→ ' + str(b.get('mode'))} ({req.get('user') or 'Oberfläche'})")
        return web.json_response({"ok": True, **ctrl.heat.view()})

    @routes.post("/api/heat/scene")
    async def heat_scene(req):
        b = await _heat_body(req)
        try:
            n = await ctrl.heat.scene(str(b.get("scene") or ""), b.get("until"))
        except Exception as e:  # noqa: BLE001
            return web.json_response({"ok": False, "error": f"Home Assistant: {e}"}, status=502)
        if not n:
            return web.json_response({"ok": False, "error": "Szene unbekannt oder keine Räume"}, status=400)
        ctrl.event("info", f"Wärme: Szene „{b.get('scene')}“ für {n} Räume ({req.get('user') or 'Oberfläche'})")
        return web.json_response({"ok": True, **ctrl.heat.view()})

    @routes.post("/api/heat/offset")
    async def heat_offset(req):
        b = await _heat_body(req)
        try:
            ok = await ctrl.heat.set_offset(b.get("offset"))
        except Exception as e:  # noqa: BLE001
            return web.json_response({"ok": False, "error": f"Home Assistant: {e}"}, status=502)
        if not ok:
            return web.json_response({"ok": False, "error": "Wert ungültig"}, status=400)
        ctrl.event("info", f"Wärme: Haus {float(b['offset']):+.1f} °C ({req.get('user') or 'Oberfläche'})")
        return web.json_response({"ok": True, **ctrl.heat.view()})

    @routes.get("/api/heat/fuel")
    async def heat_fuel(_):
        if not module_on(store.cfg, "heat"):
            return web.json_response({"sources": [], "off": True})
        return web.json_response(ctrl.heat.fuel.view())

    @routes.get("/api/heat/trace")
    async def heat_trace(req):
        if not module_on(store.cfg, "heat"):
            return web.json_response({"step": 900, "points": [], "off": True})
        try:
            hours = int(req.query.get("hours", "24"))
        except ValueError:
            hours = 24
        return web.json_response(ctrl.heat.fuel.trace(hours, req.query.get("room") or None))

    @routes.get("/api/heat/stats")
    async def heat_stats(req):
        if not module_on(store.cfg, "heat"):
            return web.json_response({"days": [], "sources": [], "rooms": [], "off": True})
        try:
            days = int(req.query.get("days", "30"))
        except ValueError:
            days = 30
        return web.json_response(ctrl.heat.fuel.stats(days))

    @routes.get("/api/heat/power")
    async def heat_power(req):
        """Leistung der Laufzeit-Quelle der letzten Stunden – Hilfe beim Einstellen der Schwelle."""
        src = ctrl.heat.fuel.source(req.query.get("source", ""))
        if not src or src["run"]["kind"] != "power":
            return web.json_response({"points": [], "error": "Keine Leistungs-Quelle eingestellt"})
        try:
            hours = max(1, min(48, int(req.query.get("hours", "6"))))
        except ValueError:
            hours = 6
        eid = src["run"]["entity"]
        end = datetime.now(timezone.utc)
        start = end - timedelta(hours=hours)
        try:
            raw = await ha.history([eid], start, end)
        except Exception as e:  # noqa: BLE001
            return web.json_response({"points": [], "error": f"Verlauf nicht lesbar: {e}"})
        pts = sorted(replay.parse_history(raw).get(eid) or [])
        kw = str(ha.attr(eid, "unit_of_measurement") or "").lower() == "kw"
        n = 72
        step = hours * 3600 / n
        out, i, cur = [], 0, None
        for k in range(n):
            t = start.timestamp() + (k + 1) * step
            while i < len(pts) and pts[i][0] <= t:
                try:
                    cur = float(pts[i][1]) * (1000.0 if kw else 1.0)
                except (TypeError, ValueError):
                    pass
                i += 1
            out.append(None if cur is None else round(cur))
        return web.json_response({"points": out, "step_s": step, "threshold": src["run"]["threshold"], "unit": "W"})

    async def _fuel_cmd(req, fn, what):
        b = await _heat_body(req)
        ok = fn(b)
        if not ok:
            return web.json_response({"ok": False, "error": "Angaben unvollständig oder Erzeuger unbekannt"}, status=400)
        ctrl.event("info", f"Wärme: {what} ({req.get('user') or 'Oberfläche'})")
        return web.json_response({"ok": True, **ctrl.heat.fuel.view()})

    @routes.post("/api/heat/delivery")
    async def heat_delivery(req):
        f = ctrl.heat.fuel
        return await _fuel_cmd(req, lambda b: f.add_delivery(str(b.get("source") or ""), str(b.get("date") or ""), b.get("amount"), b.get("price"), bool(b.get("full")), b.get("level")), "Lieferung eingetragen")

    @routes.post("/api/heat/delivery/delete")
    async def heat_delivery_del(req):
        f = ctrl.heat.fuel
        return await _fuel_cmd(req, lambda b: f.del_delivery(str(b.get("source") or ""), str(b.get("id") or "")), "Lieferung gelöscht")

    @routes.post("/api/heat/reading")
    async def heat_reading(req):
        f = ctrl.heat.fuel
        return await _fuel_cmd(req, lambda b: f.add_reading(str(b.get("source") or ""), b.get("level"), b.get("tanks") if isinstance(b.get("tanks"), list) else None), "Tankstand abgelesen")

    @routes.post("/api/heat/reading/delete")
    async def heat_reading_del(req):
        f = ctrl.heat.fuel
        return await _fuel_cmd(req, lambda b: f.del_reading(str(b.get("source") or ""), str(b.get("id") or "")), "Ablesung gelöscht")

    @routes.get("/api/locks")
    async def locks_get(_):
        return web.json_response({"locks": ctrl.lock_view()})

    @routes.post("/api/locks")
    async def locks_set(req):
        try:
            b = await req.json()
        except Exception:  # noqa: BLE001
            b = {}
        name = str(b.get("unit") or "")
        until = ctrl.until_from_time(b["until"]) if b.get("until") else 0
        try:
            if not until and float(b.get("hours") or 0) > 0:
                until = time.time() + min(float(b["hours"]), 72) * 3600
        except (TypeError, ValueError):
            pass
        ok = ctrl.set_lock(name, bool(b.get("on")), until, "Von Hand")
        if not ok:
            return web.json_response({"ok": False, "error": "Speicher unbekannt"}, status=400)
        await ctrl.publish_entities()
        return web.json_response({"ok": True, "locks": ctrl.lock_view()})

    @routes.get("/api/charge")
    async def charge_get(_):
        return web.json_response(ctrl.charge_view())

    @routes.post("/api/charge/estimate")
    async def charge_estimate(req):
        try:
            body = await req.json()
        except Exception:  # noqa: BLE001
            body = {}
        return web.json_response({"estimate": ctrl.charge_estimate(body)})

    @routes.post("/api/charge/start")
    async def charge_start(req):
        try:
            body = await req.json()
        except Exception:  # noqa: BLE001
            body = {}
        job, err = await ctrl.charge_start(body, "Oberfläche")
        if not job:
            return web.json_response({"ok": False, "error": err}, status=400)
        return web.json_response({"ok": True, **ctrl.charge_view()})

    @routes.post("/api/charge/stop")
    async def charge_stop(_):
        did = await ctrl.charge_stop("Von Hand beendet", "manual")
        return web.json_response({"ok": True, "changed": did})

    @routes.get("/api/phases")
    async def phases_get(_):
        return web.json_response({"view": ctrl.phases_view, "config": store.cfg.get("phases")})

    @routes.get("/api/phases/discover")
    async def phases_discover(_):
        import phases
        return web.json_response({"sensors": phases.discover(ha.states or {})})

    @routes.post("/api/phases/reset")
    async def phases_reset(_):
        """Erkennung der Einspeise-Phase von vorn beginnen."""
        ctrl.feed_det.reset()
        return web.json_response({"ok": True})

    @routes.get("/api/report")
    async def report_get(_):
        """Wochenbericht als Vorschau (so, wie er gesendet würde)."""
        import automation
        title, text = automation.weekly_report(ctrl.stats.summary(7, store.cfg.get("prices")))
        return web.json_response({"title": title, "text": text, "weekly": bool((store.cfg.get("reports") or {}).get("weekly"))})

    @routes.get("/api/goals")
    async def goals_get(_):
        return web.json_response(goals.snapshot(store.cfg))

    @routes.post("/api/goals/preview")
    async def goals_preview(request):
        """Berechnete Einzelwerte für Reglerstände, ohne zu speichern."""
        body = await request.json()
        g = goals.clean(body)
        cfg = copy.deepcopy(store.cfg)
        goals.apply(cfg, g)
        return web.json_response({"goals": g, "derived": goals.derive(g), "table": goals.table(cfg)})

    @routes.post("/api/goals/set")
    async def goals_set(request):
        """Einzelne Regler setzen (z. B. aus der Suche: „Reserve auf 40 %“); die übrigen bleiben wie sie sind."""
        body = await request.json()
        g = dict(goals.effective(store.cfg))
        for k in ("reserve", "precision", "care"):
            if k in body:
                g[k] = body[k]
        g = goals.clean(g)
        await ctrl.set_goals(g, who=request.get("user") or str(body.get("who") or ""))
        return web.json_response({"ok": True, **goals.snapshot(store.cfg)})

    @routes.post("/api/goals/mode")
    async def goals_mode(request):
        body = await request.json()
        m = await ctrl.activate_mode(str(body.get("id") or ""), who=request.get("user") or str(body.get("who") or ""))
        if not m:
            return web.json_response({"ok": False, "error": "Unbekannter Modus"}, status=404)
        return web.json_response({"ok": True, "mode": m["id"], **goals.snapshot(store.cfg)})

    @routes.post("/api/goals/custom")
    async def goals_custom(request):
        body = await request.json()
        mid = await ctrl.save_custom_mode(body.get("name"), body.get("icon"), body.get("goals") or goals.effective(store.cfg))
        if not mid:
            return web.json_response({"ok": False, "error": "Name fehlt"}, status=400)
        return web.json_response({"ok": True, "id": mid, **goals.snapshot(store.cfg)})

    @routes.delete("/api/goals/custom/{mid}")
    async def goals_custom_del(request):
        await ctrl.delete_custom_mode(request.match_info["mid"])
        return web.json_response({"ok": True, **goals.snapshot(store.cfg)})

    @routes.get("/api/config")
    async def get_config(_):
        return web.json_response(store.cfg)

    @routes.post("/api/config")
    async def set_config(request):
        try:
            data = await request.json()
            await ctrl.save_config(data)
        except Exception as e:  # noqa: BLE001
            return web.json_response({"ok": False, "error": str(e)}, status=400)
        ctrl.event("info", "Einstellungen gespeichert")
        return web.json_response({"ok": True})

    @routes.post("/api/modules")
    async def set_modules(request):
        """Funktionen ein-/ausschalten: wirkt und speichert sofort (nur die Schalter, nichts sonst)."""
        try:
            b = await request.json()
            cur = copy.deepcopy(store.cfg)
            cur["modules"] = clean_modules({**(cur.get("modules") or {}), **(b if isinstance(b, dict) else {})})
            await ctrl.save_config(cur)
        except Exception as e:  # noqa: BLE001
            return web.json_response({"ok": False, "error": str(e)}, status=400)
        on = [k for k, v in store.cfg["modules"].items() if v]
        ctrl.event("info", f"Funktionen geändert ({len(on)} aktiv, {request.get('user') or 'Oberfläche'})")
        return web.json_response({"ok": True, "modules": store.cfg["modules"]})

    @routes.post("/api/kill")
    async def kill_api(_):
        did = await ctrl.kill("Von Hand gestoppt", "manual")
        return web.json_response({"ok": True, "stopped": ctrl.stopped, "changed": did})

    @routes.post("/api/resume")
    async def resume_api(_):
        did = ctrl.resume()
        return web.json_response({"ok": True, "stopped": ctrl.stopped, "changed": did})

    @routes.get("/api/watchdog")
    async def watchdog_api(_):
        return web.json_response(ctrl.watchdog)

    @routes.post("/api/watchdog/sync")
    async def watchdog_sync(_):
        return web.json_response(await ctrl.sync_watchdog())

    @routes.get("/api/device_sensors")
    async def device_sensors(request):
        return web.json_response(ha.device_sensors(request.query.get("entity", "")))

    @routes.get("/api/entity_options")
    async def entity_options(request):
        eid = request.query.get("entity", "")
        opts = ha.attr(eid, "options", []) if eid else []
        return web.json_response({"entity": eid, "state": ha.state(eid) if eid else None, "options": opts or []})

    @routes.get("/api/mqtt")
    async def mqtt_api(_):
        return web.json_response({**ctrl.mqtt.status, "enabled": store.cfg["mqtt"]["enabled"]})

    @routes.get("/api/card")
    async def card(_):
        return web.json_response({**ctrl.card, "slug": ctrl.addon_slug, "yaml": "type: custom:solasi-card\nentity: sensor.solasi"})

    @routes.get("/card.js")
    async def card_js(_):
        return web.Response(text=card_text(), content_type="text/javascript", charset="utf-8")

    @routes.get("/api/selfcheck")
    async def selfcheck_api(_):
        return web.json_response({**selfcheck.run(store.cfg, ha, ctrl), "curtail": ctrl.curtail})

    @routes.get("/api/meter_history")
    async def meter_history(request):
        eid = request.query.get("entity", "")
        known = [i.get("entity") for i in (store.cfg.get("meters") or {}).get("items", [])]
        if eid not in known:
            return web.json_response({"ok": False, "error": "Unbekannter Zähler"}, status=400)
        try:
            days = max(1, min(int(request.query.get("days", 30)), 120))
        except ValueError:
            days = 30
        end = datetime.now(timezone.utc)
        start = end - timedelta(days=days + 1)
        daily, source = {}, ""
        try:
            res = await ha.call({"type": "recorder/statistics_during_period", "start_time": start.isoformat(),
                                 "end_time": end.isoformat(), "statistic_ids": [eid], "period": "hour",
                                 "types": ["change"]}, timeout=40)
            daily = meterhist.daily_from_stats((res or {}).get(eid))
            source = "statistik"
        except Exception:  # noqa: BLE001
            daily = {}
        if not daily:
            try:
                raw = await ha.history([eid], start, end)
                daily = meterhist.daily_from_history(replay.parse_history(raw).get(eid))
                source = "verlauf"
            except Exception as e:  # noqa: BLE001
                return web.json_response({"ok": False, "error": f"Kein Verlauf verfügbar ({e})"}, status=502)
        st = ha.states.get(eid) or {}
        at = st.get("attributes") or {}
        return web.json_response({"ok": True, "entity": eid, "unit": at.get("unit_of_measurement") or "",
                                  "name": at.get("friendly_name") or eid, "source": source,
                                  "days": meterhist.fill(daily, days)})

    @routes.get("/api/dayline")
    async def dayline_api(request):
        import dayline as dl
        dates = ctrl.dayline.dates()
        date = request.query.get("date") or (dates[-1] if dates else now_local().strftime("%Y-%m-%d"))
        if not ctrl.dayline._valid(date):
            return web.json_response({"ok": False, "error": "Ungültiges Datum"}, status=400)
        day = ctrl.dayline.get(date)
        out = {"ok": True, "date": date, "step": dl.STEP, "first": dates[0] if dates else None, "last": dates[-1] if dates else None,
               "today": now_local().strftime("%Y-%m-%d"), "has": day is not None}
        if day is not None:
            out.update(day)
            out["sum"] = dl.summarize(day, store.cfg["soc"]["min"] + 1)
        return web.json_response(out)

    @routes.get("/api/meter_hourly")
    async def meter_hourly(request):
        eid = request.query.get("entity", "")
        items = (store.cfg.get("meters") or {}).get("items", [])
        item = next((i for i in items if i.get("entity") == eid), None)
        if item is None:
            return web.json_response({"ok": False, "error": "Unbekannter Zähler"}, status=400)
        date = request.query.get("date") or now_local().strftime("%Y-%m-%d")
        try:
            dt = datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            return web.json_response({"ok": False, "error": "Ungültiges Datum"}, status=400)
        back = max((now_local().replace(tzinfo=None) - dt).days, 0) + 9
        try:
            by_day, unit = await ctrl.water_hourly(eid, min(back, 120))
        except Exception as e:  # noqa: BLE001
            return web.json_response({"ok": False, "error": f"Kein Verlauf verfügbar ({e})"}, status=502)
        f = meterhist.LITERS.get(unit)
        k = f or 1.0
        hours = by_day.get(date) or [None] * 24
        conv = lambda a: [None if v is None else round(v * k, 3) for v in a]  # noqa: E731
        prev = []
        for i in range(1, 8):
            d = (dt - timedelta(days=i)).strftime("%Y-%m-%d")
            if d in by_day:
                prev.append(sum(v or 0 for v in by_day[d]) * k)
        try:
            thr = float(item.get("leak_lph") or 5)
        except (TypeError, ValueError):
            thr = 5.0
        nb = meterhist.night_base(hours)
        total = sum(v or 0 for v in hours) * k
        return web.json_response({
            "ok": True, "entity": eid, "name": item.get("name") or eid, "date": date, "liters": bool(f), "unit": "l" if f else unit,
            "hours": conv(hours), "total": round(total, 3), "avg7": round(sum(prev) / len(prev), 3) if prev else None,
            "night": None if nb is None else {"min": round(nb["min"] * k, 2), "avg": round(nb["avg"] * k, 2)},
            "leak_on": bool(item.get("leak")), "leak_lph": thr, "leak": bool(f and nb and nb["min"] * f > thr)})

    @routes.get("/api/stats")
    async def stats_api(request):
        try:
            days = max(1, min(int(request.query.get("days", 30)), 400))
        except ValueError:
            days = 30
        ctrl.stats.save()
        return web.json_response(ctrl.stats.summary(days, store.cfg["prices"]))

    @routes.get("/api/learn")
    async def learn_api(_):
        return web.json_response({**ctrl.learner.info(), "used": round(ctrl.base_load_effective()),
                                  "enabled": store.cfg["soc"]["learn_base_load"]})

    @routes.get("/api/notify/services")
    async def notify_services(_):
        try:
            services = await ha.get_services()
        except Exception:  # noqa: BLE001
            services = {}
        names = [f"notify.{s}" for s in services.get("notify", []) if s != "send_message"]
        return web.json_response(["persistent_notification"] + names)

    @routes.post("/api/notify/test")
    async def notify_test(_):
        if not store.cfg["notify"]["service"]:
            return web.json_response({"ok": False, "error": "Kein Ziel ausgewählt"}, status=400)
        ok = await ctrl.notifier.send("SOLASI Test", "Benachrichtigungen funktionieren. ☀️", "test")
        return web.json_response({"ok": ok})

    @routes.post("/api/replay")
    async def replay_api(request):
        try:
            body = await request.json()
            hours = max(1, min(int(body.get("hours", 24)), 72))
            overrides = body.get("overrides") or {}
            curtail = bool(body.get("curtail", False))
            cfg = store.cfg
            miss = replay.check_requirements(cfg)
            if miss:
                return web.json_response({"ok": False, "error": "Für den Replay fehlen: " + ", ".join(miss)}, status=400)
            cfg_alt = replay.apply_overrides(cfg, overrides) if overrides else None
            ids, units = replay.needed_entities(cfg)
            wanted = [e for e in (ids["grid"], ids["extra"], ids["house"]) if e]
            for u in units:
                wanted += [u[k] for k in ("soc", "rd", "rc", "pv", "power") if u[k]]
            end = datetime.now(timezone.utc)
            start = end - timedelta(hours=hours)
            raw = await ha.history(wanted, start, end)
            step = 10 if hours <= 24 else 20

            def work():
                data = replay.build_data(cfg, raw, start.timestamp(), end.timestamp(), step)
                return {"ok": True, "hours": replay.hours_label(data), "actual": replay.actual_metrics(data),
                        "current": replay.simulate(cfg, data, curtail=curtail),
                        "alt": replay.simulate(cfg_alt, data, curtail=curtail) if cfg_alt else None}

            return web.json_response(await asyncio.to_thread(work))
        except ValueError as e:
            return web.json_response({"ok": False, "error": str(e)}, status=400)
        except Exception as e:  # noqa: BLE001
            log.exception("Replay fehlgeschlagen")
            return web.json_response({"ok": False, "error": f"Replay fehlgeschlagen: {e}"}, status=500)

    @routes.get("/api/entities")
    async def entities(_):
        return web.json_response(ha.entities())

    app = web.Application(middlewares=[make_direct_middleware(accounts)] if direct else [guard],
                          client_max_size=26 * 1024 * 1024)
    app["direct"] = bool(direct)
    app.add_routes(routes)
    return app


async def fetch_slug():
    """Eigener Add-on-Name beim Supervisor, damit die Karte die Oberfläche öffnen kann."""
    import aiohttp
    if not TOKEN:
        return ""
    try:
        async with aiohttp.ClientSession(headers={"Authorization": f"Bearer {TOKEN}"}) as s:
            async with s.get(os.environ.get("SUPERVISOR_URL", "http://supervisor") + "/addons/self/info",
                             timeout=aiohttp.ClientTimeout(total=8)) as r:
                if r.status == 200:
                    return ((await r.json()).get("data") or {}).get("slug", "")
                log.warning("Add-on-Name: Supervisor antwortet mit Status %s", r.status)
    except Exception as e:  # noqa: BLE001
        log.warning("Add-on-Name nicht abrufbar: %s", e)
    return ""


async def slug_retry(ctrl):
    """Der Add-on-Name wird für „Antippen öffnet SOLASI“ gebraucht. Gelingt der Abruf beim Start nicht, wird er weiter versucht."""
    for wait in (15, 30, 60, 120, 300, 600, 600, 600):
        if ctrl.addon_slug:
            return
        await asyncio.sleep(wait)
        ctrl.addon_slug = await fetch_slug()
        if ctrl.addon_slug:
            ctrl.event("info", f"Add-on-Name gefunden ({ctrl.addon_slug}): „Antippen öffnet SOLASI“ in der Karte ist bereit")
            ctrl.wake.set()
            return
    ctrl.event("warn", "Add-on-Name nicht abrufbar: „Antippen öffnet SOLASI“ braucht den Pfad von Hand (Karte → Pfad zum Öffnen)")


async def main():
    store = ConfigStore(CONFIG_PATH)
    ctrl = Controller(None, store)
    ha = HA(HA_URL, TOKEN, on_entity_event=lambda eid: ctrl.on_entity_event(eid),
            api_url=HA_API_URL, on_connected=lambda: ctrl.post_connect())
    ctrl.ha = ha
    ctrl.addon_slug = await fetch_slug()
    asyncio.create_task(slug_retry(ctrl))
    target, created = install_card()
    full_url = f"{CARD_BASE_URL}?v={VERSION}"
    ctrl.card.update(installed=bool(target), target=target or "", url=full_url, base_url=CARD_BASE_URL,
                     restart_needed=created)
    if target:
        ctrl.event("info", f"Dashboard-Karte installiert ({target})")
        if created:
            ctrl.event("info", "Der Ordner www wurde neu angelegt: Home Assistant einmal neu starten, damit /local erreichbar ist")
    else:
        ctrl.event("info", "Dashboard-Karte konnte nicht automatisch installiert werden (siehe System → Dashboard-Karte)")
    accounts = acc.AccountStore(data_path("accounts.json"))
    runner = web.AppRunner(build_app(ctrl, store, ha, accounts))
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", PORT).start()
    log.info("Oberfläche läuft auf Port %d", PORT)
    # Eigener Port mit Anmeldung: im Container immer bereit, von außen nur erreichbar, wenn in den Add-on-Einstellungen ein Port vergeben wird
    runner2 = web.AppRunner(build_app(ctrl, store, ha, accounts, direct=True))
    await runner2.setup()
    await web.TCPSite(runner2, "0.0.0.0", DIRECT_PORT).start()
    log.info("Direkter Zugang (mit Anmeldung) auf Port %d", DIRECT_PORT)
    loop = asyncio.get_running_loop()
    stop = asyncio.Event()
    global STOP_EVENT
    STOP_EVENT = stop
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:  # pragma: no cover
            pass
    ctrl.mqtt.version = VERSION
    ctrl.card_version = VERSION
    ctrl.mqtt.start()
    tasks = [asyncio.create_task(ha.run()), asyncio.create_task(ctrl.run())]
    if os.environ.get("SOLASI_OVERLAY") == "1":
        tasks.append(asyncio.create_task(confirm_later()))
    try:
        await stop.wait()
        log.info("Beende SOLASI …")
        await ctrl.shutdown()          # Speicher freigeben, solange die Verbindung noch steht
    finally:
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        ctrl.stats.save()
        ctrl.learner.save()
        await ctrl.mqtt.stop()
        await ha.close()
        await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
    if RESTART["requested"]:
        raise SystemExit(RESTART_CODE)
