"""Lücken im Tagesverlauf aus dem Verlauf von Home Assistant nachfüllen (5-Minuten-Felder)."""
import math

import drivers

STEP = 60        # Raster der Rohdaten in Sekunden; je 5 Felder werden gemittelt


def wanted(cfg):
    """Entitäten, die für die Rekonstruktion gebraucht werden."""
    ids = [cfg["grid"].get("entity"), cfg["surplus"].get("pv_x"), cfg["surplus"].get("house")]
    for u in cfg["units"]:
        if u.get("state") == "off":
            continue
        ids += [u.get(k) for k in ("soc", "real_dis", "real_chg", "pv", "power")]
    seen, out = set(), []
    for e in ids:
        if e and e not in seen:
            seen.add(e)
            out.append(e)
    return out


def _avg5(seq, n):
    out = []
    for k in range(n):
        v = [x for x in seq[k * 5:k * 5 + 5] if x is not None]
        out.append(sum(v) / len(v) if v else None)
    return out


def _cap(u):
    try:
        v = float(u.get("capacity_kwh"))
    except (TypeError, ValueError):
        return 5.0
    return v if v > 0 else 5.0


def rebuild(cfg, history, t0, t1):
    """history: {entity: [(ts, state)]} -> Liste von 5-Minuten-Feldern ab t0:
    [{pv, house, bat, chg, imp, soc}] (Werte None, wenn nicht ableitbar)."""
    import replay      # erst hier: replay importiert den Controller
    n_min = int((t1 - t0) // STEP)
    n = n_min // 5
    raw = replay.resample(history, t0, t0 + n_min * STEP, STEP)
    A = {e: _avg5(s, n) for e, s in raw.items()}

    def get(eid):
        return A.get(eid) if eid else None

    g = cfg["grid"]
    grid = get(g.get("entity"))
    sign = -1 if g.get("invert") else 1
    sp = cfg["surplus"]
    extra = get(sp.get("pv_x"))
    house_s = get(sp.get("house"))
    units = []
    for u in cfg["units"]:
        if u.get("state") == "off" or not (drivers.configured(u) or u.get("pv")):
            continue
        units.append(u)
    out = []
    for k in range(n):
        pv_t, pv_ok, pv_any = 0.0, True, False
        bat_t, bat_ok, bat_any = 0.0, True, False
        ac_t, ac_ok, ac_any = 0.0, True, False
        pass_t = 0.0
        soc_w, soc_c = 0.0, 0.0
        for u in units:
            pv = (get(u.get("pv")) or [None] * n)[k] if u.get("pv") else None
            if u.get("pv"):
                pv_any = True
                if pv is None:
                    pv_ok = False
                else:
                    pv_t += pv
            net = None
            if u.get("power"):
                v = (get(u["power"]) or [None] * n)[k]
                if v is not None:
                    net = v * (1 if u.get("power_sign", "discharge_positive") == "discharge_positive" else -1)
            elif u.get("real_dis") or u.get("real_chg"):
                d = (get(u["real_dis"]) or [None] * n)[k] if u.get("real_dis") else 0.0
                c = (get(u["real_chg"]) or [None] * n)[k] if u.get("real_chg") else 0.0
                if d is not None and c is not None:
                    net = d - c
            if drivers.configured(u):
                if net is None:
                    bat = ac = None
                elif drivers.basis(u) == "battery":
                    bat = net
                    ac = None if pv is None else pv + net
                else:
                    ac = net
                    bat = (ac - pv) if pv is not None else net
                bat_any = ac_any = True
                if bat is None:
                    bat_ok = False
                else:
                    bat_t += bat
                    pass_t += max(max(-bat, 0.0) - max(pv or 0.0, 0.0), 0.0)
                if ac is None:
                    ac_ok = False
                else:
                    ac_t += ac
            sv = (get(u.get("soc")) or [None] * n)[k] if u.get("soc") else None
            if sv is not None and sv >= 0:
                soc_w += sv * _cap(u)
                soc_c += _cap(u)
        ex = (extra[k] if extra and extra[k] is not None else 0.0)
        gr = None if not grid or grid[k] is None else grid[k] * sign
        pv = (pv_t + ex) if ((pv_any and pv_ok) or ex) else None
        if pv_any and not pv_ok and not ex:
            pv = None
        house = None
        if house_s and house_s[k] is not None:
            house = house_s[k]
        elif ac_any and ac_ok and gr is not None:
            house = max(gr + ac_t + ex, 0.0)
        if house is not None and cfg.get("flow", {}).get("passthrough", True) and pass_t >= 10:
            house = max(house - pass_t, 0.0)
        bat = bat_t if (bat_any and bat_ok) else None
        out.append({"pv": pv, "house": house,
                    "bat": None if bat is None else max(bat, 0.0), "chg": None if bat is None else max(-bat, 0.0),
                    "imp": None if gr is None else max(gr, 0.0),
                    "soc": (soc_w / soc_c) if soc_c else None})
    return [{k: (None if v is None or (isinstance(v, float) and not math.isfinite(v)) else v) for k, v in s.items()} for s in out]
