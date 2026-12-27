import copy, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
from controller import DEFAULT_CONFIG, decide, surplus_value

def mk_cfg(**ctrl):
    cfg = copy.deepcopy(DEFAULT_CONFIG)
    cfg["control"]["total_max_dis"] = 2000
    cfg["control"].update(ctrl)
    return cfg

def mk_unit(cfg, i, soc, setv=0.0, has=True, real=0.0):
    return {"cfg": cfg["units"][i], "k": f"U{i}", "has": has, "soc": soc, "set": setv,
            "real": real, "dir": "discharge", "num_state": "0", "mode": None}

def mk_snap(cfg, grid, units, meter_ok=True, slots=None, **kw):
    s = {"meter_ok": meter_ok, "grid_w": grid, "units": units,
         "slots": slots or [{"ent_state": None, "num_v": None, "pwr_w": None}] * 3,
         "out_w": 0.0, "has_out": False, "pv_w": 0.0, "has_pv": False, "extra_pv": 0.0,
         "house_w": None, "custom_w": None}
    s.update(kw)
    return s

def run(grid, socs, sets=(0, 0), cfg=None, **kw):
    cfg = cfg or mk_cfg()
    units = [mk_unit(cfg, i, soc, sets[i]) for i, soc in enumerate(socs)]
    d = decide(cfg, mk_snap(cfg, grid, units, **kw))
    return cfg, units, d

def test_bezug_split_nach_soc():
    _, u, d = run(400, (80, 40))
    assert d["want_dis"] and d["t_target"] == 390
    assert [x["p"] for x in u] == [280, 110]          # identisch mit dem Blueprint-Test

def test_sequential_zweites_geraet_erst_bei_bedarf():
    cfg = mk_cfg(split="sequential"); cfg["units"][0]["max_dis"] = 300
    _, u, d = run(400, (80, 40), cfg=cfg)
    assert u[0]["p"] == 300 and u[1]["p"] == 90

def test_einspeisung_laedt():
    _, u, d = run(-500, (80, 40))
    assert d["want_chg"] and d["t_target"] == -500
    assert u[0]["p"] < 0 and u[1]["p"] < 0 and u[1]["p"] < u[0]["p"]   # leereres Gerät lädt mehr
    assert abs(sum(x["p"] for x in u) + 500) <= 10

def test_unter_schwelle_nichts():
    _, u, d = run(60, (80, 40))
    assert d["t_target"] == 0 and all(x["p"] == 0 for x in u)

def test_hysterese_laufendes_geraet_bleibt_unter_einschaltschwelle():
    # läuft bereits (set 100), Bilanz 100+60=160 >= 80 (Ausschalt-Schwelle) -> weiter regeln
    _, u, d = run(60, (80, 40), sets=(100, 0))
    assert d["want_dis"]

def test_beide_leer():
    _, u, d = run(400, (10, 12))
    assert not d["want_dis"] and d["eco_active"] and all(x["p"] == 0 for x in u)

def test_eco_begrenzt_gesamt():
    _, u, d = run(400, (30, 30))
    assert d["eco_active"] and d["t_target"] == 150
    assert sum(x["p"] for x in u) <= 160

def test_eco_ausschaltbar():
    cfg = mk_cfg(); cfg["features"]["eco"] = False
    _, u, d = run(400, (30, 30), cfg=cfg)
    assert not d["eco_active"] and d["t_target"] == 390

def test_voll_erzwingt_abregelung():
    _, u, d = run(0, (100, 100))
    assert all(x["force"] and x["p"] == 0 for x in u)

def test_voll_abregelung_ausschaltbar():
    cfg = mk_cfg(); cfg["features"]["strict_zero"] = False
    _, u, d = run(0, (100, 100), cfg=cfg)
    assert not any(x["force"] for x in u)

def test_ac_laden_ausschaltbar():
    cfg = mk_cfg(); cfg["features"]["ac_charge"] = False
    _, u, d = run(-500, (50, 50), cfg=cfg)
    assert not d["want_chg"] and all(x["p"] == 0 for x in u)

def test_zaehlerausfall_setzt_null():
    _, u, d = run(400, (80, 40), meter_ok=False)
    assert all(x["p"] == 0 for x in u)

