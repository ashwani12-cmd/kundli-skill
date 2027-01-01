#!/usr/bin/env python3
"""Western (tropical, Placidus) birth charts in the modern American style. No network or installs needed.

  western.py natal    --date 1990-08-15 --time 14:30 --tz America/New_York --lat 40.71 --lon -74.01 [--html chart.html --name A --place "New York" --reading reading.txt] [--svg wheel.svg] [--on 2027-01-01]
  western.py natal    --date 1990-08-15 --no-time --tz America/New_York --lat 40.71 --lon -74.01
  western.py synastry --a "1990-08-15 14:30 America/New_York 40.71 -74.01" --b "1992-03-01 06:10 America/Chicago 41.88 -87.63"
"""
import argparse, json, math, os, sys
from datetime import datetime, timezone
from html import escape as E
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kundli as K
A = K.A

SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
SG = [chr(0x2648 + i) + "\ufe0e" for i in range(12)]
BODY = {**K.BODIES, "Uranus": A.Body.Uranus, "Neptune": A.Body.Neptune, "Pluto": A.Body.Pluto}
ORDER = ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto", "North Node"]
PG = dict(zip(ORDER, [c + "\ufe0e" for c in "☉☽☿♀♂♃♄♅♆♇☊"]))
RULER = ["Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury", "Venus", "Pluto", "Jupiter", "Saturn", "Uranus", "Neptune"]  # modern
TRAD = ["Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter"]
EXALT = {"Sun": 0, "Moon": 1, "Mercury": 5, "Venus": 11, "Mars": 9, "Jupiter": 3, "Saturn": 6}
ASPECTS = [("conjunction", 0, 8), ("opposition", 180, 8), ("trine", 120, 7), ("square", 90, 7), ("sextile", 60, 5), ("quincunx", 150, 2.5)]
SPEED = {p: i for i, p in enumerate(["Moon", "Mercury", "Venus", "Sun", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto", "North Node"])}
diff = lambda a, b: (a - b + 180) % 360 - 180


def lon(p, t):
    """Apparent longitude in the tropical zodiac."""
    if p == "North Node":
        T = t.tt / 36525
        return (125.0445479 - 1934.1362891 * T + 0.0020754 * T * T + K.ayanamsa(t)[1]) % 360
    v = A.RotateVector(A.Rotation_EQJ_ECT(t), A.GeoVector(BODY[p], t, True))
    return math.degrees(math.atan2(v.y, v.x)) % 360

def houses(t, lat, lo):
    """Placidus cusps, 1st to 12th. Above about 66 degrees they don't exist, which check_place already refuses."""
    e = math.acos(A.RotateVector(A.Rotation_EQD_ECT(t), A.Vector(0, 0, 1, t)).z)
    ramc, ph = math.radians((A.SiderealTime(t) * 15 + lo) % 360), math.radians(lat)
    ecl = lambda ra: math.atan2(math.sin(ra), math.cos(ra) * math.cos(e))
    asc = math.atan2(math.cos(ramc), -(math.sin(ramc) * math.cos(e) + math.tan(ph) * math.sin(e)))
    def cusp(f, upper):
        ra = ramc + math.pi / 2 * f if upper else ramc + math.pi - math.pi / 2 * f
        for _ in range(60):
            x = math.tan(ph) * math.sin(ra) * math.tan(e)
            ad = math.asin(max(-1, min(1, x)))
            ra = ramc + f * (math.pi / 2 + ad) if upper else ramc + math.pi - f * (math.pi / 2 - ad)
        return ecl(ra)
    c = {1: asc, 10: ecl(ramc), 11: cusp(1 / 3, True), 12: cusp(2 / 3, True), 2: cusp(2 / 3, False), 3: cusp(1 / 3, False)}
    for h in (1, 2, 3, 10, 11, 12): c[(h + 5) % 12 + 1] = c[h] + math.pi
    return [math.degrees(c[h]) % 360 for h in range(1, 13)]

def house_of(x, cusps):
    return next(i + 1 for i in range(12) if (x - cusps[i]) % 360 < (cusps[(i + 1) % 12] - cusps[i]) % 360)

def pos(x):
    m = int(x * 60 + 1e-6); return f"{m // 60 % 30}°{m % 60:02d}' {SIGNS[m // 1800 % 12]}"

def bodies(t, cusps=None):
    out = {}
    for p in ORDER:
        x = lon(p, t); s = int(x / 30)
        r = {"lon": x, "position": pos(x), "sign": SIGNS[s]}
        if cusps: r["house"] = house_of(x, cusps)
        if p not in ("Sun", "Moon", "North Node"): r["retrograde"] = diff(lon(p, t.AddDays(.05)), lon(p, t.AddDays(-.05))) < 0
        d = "rulership" if p in (RULER[s], TRAD[s]) else "detriment" if p in (RULER[(s + 6) % 12], TRAD[(s + 6) % 12]) else ""
        if p in EXALT and not d: d = "exaltation" if EXALT[p] == s else "fall" if (EXALT[p] + 6) % 12 == s else ""
        if d: r["dignity"] = d
        out[p] = r
    return out

def aspects(xs, ys=None, scale=1.0, skip=()):
    """Aspects inside one chart (ys None) or between two. Sun and Moon get 2 degrees extra except for quincunx."""
    out, same = [], ys is None
    ys = xs if same else ys
    ks = list(xs)
    for i, a in enumerate(ks):
        for b in (ks[i + 1:] if same else ys):
            if same and {a, b} <= {"Ascendant", "Midheaven"}: continue
            d = abs(diff(xs[a], ys[b]))
            for n, ang, orb in ASPECTS:
                if n in skip: continue
                o = (orb + (2 if {a, b} & {"Sun", "Moon"} and ang != 150 else 0)) * scale
                if abs(d - ang) <= o: out.append({"a": a, "aspect": n, "b": b, "orb": round(abs(d - ang), 2)})
    return sorted(out, key=lambda r: r["orb"])

def patterns(asp, b):
    s = {}
    for r in asp: s.setdefault(r["aspect"], set()).add(frozenset((r["a"], r["b"])))
    has = lambda n, x, y: frozenset((x, y)) in s.get(n, ())
    ps, out = [p for p in ORDER if p != "North Node"], []
    for i, x in enumerate(ps):
        for j, y in enumerate(ps[i + 1:], i + 1):
            for z in ps[j + 1:]:
                if has("trine", x, y) and has("trine", y, z) and has("trine", x, z): out.append(f"Grand trine: {x}, {y}, {z}")
            if has("opposition", x, y):
                for z in ps:
                    if has("square", x, z) and has("square", y, z): out.append(f"T-square: {x} opposite {y}, both square {z}")
            if has("sextile", x, y):
                for z in ps:
                    if has("quincunx", x, z) and has("quincunx", y, z): out.append(f"Yod: {x} and {y} pointing to {z}")
    for g in SIGNS:
        m = [p for p in ps if b[p]["sign"] == g]
        if len(m) >= 3: out.append(f"Stellium in {g}: {', '.join(m)}")
    return out

def phase(t):
    x = (lon("Moon", t) - lon("Sun", t)) % 360
    return ["New Moon", "Waxing crescent", "First quarter", "Waxing gibbous", "Full Moon", "Waning gibbous", "Last quarter", "Waning crescent"][int((x + 22.5) / 45) % 8]


def natal(a):
    K.check_place(a.lat, a.lon)
    if not a.time and not a.no_time: sys.exit("Give --time HH:MM, or --no-time if it is unknown.")
    birth = K.local(a.date, "12:00" if a.no_time else a.time, a.tz); t = K.atime(birth)
    cusps = None if a.no_time else houses(t, a.lat, a.lon)
    b = bodies(t, cusps)
    pts = {p: r["lon"] for p, r in b.items()}
    if cusps: pts.update(Ascendant=cusps[0], Midheaven=cusps[9])
    asp = aspects(pts)
    if a.no_time: asp = [r for r in asp if "Moon" not in (r["a"], r["b"])]
    on = K.local(a.on, "12:00", a.tz) if a.on else datetime.now(timezone.utc)
    tn = K.atime(on)
    count = {k: 0 for k in ("Fire", "Earth", "Air", "Water", "Cardinal", "Fixed", "Mutable")}
    for p in ORDER[:10]:
        s = SIGNS.index(b[p]["sign"]); count[("Fire", "Earth", "Air", "Water")[s % 4]] += 1; count[("Cardinal", "Fixed", "Mutable")[s % 3]] += 1
    now = {p: lon(p, tn) for p in ORDER}
    tr = []
    for r in aspects(now, pts, .3, ("quincunx",)):  # tight orbs, slow planets first
        if r["a"] in ("Moon", "North Node") or (a.no_time and r["b"] == "Moon"): continue
        r1 = abs(abs(diff(lon(r["a"], tn.AddDays(1)), pts[r["b"]])) - dict((n, x) for n, x, _ in ASPECTS)[r["aspect"]])
        tr.append({"transiting": r["a"], "aspect": r["aspect"], "natal": r["b"], "orb": r["orb"], "applying": r1 < r["orb"],
                   **({"in_house": house_of(now[r["a"]], cusps)} if cusps else {})})
    tr.sort(key=lambda r: (-SPEED[r["transiting"]], r["orb"]))
    prog = t.AddDays((tn.ut - t.ut) / 365.2422)
    yr = on.year
    sr = None
    for y in (yr, yr - 1):
        bd = datetime(y, birth.month, min(birth.day, 28), tzinfo=timezone.utc)
        sr = A.SearchSunLongitude(b["Sun"]["lon"], K.atime(bd).AddDays(-4), 12)
        if sr and sr.ut <= tn.ut: break
    edges = [K.atime(K.local(a.date, h, a.tz)) for h in ("00:01", "23:59")] if a.no_time else None
    out = {"birth": birth.isoformat(), "system": "tropical zodiac, " + ("no houses (birth time unknown)" if a.no_time else "Placidus houses") + ", mean node",
           "big_three": {"sun": b["Sun"]["sign"], "moon": b["Moon"]["sign"], "rising": SIGNS[int(cusps[0] / 30)] if cusps else None},
           "bodies": {p: {k: v for k, v in r.items() if k != "lon"} for p, r in b.items()}}
    if edges:
        out["bodies"]["Moon"]["position"] = "about " + out["bodies"]["Moon"]["position"]
        out["birth"] = a.date + " (time unknown, noon used)"
        ms = [SIGNS[int(lon("Moon", x) / 30)] for x in edges]; ss = [SIGNS[int(lon("Sun", x) / 30)] for x in edges]
        out["moon_sign_certain"], out["sun_sign_certain"] = ms[0] == ms[1], ss[0] == ss[1]
        out["possible_moon_signs"] = sorted(set(ms))
    else:
        day = (b["Sun"]["lon"] - cusps[0]) % 360 > 180
        pf = (cusps[0] + (1 if day else -1) * (b["Moon"]["lon"] - b["Sun"]["lon"])) % 360
        r0 = RULER[int(cusps[0] / 30)]
        out.update(ascendant=pos(cusps[0]), midheaven=pos(cusps[9]), house_cusps={i + 1: pos(c) for i, c in enumerate(cusps)},
                   chart_ruler={"planet": r0, "in": b[r0]["position"], "house": b[r0]["house"]}, day_birth=day, part_of_fortune={"position": pos(pf), "house": house_of(pf, cusps)})
    out.update(moon_phase=phase(t), balance=count, aspects=asp, patterns=patterns(asp, b), as_of=str(on.date()), transits=tr,
               sky_now={p: pos(x) for p, x in now.items()}, retrograde_now=[p for p, r in bodies(tn).items() if r.get("retrograde")],
               progressed={"Sun": pos(lon("Sun", prog)), "Moon": pos(lon("Moon", prog)), "phase": phase(prog)},
               latest_solar_return=None if a.no_time else {"utc": str(sr)[:16], "ascendant_at_birthplace": pos(houses(sr, a.lat, a.lon)[0])})
    if a.svg or a.html:
        w = wheel(pts, b, cusps, asp)
        if a.svg: open(a.svg, "w", encoding="utf-8").write(w)
        if a.html:
            notes = open(a.reading, encoding="utf-8").read() if a.reading else ""
            open(a.html, "w", encoding="utf-8").write(page(out, w, a.name, a.place, notes))
    return out


def synastry(a):
    def person(s):
        f = s.split()
        if len(f) != 5: sys.exit('Each person needs "YYYY-MM-DD HH:MM Timezone lat lon".')
        K.adult(f[0]); la, lo = float(f[3]), float(f[4]); K.check_place(la, lo)
        t = K.atime(K.local(f[0], f[1], f[2])); c = houses(t, la, lo); b = bodies(t, c)
        return b, c, {**{p: r["lon"] for p, r in b.items()}, "Ascendant": c[0], "Midheaven": c[9]}
    (ab, ac, ap), (bb, bc, bp) = person(a.a), person(a.b)
    mid = {p: (ap[p] + diff(bp[p], ap[p]) / 2) % 360 for p in ORDER[:10]}
    view = lambda b, c: {"sun": b["Sun"]["sign"], "moon": b["Moon"]["sign"], "rising": SIGNS[int(c[0] / 30)], "venus": b["Venus"]["sign"], "mars": b["Mars"]["sign"]}
    return {"a": view(ab, ac), "b": view(bb, bc), "aspects_a_to_b": aspects(ap, bp, .75, ("quincunx",)),
            "a_planets_in_b_houses": {p: house_of(ap[p], bc) for p in ORDER[:10]}, "b_planets_in_a_houses": {p: house_of(bp[p], ac) for p in ORDER[:10]},
            "composite": {p: pos(x) for p, x in mid.items()},
            "note": "Western synastry has no standard score. Read the closest aspects, especially those of Sun, Moon, Venus, Mars, Saturn and the Ascendant."}


COL = {"trine": "#2b6cb0", "sextile": "#2b6cb0", "square": "#c0392b", "opposition": "#c0392b", "conjunction": "#b7791f", "quincunx": "#8a94a6"}
ELEM = ["#fbe3dc", "#e3eddc", "#fbf3d3", "#dbe9f4"]
CSS_W = (".r{fill:none;stroke:#1f2d4d;stroke-width:1.4}.h{stroke:#9aa5b8;stroke-width:1}.ax{stroke:#1f2d4d;stroke-width:2.4}.sg{font-size:23px;fill:#1f2d4d}.pl{font-size:25px;fill:#14203a}"
         ".dg{font-size:11.5px;fill:#47536b}.hn{font-size:12.5px;fill:#6b778d}.al{font-size:14px;font-weight:700;fill:#1f2d4d}.w text{text-anchor:middle;dominant-baseline:central;font-family:'Segoe UI Symbol','Apple Symbols','Noto Sans Symbols','Noto Sans Symbols 2',sans-serif;font-variant-emoji:text}")

def wheel(pts, b, cusps, asp):
    """Ascendant on the left, signs running anticlockwise. Without a birth time 0 Aries is on the left."""
    base = cusps[0] if cusps else 0
    def xy(x, r):
        t = math.radians(180 + x - base); return f"{300 + r * math.cos(t):.1f}", f"{300 - r * math.sin(t):.1f}"
    def line(x, r1, r2, cls, extra=""):
        (x1, y1), (x2, y2) = xy(x, r1), xy(x, r2); return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" class="{cls}"{extra}/>'
    def text(x, r, s, cls): X, Y = xy(x, r); return f'<text x="{X}" y="{Y}" class="{cls}">{s}</text>'
    R, Q, I = 270, 228, 128
    o = ['<svg class="w" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600" role="img" aria-label="Birth chart wheel"><style>' + CSS_W + '</style><rect width="600" height="600" fill="#fff"/>']
    for s in range(12):
        (x1, y1), (x2, y2), (x3, y3), (x4, y4) = xy(s * 30, R), xy(s * 30 + 30, R), xy(s * 30 + 30, Q), xy(s * 30, Q)
        o.append(f'<path d="M{x1} {y1}A{R} {R} 0 0 0 {x2} {y2}L{x3} {y3}A{Q} {Q} 0 0 1 {x4} {y4}Z" fill="{ELEM[s % 4]}" stroke="#1f2d4d" stroke-width="1"/>')
        o.append(text(s * 30 + 15, (R + Q) / 2, SG[s], "sg"))
    o += [line(d, Q, Q - (7 if d % 10 == 0 else 4), "h") for d in range(0, 360, 5)]
    o.append(f'<circle cx="300" cy="300" r="{I}" class="r"/>')
    if cusps:
        for i, c in enumerate(cusps):
            o.append(line(c, Q, I, "ax" if i % 3 == 0 else "h"))
            o.append(text(c + ((cusps[(i + 1) % 12] - c) % 360) / 2, I + 12, i + 1, "hn"))
        for x, n in ((cusps[0], "AC"), (cusps[9], "MC"), (cusps[6], "DC"), (cusps[3], "IC")): o.append(text(x, R + 16, n, "al"))
    for r in asp:
        if r["b"] in b and r["a"] in b and r["aspect"] != "conjunction" and "North Node" not in (r["a"], r["b"]):
            (x1, y1), (x2, y2) = xy(pts[r["a"]], I), xy(pts[r["b"]], I)
            dash = ' stroke-dasharray="4 4"' if r["aspect"] in ("quincunx", "sextile") else ""
            o.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{COL[r["aspect"]]}" stroke-width="{1.8 if r["orb"] < 3 else .9}"{dash}/>')
    at = {p: pts[p] for p in sorted(b, key=lambda p: pts[p])}; ks = list(at)  # push crowded glyphs apart
    for _ in range(300):
        moved = False
        for i, p in enumerate(ks):
            q = ks[(i + 1) % len(ks)]; g = diff(at[q], at[p])
            if g < 9: at[p] -= (9 - g) / 2 + .01; at[q] += (9 - g) / 2 + .01; moved = True
        if not moved: break
    for p in ks:
        o.append(line(pts[p], Q, Q - 10, "ax"))
        o.append(text(at[p], 199, PG[p], "pl")); o.append(text(at[p], 173, f"{int(pts[p] % 30)}°{'℞' if b[p].get('retrograde') else ''}", "dg"))
    return "".join(o) + "</svg>"

CSS_P = """*{box-sizing:border-box}body{margin:0;background:#e8ecf2;color:#1b2538;font:16px/1.6 "Avenir Next",Avenir,"Segoe UI",system-ui,sans-serif}
main{max-width:920px;margin:0 auto;background:#fff;padding:36px clamp(16px,5vw,52px) 48px}h1{font-size:clamp(32px,7vw,48px);line-height:1.15;margin:0 0 6px;color:#1f2d4d}.sub{color:#56627a}
.b3{display:grid;grid-template-columns:repeat(3,1fr);border-top:3px solid #1f2d4d;border-bottom:1px solid #c6cedb;margin:26px 0}.b3 div{padding:14px 10px 14px 0}.b3 span{display:block;color:#56627a;font-size:14px}.b3 b{font-size:clamp(18px,4.6vw,26px);color:#1f2d4d}
.w{display:block;width:100%;max-width:640px;height:auto;margin:0 auto}h2{font-size:25px;color:#1f2d4d;margin:40px 0 10px;line-height:1.25}h3{margin:20px 0 2px;font-size:18px;color:#1f2d4d}
.tb{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:15px}th{text-align:left;color:#56627a;font-weight:600;border-bottom:2px solid #1f2d4d;padding:6px 12px 6px 0}td{border-bottom:1px solid #dfe4ec;padding:7px 12px 7px 0;white-space:nowrap}
ul{padding-left:20px}.key{text-align:center;color:#56627a;font-size:14px}.key i{display:inline-block;width:22px;height:3px;vertical-align:middle;margin:0 5px 0 14px}footer{margin-top:40px;border-top:1px solid #c6cedb;padding-top:12px;font-size:14px;color:#56627a}
@media print{body{background:#fff}main{padding:0;max-width:none}h2{break-after:avoid}tr,.w{break-inside:avoid}}"""

def page(c, w, name, place, notes):
    tb = lambda h, rows: '<div class="tb"><table><tr>' + "".join(f"<th>{x}</th>" for x in h) + "</tr>" + "".join("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for r in rows) + "</table></div>"
    b3, hs = c["big_three"], "ascendant" in c
    when = c["birth"] if "unknown" in c["birth"] else c["birth"][:10] + ", " + c["birth"][11:16] + " (UTC" + c["birth"][-6:] + ")"
    moon = b3["moon"] if hs or c["moon_sign_certain"] else " or ".join(c["possible_moon_signs"])
    o = [f'<h1>{E(name) + ": birth chart" if name else "Birth chart"}</h1><div class="sub">{when}{", " + E(place) if place else ""}</div>',
         f'<div class="b3"><div><span>Sun</span><b>{b3["sun"]}</b></div><div><span>Moon</span><b>{moon}</b></div><div><span>Rising</span><b>{b3["rising"] or "Unknown"}</b></div></div>', w,
         '<p class="key"><i style="background:#2b6cb0"></i>flowing<i style="background:#c0392b"></i>tense<i style="background:#8a94a6"></i>adjusting</p>']
    if notes:
        o.append("<h2>Reading</h2>")
        for para in notes.replace("\r", "").split("\n\n"):
            for ln in (para.strip().split("\n", 1) if para.strip().startswith("## ") else [para.strip()]):
                if ln: o.append(f"<h3>{E(ln[3:])}</h3>" if ln.startswith("## ") else f"<p>{E(ln)}</p>")
    o.append("<h2>Planets</h2>" + tb(["Planet", "Position"] + (["House"] if hs else []) + ["Notes"],
        [[f"{PG[p]} {p}", r["position"]] + ([r["house"]] if hs else []) + [", ".join(x for x in (r.get("dignity"), "retrograde" if r.get("retrograde") else "") if x)] for p, r in c["bodies"].items()]))
    if hs: o.append("<h2>Houses</h2>" + tb(["House", "Starts at"], [[("1 (Ascendant)" if h == 1 else "10 (Midheaven)" if h == 10 else h), x] for h, x in c["house_cusps"].items()]))
    bl = c["balance"]; o.append("<h2>Elements and modes</h2>" + tb(list(bl), [list(bl.values())]))
    if c["patterns"]: o.append("<h2>Patterns</h2><ul>" + "".join(f"<li>{x}</li>" for x in c["patterns"]) + "</ul>")
    o.append("<h2>Aspects</h2>" + tb(["Between", "Aspect", "Orb"], [[f'{r["a"]} and {r["b"]}', r["aspect"], f'{r["orb"]:.1f}°'] for r in c["aspects"]]))
    o.append(f'<h2>Transits on {c["as_of"]}</h2>' + (tb(["Transiting", "Aspect", "To your", "Orb"], [[r["transiting"], r["aspect"], r["natal"], f'{r["orb"]:.1f}° {"applying" if r["applying"] else "separating"}'] for r in c["transits"]]) if c["transits"] else "<p>No close transits.</p>"))
    o.append(f'<footer>{c["system"][0].upper() + c["system"][1:]}. Astrology is a tradition for reflection, not a scientifically proven way to predict events, and not medical, legal or financial advice.</footer>')
    return f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{E(name) + " - " if name else ""}Birth chart</title><style>{CSS_P}</style></head><body><main>{"".join(o)}</main></body></html>'


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)
    q = sp.add_parser("natal")
    for n in ("--date", "--tz"): q.add_argument(n, required=True)
    for n in ("--lat", "--lon"): q.add_argument(n, type=float, required=True)
    for n in ("--time", "--on", "--svg", "--html", "--reading"): q.add_argument(n)
    q.add_argument("--no-time", action="store_true"); q.add_argument("--name", default=""); q.add_argument("--place", default="")
    q = sp.add_parser("synastry"); q.add_argument("--a", required=True); q.add_argument("--b", required=True)
    a = p.parse_args()
    print(json.dumps({"natal": natal, "synastry": synastry}[a.cmd](a), ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