def test_ein_geraet_genuegt():
    cfg = mk_cfg()
    units = [mk_unit(cfg, 0, 70)]
    d = decide(cfg, mk_snap(cfg, 300, units))
    assert units[0]["p"] == 290

def test_aufgenommene_leistung_zaehlt_zur_bilanz():
    # Geräte liefern schon 200+100, Netz zeigt 300 -> Hausbedarf 600
    _, u, d = run(300, (80, 40), sets=(200, 100))
    assert d["net_balance"] == 600 and d["t_target"] == 590

def test_schwellen_ausschaltbar():
    cfg = mk_cfg(); cfg["features"]["thresholds"] = False
    _, u, d = run(30, (80, 40), cfg=cfg)
    assert d["want_dis"] and d["t_target"] == 20

def test_entladesperre_wallbox():
    cfg = mk_cfg()
    cfg["surplus"]["enabled"] = True
    cfg["surplus"]["slots"][0].update(ent="switch.wb", block=True, pmax=1400)
    slots = [{"ent_state": "on", "num_v": None, "pwr_w": None}] + [{"ent_state": None, "num_v": None, "pwr_w": None}] * 2
    units = [mk_unit(cfg, 0, 80), mk_unit(cfg, 1, 80)]
    d = decide(cfg, mk_snap(cfg, 1700, units, slots=slots))   # Haus 300 + Wallbox 1400
    assert d["blocked_w"] == 1400 and d["net_dis"] == 300
    assert d["t_target"] == 290                                # nur das Haus, nicht die Wallbox
    d2 = decide(cfg, mk_snap(cfg, 1700, [mk_unit(cfg,0,80), mk_unit(cfg,1,80)],
                             slots=[{"ent_state": "off", "num_v": None, "pwr_w": None}] * 3))
    assert d2["blocked_w"] == 0 and d2["t_target"] == 1600   # ohne Sperre: Geräte-Limit 2 x 800 W

def test_sperre_wirkt_nicht_auf_laden():
    cfg = mk_cfg(); cfg["surplus"]["enabled"] = True
    cfg["surplus"]["slots"][0].update(ent="switch.wb", block=True, pmax=1400)
    slots = [{"ent_state": "on", "num_v": None, "pwr_w": None}] + [{"ent_state": None, "num_v": None, "pwr_w": None}] * 2
    d = decide(cfg, mk_snap(cfg, -300, [mk_unit(cfg, 0, 50), mk_unit(cfg, 1, 50)], slots=slots))
    assert d["net_balance"] == -300 and d["want_chg"] and d["t_target"] == -300

def test_ueberschuss_pv_modus():
    cfg = mk_cfg(); cfg["surplus"]["source"] = "pv"
    snap = mk_snap(cfg, -100, [], pv_w=3000, has_pv=True, out_w=1100, has_out=True)
    assert surplus_value(cfg, snap) == 2000      # Haus 1000 W, PV 3000 W

def test_ueberschuss_rueckfall_auf_netz():
    cfg = mk_cfg(); cfg["surplus"]["source"] = "pv"
    snap = mk_snap(cfg, -400, [])
    assert surplus_value(cfg, snap) == 400

def test_ueberschuss_eigener_sensor():
    cfg = mk_cfg(); cfg["surplus"]["source"] = "custom"
    assert surplus_value(cfg, mk_snap(cfg, 0, [], custom_w=450.0)) == 450.0

def test_entitaetsmaximum_begrenzt_und_rest_geht_ans_andere_geraet():
    # Speicher A darf laut Entität nur 800 W, obwohl max_dis 1250 eingestellt ist: der Rest muss von B kommen
    cfg = mk_cfg(); cfg["units"][0]["max_dis"] = 1250; cfg["units"][1]["max_dis"] = 800
    units = [mk_unit(cfg, 0, 80), mk_unit(cfg, 1, 80)]
    units[0]["nmax_dis"] = 800
    d = decide(cfg, mk_snap(cfg, 2000, units))
    assert units[0]["p"] == 800 and units[1]["p"] == 800


def test_soc_nach_kapazitaet_gewichtet():
    cfg = mk_cfg()
    units = [mk_unit(cfg, 0, 14), mk_unit(cfg, 1, 55)]
    units[0]["cap"], units[1]["cap"] = 5.0, 10.0
    d = decide(cfg, mk_snap(cfg, 0, units))
    assert abs(d["avg_soc"] - (0.14 * 5 + 0.55 * 10) / 15 * 100) < 0.01
    assert abs(d["kwh"] - 6.2) < 0.01 and d["cap_kwh"] == 15


def test_beobachteter_speicher_wird_nicht_gesteuert_und_nicht_gezaehlt():
    cfg = mk_cfg()
    units = [mk_unit(cfg, 0, 80, setv=0), mk_unit(cfg, 1, 100, setv=800)]
    units[1]["obs"] = True
    d = decide(cfg, mk_snap(cfg, 300, units))
    assert units[1]["p"] == 0 and units[1]["dcap"] == 0      # nichts für den beobachteten Speicher
    assert d["net_balance"] == 300                             # seine 800 W zählen nicht als eigener Sollwert
    assert units[0]["p"] > 0


# ---- Entladegrenze / Ladeobergrenze des Speichers, gesperrte Speicher ----
def _lim(cfg, i, soc, setv=0.0, lim_dis=None, lim_chg=None, locked=False):
    u = mk_unit(cfg, i, soc, setv)
    u.update({"lim_dis": lim_dis, "lim_chg": lim_chg, "locked": locked})
    return u


def test_entladegrenze_hebt_mindest_soc_an():
    cfg = mk_cfg(); cfg["soc"]["min"] = 5
    a, b = _lim(cfg, 0, 10, lim_dis=10), _lim(cfg, 1, 40, lim_dis=10)
    d = decide(cfg, mk_snap(cfg, 400, [a, b]))
    assert a["min"] == 10 and not a["elig_dis"]               # 10 % < 10 + Hysterese 5, bei 10 % gibt der Speicher nichts ab
    assert a["p"] == 0 and b["p"] > 0                          # der andere Speicher übernimmt alles


def test_entladegrenze_laufender_speicher_bleibt_ueber_grenze():
    cfg = mk_cfg(); cfg["soc"]["min"] = 5
    a = _lim(cfg, 0, 11, setv=100, lim_dis=10)
    decide(cfg, mk_snap(cfg, 300, [a, _lim(cfg, 1, 50, lim_dis=10)]))
    assert a["elig_dis"]                                       # läuft schon und liegt über der Grenze


def test_entladegrenze_ohne_entitaet_wie_bisher():
    cfg = mk_cfg(); cfg["soc"]["min"] = 5
    a = _lim(cfg, 0, 8)
    decide(cfg, mk_snap(cfg, 400, [a, _lim(cfg, 1, 40)]))
    assert a["min"] == 5


def test_eigener_mindest_soc_gilt_wenn_hoeher():
    cfg = mk_cfg(); cfg["soc"]["min"] = 20
    a = _lim(cfg, 0, 22, lim_dis=10)
    decide(cfg, mk_snap(cfg, 400, [a, _lim(cfg, 1, 50)]))
    assert a["min"] == 20


def test_ladeobergrenze_gilt_als_voll():
    cfg = mk_cfg()
    a, b = _lim(cfg, 0, 90, lim_chg=90), _lim(cfg, 1, 50, lim_chg=90)
    decide(cfg, mk_snap(cfg, -500, [a, b]))
    assert a["max"] == 90 and a["full"] and not a["elig_chg"]
    assert a["p"] == 0 and b["p"] < 0


def test_gesperrter_speicher_bekommt_keinen_anteil():
    cfg = mk_cfg()
    a, b = _lim(cfg, 0, 60, setv=300, locked=True), _lim(cfg, 1, 60)
    d = decide(cfg, mk_snap(cfg, 400, [a, b]))
    assert a["dcap"] == 0 and a["p"] == 0 and b["p"] > 0


# ---- Überschuss in anderen Speicher umladen, Notstromreserve ----
def test_voller_speicher_wird_nicht_abgeregelt_wenn_anderer_laden_kann():
    _, u, d = run(-400, (100, 40))
    assert not u[0]["force"]                       # HÜTTE voll, DACH nimmt den Überschuss auf
    assert u[1]["p"] < 0                           # DACH lädt per AC


def test_umladen_nur_wenn_der_andere_laden_kann():
    _, u, d = run(0, (100, 100))
    assert all(x["force"] for x in u)              # beide voll: wie bisher abregeln
    cfg = mk_cfg(); cfg["features"]["ac_charge"] = False
    _, u, d = run(-400, (100, 40), cfg=cfg)
    assert u[0]["force"]                           # ohne AC-Laden kann niemand aufnehmen
    cfg = mk_cfg(); cfg["features"]["cross_charge"] = False
    _, u, d = run(-400, (100, 40), cfg=cfg)
    assert u[0]["force"]                           # Funktion abgeschaltet


def test_umladen_beruecksichtigt_beobachtete_und_gesperrte_speicher():
    cfg = mk_cfg()
    a, b = mk_unit(cfg, 0, 100), mk_unit(cfg, 1, 40)
    for x in (a, b):
        x.update({"lim_dis": None, "lim_chg": None, "locked": False})
    b["obs"] = True                                # DACH wird von jemand anderem geregelt: nimmt nichts von SOLASI an
    decide(cfg, mk_snap(cfg, -400, [a, b]))
    assert a["force"]


def test_notstromreserve_hebt_mindest_soc_an():
    cfg = mk_cfg(); cfg["soc"]["min"] = 15
    a, b = _lim(cfg, 0, 22), _lim(cfg, 1, 50)
    a["lim_res"] = 25
    decide(cfg, mk_snap(cfg, 400, [a, b]))
    assert a["min"] == 25 and not a["elig_dis"]    # unter der Notstromreserve gibt der Speicher nichts ab
    assert b["min"] == 15


def test_umladen_auch_in_umgekehrter_richtung():
    _, u, d = run(-500, (40, 100))                 # DACH voll mit Überschuss, HÜTTE kann laden (eigene Solarleistung lädt zuerst, DC)
    assert not u[1]["force"] and u[0]["p"] < 0


def test_drei_speicher_nacheinander_und_nach_soc():
    from controller import default_unit
    cfg = mk_cfg(split="sequential")
    cfg["units"].append(default_unit("Dritter"))
    for u in cfg["units"]:
        u["max_dis"] = 300
    _, u, d = run(700, (50, 30, 90), sets=(0, 0, 0), cfg=cfg)
    assert u[2]["p"] == 300 and u[0]["p"] == 300 and u[1]["p"] > 0 and abs(u[0]["p"] + u[1]["p"] + u[2]["p"] - d["t_target"]) <= 10      # vollster zuerst, dann der nächste
    cfg2 = mk_cfg(split="soc"); cfg2["units"].append(default_unit("Dritter"))
    _, u2, _ = run(300, (50, 30, 90), sets=(0, 0, 0), cfg=cfg2)
    assert len(u2) == 3 and u2[2]["p"] > u2[0]["p"] > u2[1]["p"] >= 0


def _pv_units(cfg, socs, pvs, sets):
    us = [mk_unit(cfg, i, soc, sets[i]) for i, soc in enumerate(socs)]
    for u, pv in zip(us, pvs):
        u["pv"] = pv
    return us


def test_solar_vorrang_vollster_deckt_haus_leerer_laedt():
    # Screenshot-Fall: HÜTTE 22 % (580 W Solar), DACH 82 % (1630 W Solar), Haus 629 W, Netz ~0
    cfg = mk_cfg(); cfg["units"][0]["max_dis"] = 800; cfg["units"][1]["max_dis"] = 800
    us = _pv_units(cfg, (22, 82), (580, 1630), (120, 510))
    d = decide(cfg, mk_snap(cfg, 1, us, has_pv=True, pv_w=2210))
    assert us[0]["p"] == 0 and 600 <= us[1]["p"] <= 640
    cfg["features"]["solar_first"] = False                      # aus: anteilig wie bisher
    us = _pv_units(cfg, (22, 82), (580, 1630), (120, 510))
    decide(cfg, mk_snap(cfg, 1, us, has_pv=True, pv_w=2210))
    assert us[0]["p"] > 0


def test_solar_vorrang_reicht_nicht_dann_naechster_und_batterie():
    cfg = mk_cfg(); cfg["units"][0]["max_dis"] = 800; cfg["units"][1]["max_dis"] = 800
    us = _pv_units(cfg, (30, 80), (150, 200), (0, 0))
    decide(cfg, mk_snap(cfg, 600, us, has_pv=True, pv_w=350))
    assert us[1]["p"] >= 190 and us[0]["p"] >= 140             # beide geben ihr Solar, der Rest kommt aus den Batterien
    assert 560 <= sum(x["p"] for x in us) <= 600


def test_solar_vorrang_nachts_wie_vorher():
    cfg = mk_cfg()
    a = [mk_unit(cfg, i, soc) for i, soc in enumerate((80, 40))]
    decide(cfg, mk_snap(cfg, 400, a))
    assert [x["p"] for x in a] == [280, 110]


def _u(cfg, i, soc, setv, pv, real=0.0, **kw):
    u = mk_unit(cfg, i, soc, setv, real=real)
    u["pv"] = pv
    u.update(kw)
    return u


def test_leer_zustand_bleibt_bis_wiedereinstieg():
    cfg = mk_cfg(); cfg["soc"].update(min=5, hyst=3, restart=5)
    # an der Grenze: leer, nur Solar
    u = [_u(cfg, 0, 5, 0, 100), _u(cfg, 1, 40, 0, 0)]
    d = decide(cfg, mk_snap(cfg, 300, u))
    assert u[0]["empty"] and not u[0]["elig_dis"] and u[0]["dcap"] == u[0]["pvcap"] == 90 and d["empty"] == ["U0"]
    # kurz darüber, aber vorher leer: bleibt leer (kein Pendeln um die Grenze)
    u = [_u(cfg, 0, 6, 0, 100, was_empty=True), _u(cfg, 1, 40, 0, 0)]
    decide(cfg, mk_snap(cfg, 300, u))
    assert u[0]["empty"] and not u[0]["elig_dis"]
    u = [_u(cfg, 0, 9, 0, 100, was_empty=True), _u(cfg, 1, 40, 0, 0)]
    decide(cfg, mk_snap(cfg, 300, u))
    assert u[0]["empty"]
    # Wiedereinstieg bei Grenze + 5
    u = [_u(cfg, 0, 10, 0, 100, was_empty=True), _u(cfg, 1, 40, 0, 0)]
    decide(cfg, mk_snap(cfg, 300, u))
    assert not u[0]["empty"] and u[0]["elig_dis"]


def test_solar_limit_sinkt_nicht_schrittweise():
    cfg = mk_cfg(); cfg["soc"].update(min=5, hyst=3, restart=5)
    # Speicher drosselt den Solareingang auf die Abgabe: gemessen 440 W, Höchstwert der letzten Minute 600 W
    u = [_u(cfg, 0, 5, 450, 440, real=450, pv_peak=600), _u(cfg, 1, 40, 0, 0)]
    decide(cfg, mk_snap(cfg, 300, u))
    assert u[0]["pvcap"] == 590
    # ohne Höchstwert und ohne nachgewiesene Abgabe sinkt das Limit wie bisher mit der Messung
    u = [_u(cfg, 0, 5, 0, 440), _u(cfg, 1, 40, 0, 0)]
    decide(cfg, mk_snap(cfg, 300, u))
    assert u[0]["pvcap"] == 430


def test_nachgewiesene_abgabe_haelt_limit():
    cfg = mk_cfg(); cfg["soc"].update(min=5, hyst=3, restart=5)
    u = [_u(cfg, 0, 5, 520, 400, real=520), _u(cfg, 1, 40, 0, 0)]
    decide(cfg, mk_snap(cfg, 300, u))
    assert u[0]["pvcap"] == 560                      # gibt nachweislich 520 W ab, +40 W zum Weitertasten
    u = [_u(cfg, 0, 5, 520, 400, real=300), _u(cfg, 1, 40, 0, 0)]
    decide(cfg, mk_snap(cfg, 300, u))
    assert u[0]["pvcap"] == 390                      # Gerät liefert weniger als gesetzt: nur Messwert zählt, kein Tasten


def test_controller_merkt_hoechstwert_und_leer(tmp_path):
    import time
    from controller import Controller
    c = Controller.__new__(Controller)
    from types import SimpleNamespace
    c.store = SimpleNamespace(cfg=mk_cfg())
    c._pvh, c._empty, c._nobatt, c._lagsince = {}, {"U0": True}, {}, {}
    u = [{"k": "U0", "pv": 400.0}]
    c._track_units(u)
    assert u[0]["pv_peak"] == 400.0 and u[0]["was_empty"] is True
    u = [{"k": "U0", "pv": 300.0}]
    c._track_units(u)
    assert u[0]["pv_peak"] == 400.0
    c._pvh["U0"] = [(time.monotonic() - 120, 900.0)]
    u = [{"k": "U0", "pv": 300.0}]
    c._track_units(u)
    assert u[0]["pv_peak"] == 300.0                  # alter Höchstwert ist verfallen


def test_leer_erkannt_am_verhalten():
    import time
    from types import SimpleNamespace
    from controller import Controller
    cfg = mk_cfg(); cfg["soc"].update(min=5, hyst=3, restart=5)
    c = Controller.__new__(Controller)
    c.store = SimpleNamespace(cfg=cfg)
    c._pvh, c._empty, c._nobatt, c._lagsince = {}, {}, {}, {}
    def unit(soc=6, st=680, pv=360, bat=0):
        u = _u(cfg, 0, soc, st, pv, real=pv); u["bat"] = bat; return u
    u = [unit()]
    c._track_units(u)
    assert not u[0]["no_batt"]                              # erst beobachten
    c._nobatt["U0"] = time.monotonic() - 25                 # seit 25 s: fordert 680 W, liefert nur Solar
    u = [unit()]
    c._track_units(u)
    assert u[0]["no_batt"]
    d = decide(cfg, mk_snap(cfg, 300, u + [_u(cfg, 1, 40, 0, 0)]))
    assert u[0]["empty"] and not u[0]["elig_dis"] and d["empty"] == ["U0"]
    # Batterie gibt wieder ab: Zustand wird verworfen
    u = [unit(bat=200)]
    c._track_units(u)
    assert not u[0]["no_batt"] and "U0" not in c._nobatt
    # weit über der Grenze: kein Leer-Zustand
    c._nobatt["U0"] = time.monotonic() - 25
    u = [unit(soc=40)]
    c._track_units(u)
    assert not u[0]["no_batt"]


def test_traeger_speicher_zaehlt_mit_messwert():
    import time
    from types import SimpleNamespace
    from controller import Controller
    cfg = mk_cfg()
    c = Controller.__new__(Controller)
    c.store = SimpleNamespace(cfg=cfg)
    c._pvh, c._empty, c._nobatt, c._lagsince = {}, {}, {}, {}
    def snap_units(set0, ac0):
        u0 = mk_unit(cfg, 0, 60, set0); u0["ac"] = ac0; u0["pv"] = None
        u1 = mk_unit(cfg, 1, 60, 0.0); u1["ac"] = 0.0; u1["pv"] = None
        return [u0, u1]
    # Sollwert 986, gemessene Abgabe 0: erst abwarten (kurze Abweichung ist normal)
    u = snap_units(986, 0.0)
    c._track_units(u)
    assert not u[0]["lag"]
    d = decide(cfg, mk_snap(cfg, 629, u))
    assert d["net_balance"] == 629 + 986                       # wie bisher
    # Abweichung besteht seit 10 s: träge, es zählt die Messung
    c._lagsince["U0"] = time.monotonic() - 10
    u = snap_units(986, 0.0)
    c._track_units(u)
    assert u[0]["lag"]
    d = decide(cfg, mk_snap(cfg, 629, u))
    assert d["net_balance"] == 629                              # kein Hochschaukeln mehr
    # Gerät hat aufgeholt: wieder der Sollwert
    u = snap_units(986, 960.0)
    c._track_units(u)
    assert not u[0]["lag"] and "U0" not in c._lagsince
    # ohne Messwert bleibt es beim Sollwert
    c._lagsince["U0"] = time.monotonic() - 10
    u = snap_units(986, None)
    c._track_units(u)
    assert not u[0]["lag"]
