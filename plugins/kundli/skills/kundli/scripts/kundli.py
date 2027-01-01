#!/usr/bin/env python3
"""Vedic (sidereal, Lahiri) kundli calculator. No network or installs needed.

  kundli.py chart    --date 1990-08-15 --time 14:30 --tz Asia/Kolkata --lat 28.61 --lon 77.21 [--svg out.svg --charts all] [--on 2027-01-01]
  kundli.py chart    ... --html patrika.html --reading reading.txt --name "A. Sharma" --place Delhi --style north|south|both --lang en|hi
  kundli.py match    --boy "1990-08-15 14:30 Asia/Kolkata 28.61 77.21" --girl "1992-03-01 06:10 Asia/Kolkata 19.07 72.88"
  kundli.py panchang --date 2027-01-01 --tz Asia/Kolkata --lat 28.61 --lon 77.21
"""
import argparse, json, math, os, sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "vendor")]
import astronomy as A
import draw, jyotish as J, report

SIGNS = ["Mesha (Aries)", "Vrishabha (Taurus)", "Mithuna (Gemini)", "Karka (Cancer)", "Simha (Leo)",
         "Kanya (Virgo)", "Tula (Libra)", "Vrishchika (Scorpio)", "Dhanu (Sagittarius)",
         "Makara (Capricorn)", "Kumbha (Aquarius)", "Meena (Pisces)"]
LORDS = ["Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter"]
NAK = ["Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Ardra", "Punarvasu", "Pushya", "Ashlesha",
       "Magha", "Purva Phalguni", "Uttara Phalguni", "Hasta", "Chitra", "Swati", "Vishakha", "Anuradha", "Jyeshtha",
       "Mula", "Purva Ashadha", "Uttara Ashadha", "Shravana", "Dhanishta", "Shatabhisha", "Purva Bhadrapada",
       "Uttara Bhadrapada", "Revati"]
DASHA = [("Ketu", 7), ("Venus", 20), ("Sun", 6), ("Moon", 10), ("Mars", 7), ("Rahu", 18), ("Jupiter", 16), ("Saturn", 19), ("Mercury", 17)]
BODIES = {"Sun": A.Body.Sun, "Moon": A.Body.Moon, "Mars": A.Body.Mars, "Mercury": A.Body.Mercury,
          "Jupiter": A.Body.Jupiter, "Venus": A.Body.Venus, "Saturn": A.Body.Saturn}
EXALT = {"Sun": 0, "Moon": 1, "Mars": 9, "Mercury": 5, "Jupiter": 3, "Venus": 11, "Saturn": 6}
TITHI = ["Pratipada", "Dwitiya", "Tritiya", "Chaturthi", "Panchami", "Shashthi", "Saptami", "Ashtami", "Navami",
         "Dashami", "Ekadashi", "Dwadashi", "Trayodashi", "Chaturdashi"]
YOGA = ["Vishkambha", "Priti", "Ayushman", "Saubhagya", "Shobhana", "Atiganda", "Sukarma", "Dhriti", "Shula", "Ganda",
        "Vriddhi", "Dhruva", "Vyaghata", "Harshana", "Vajra", "Siddhi", "Vyatipata", "Variyana", "Parigha", "Shiva",
        "Siddha", "Sadhya", "Shubha", "Shukla", "Brahma", "Indra", "Vaidhriti"]
KARANA = ["Bava", "Balava", "Kaulava", "Taitila", "Garija", "Vanija", "Vishti (Bhadra)"]
VARA = ["Somvar (Monday)", "Mangalvar (Tuesday)", "Budhvar (Wednesday)", "Guruvar (Thursday)", "Shukravar (Friday)", "Shanivar (Saturday)", "Ravivar (Sunday)"]
NSPAN = 360 / 27


# ---------- astronomy ----------
def atime(dt):
    u = dt.astimezone(timezone.utc)
    return A.Time.Make(u.year, u.month, u.day, u.hour, u.minute, u.second + u.microsecond / 1e6)

def ayanamsa(t):
    """Lahiri (Chitrapaksha) ayanamsa, plus nutation in longitude since positions are of the true equinox."""
    T = t.tt / 36525
    mean = 23.857092 + (5028.796195 * T + 1.1054348 * T * T) / 3600
    om = math.radians(125.04452 - 1934.136261 * T)
    ls, lm = math.radians(280.4665 + 36000.7698 * T), math.radians(218.3165 + 481267.8813 * T)
    nut = (-17.20 * math.sin(om) - 1.32 * math.sin(2 * ls) - 0.23 * math.sin(2 * lm) + 0.21 * math.sin(2 * om)) / 3600
    return mean, nut

def sid(body, t):
    mean, nut = ayanamsa(t)
    if body in ("Rahu", "Ketu"):  # mean node
        T = t.tt / 36525
        return (125.0445479 - 1934.1362891 * T + 0.0020754 * T * T - mean + (180 if body == "Ketu" else 0)) % 360
    v = A.RotateVector(A.Rotation_EQJ_ECT(t), A.GeoVector(BODIES[body], t, True))
    return (math.degrees(math.atan2(v.y, v.x)) - mean - nut) % 360

def ascendant(t, lat, lon):
    pole = A.RotateVector(A.Rotation_EQD_ECT(t), A.Vector(0, 0, 1, t))
    e = math.acos(pole.z)
    r = math.radians((A.SiderealTime(t) * 15 + lon) % 360)
    asc = math.degrees(math.atan2(math.cos(r), -(math.sin(r) * math.cos(e) + math.tan(math.radians(lat)) * math.sin(e))))
    mean, nut = ayanamsa(t)
    return (asc - mean - nut) % 360


# ---------- helpers ----------
def local(date, time, tz):
    parts = time.split(":") + ["0"]
    z = ZoneInfo(tz)
    dt = datetime.strptime(date, "%Y-%m-%d").replace(hour=int(parts[0]), minute=int(parts[1]), second=int(parts[2]), tzinfo=z)
    back = dt.astimezone(timezone.utc).astimezone(z)
    if back.replace(tzinfo=None) != dt.replace(tzinfo=None):
        sys.exit(f"{date} {time} did not exist in {tz} (clocks jumped). Check the birth time.")
    if dt.utcoffset() != dt.replace(fold=1).utcoffset():
        print(f"WARNING: {date} {time} happened twice in {tz} (clocks went back); using the first.", file=sys.stderr)
    return dt

def adult(born, today=None):
    """Love and marriage readings are for adults only."""
    b, n = datetime.strptime(born, "%Y-%m-%d").date(), today or datetime.now().date()
    if n.year - b.year - ((n.month, n.day) < (b.month, b.day)) < 18:
        sys.exit("Love, marriage and compatibility readings are only for people aged 18 or over.")

def check_place(lat, lon):
    if not (-66 <= lat <= 66 and -180 <= lon <= 180):
        sys.exit("Latitude must be within +/-66 (the ascendant is unreliable near the poles) and longitude within +/-180.")

def dms(x):
    s = int(x * 3600 + 1e-6)
    return f"{s // 3600}°{s // 60 % 60:02d}'"

def nak(x):
    i = int(x / NSPAN)
    return i, int((x - i * NSPAN) / (NSPAN / 4)) + 1

VARGAS = {1: ("Rashi", "whole life"), 2: ("Hora", "wealth"), 3: ("Drekkana", "siblings, courage"),
          4: ("Chaturthamsa", "home, property"), 7: ("Saptamsa", "children"), 9: ("Navamsa", "marriage, dharma"),
          10: ("Dashamsa", "career"), 12: ("Dwadashamsa", "parents"), 16: ("Shodashamsa", "vehicles, comforts"),
          20: ("Vimshamsa", "spiritual practice"), 24: ("Chaturvimshamsa", "education"), 27: ("Bhamsa", "strengths, weaknesses"),
          30: ("Trimshamsa", "difficulties"), 40: ("Khavedamsa", "maternal line"), 45: ("Akshavedamsa", "paternal line"),
          60: ("Shashtiamsa", "overall, past karma")}

def varga(n, x):
    """Sign index (0 = Aries) of sidereal longitude x in divisional chart Dn, by the usual Parashara rules."""
    s, d = int(x / 30) % 12, x % 30
    p = min(int(d * n / 30), n - 1)
    even, kind = s % 2, s % 3  # kind: 0 movable, 1 fixed, 2 dual
    if n == 2: return 4 if p == even else 3
    if n == 30:
        parts = ((5, 1), (12, 5), (20, 11), (25, 9), (30, 7)) if even else ((5, 0), (10, 10), (18, 8), (25, 2), (30, 6))
        return next(sign for end, sign in parts if d < end)
    start = {1: s, 3: s, 4: s, 7: s + 6 * even, 9: s * 9, 10: s + 8 * even, 12: s, 16: (0, 4, 8)[kind], 20: (0, 8, 4)[kind],
             24: 3 if even else 4, 27: s * 27, 40: 6 * even, 45: (0, 4, 8)[kind], 60: s}[n]
    return (start + p * {3: 4, 4: 3}.get(n, 1)) % 12

def d9(x): return varga(9, x)
def d10(x): return varga(10, x)

def lagna_tolerance(t, lat, lon):
    """For each chart, how many minutes the birth time can be off (either way) before its lagna changes; 30 = 30 or more."""
    base, out = ascendant(t, lat, lon), {n: 30 for n in VARGAS}
    for m in range(30, 0, -1):
        for q in (-m, m):
            x = ascendant(t.AddDays(q / 1440), lat, lon)
            for n in VARGAS:
                if varga(n, x) != varga(n, base): out[n] = m - 1
    return out

def dignity(p, s):
    if p not in EXALT: return ""
    if s == EXALT[p]: return "exalted"
    if s == (EXALT[p] + 6) % 12: return "debilitated"
    return "own sign" if LORDS[s] == p else ""

def vimshottari(moon, birth):
    i, f = int(moon / NSPAN), moon % NSPAN / NSPAN
    yr = timedelta(days=365.25)
    start, out = birth - yr * (DASHA[i % 9][1] * f), []
    for k in range(9):
        lord, n = DASHA[(i + k) % 9]
        sub, s = [], start
        for j in range(9):
            l2, n2 = DASHA[(i + k + j) % 9]
            e = s + yr * (n * n2 / 120)
            if e > birth: sub.append({"lord": l2, "start": str(max(s, birth).date()), "end": str(e.date())})
            s = e
        out.append({"lord": lord, "start": str(max(start, birth).date()), "end": str((start + yr * n).date()), "antardasha": sub})
        start += yr * n
    return out

def positions(t, lat, lon):
    la = ascendant(t, lat, lon)
    ls = int(la / 30)
    rows = {"Lagna": {"lon": la}}
    for p in list(BODIES) + ["Rahu", "Ketu"]:
        rows[p] = {"lon": sid(p, t)}
    for p, r in rows.items():
        x = r["lon"]; s = int(x / 30); n, pada = nak(x)
        r.update(sign=SIGNS[s], sign_no=s + 1, degree=dms(x % 30), house=(s - ls) % 12 + 1, nakshatra=NAK[n], pada=pada,
                 navamsa=SIGNS[d9(x)], dashamsha=SIGNS[d10(x)], dignity=dignity(p, s))
        if p in BODIES and p not in ("Sun", "Moon"):
            d = (sid(p, t.AddDays(0.05)) - sid(p, t.AddDays(-0.05)) + 180) % 360 - 180
            r["retrograde"] = d < 0
    return rows

def manglik(rows):
    m = rows["Mars"]["sign_no"]
    hits = {k: (m - rows[k]["sign_no"]) % 12 + 1 for k in ("Lagna", "Moon")}
    return {"mars_house_from": hits, "from_lagna": hits["Lagna"] in (1, 2, 4, 7, 8, 12), "from_moon": hits["Moon"] in (1, 2, 4, 7, 8, 12),
            "rule": "Mars in 1, 2, 4, 7, 8 or 12; some traditions omit 1 or 2 and there are many cancellation rules"}


# ---------- commands ----------
def chart(a):
    check_place(a.lat, a.lon)
    b = local(a.date, a.time, a.tz)
    t = atime(b)
    rows = positions(t, a.lat, a.lon)
    now = local(a.on, "12:00", a.tz) if a.on else datetime.now(timezone.utc)
    dashas = vimshottari(rows["Moon"]["lon"], b)
    today = str(now.date())
    cur = next((m for m in dashas if m["start"] <= today < m["end"]), None)
    sub = next((s for s in cur["antardasha"] if s["start"] <= today < s["end"]), None) if cur else None
    tn = atime(now); tr = {}
    for p in list(BODIES) + ["Rahu", "Ketu"]:
        s = int(sid(p, tn) / 30)
        tr[p] = {"sign": SIGNS[s], "house_from_lagna": (s + 1 - rows["Lagna"]["sign_no"]) % 12 + 1, "house_from_moon": (s + 1 - rows["Moon"]["sign_no"]) % 12 + 1}
    sf = tr["Saturn"]["house_from_moon"]
    tol = lagna_tolerance(t, a.lat, a.lon)
    out = {"birth": b.isoformat(), "ayanamsa": "Lahiri " + dms(ayanamsa(t)[0]), "houses": "whole sign", "nodes": "mean",
           "positions": rows,
           "vargas": {f"D{n}": {"name": VARGAS[n][0], "about": VARGAS[n][1], "lagna_safe_if_time_off_by_min": tol[n],
                                "signs": {p: SIGNS[varga(n, r["lon"])].split()[0] for p, r in rows.items()}} for n in VARGAS},
           "manglik": manglik(rows), "as_of": today,
           "current_dasha": {"mahadasha": cur and {k: cur[k] for k in ("lord", "start", "end")}, "antardasha": sub},
           "sade_sati_now": {12: "first phase (12th from Moon)", 1: "peak phase (over Moon)", 2: "last phase (2nd from Moon)"}.get(sf, "no"),
           "transits": tr, "vimshottari": dashas}
    sg = {p: r["sign_no"] - 1 for p, r in rows.items()}
    idx = {n: {p: varga(n, r["lon"]) for p, r in rows.items()} for n in VARGAS}
    if cur and sub:  # pratyantardasha inside the current antardasha
        k = [d[0] for d in DASHA].index(sub["lord"]); yr = timedelta(days=365.25)
        full = yr * (dict(DASHA)[cur["lord"]] * dict(DASHA)[sub["lord"]] / 120)
        e0 = datetime.strptime(sub["end"], "%Y-%m-%d"); q = e0 - full
        for j in range(9):
            l, n = DASHA[(k + j) % 9]; q2 = q + full * (n / 120)
            if str(q.date()) <= today < str(q2.date()): out["current_dasha"]["pratyantardasha"] = {"lord": l, "start": str(q.date()), "end": str(q2.date())}
            q = q2
    out.update(combust=J.combust(rows), vargottama=[p for p in rows if sg[p] == idx[9][p]], yogas=J.yogas(rows, sg), houses_detail=J.aspects_on(sg),
               rules_houses=J.functional(sg), ashtakavarga=J.ashtakavarga(sg), vimshopaka=J.vimshopaka({p: rows[p]["lon"] for p in rows}, sg, varga),
               jaimini_karakas=J.karakas(rows), arudha_padas={f"A{i + 1}": SIGNS[x] for i, x in enumerate(J.arudhas(sg))},
               karakamsa=SIGNS[idx[9][J.karakas(rows)["Atmakaraka (self)"]]], yogini_dasha=J.yogini(rows["Moon"]["lon"], b, today))
    if a.svg:
        ids = list(VARGAS) if a.charts.lower() == "all" else [int(c.strip().upper().lstrip("D")) for c in a.charts.split(",")]
        if set(ids) - set(VARGAS): sys.exit("Charts available: " + ", ".join(f"D{n}" for n in VARGAS))
        retro = [p for p in rows if rows[p].get("retrograde")]
        st = ["north", "south"] if a.style == "both" else [a.style]
        items = [(f"D{n} {VARGAS[n][0]}", VARGAS[n][1] if len(st) == 1 else s + " style", draw.chart(idx[n], retro, s, a.lang == "hi", f"D{n}")) for n in ids for s in st]
        with open(a.svg, "w", encoding="utf-8") as f: f.write(draw.sheet(items))
        out["svg"] = a.svg
    if a.html:
        notes = open(a.reading, encoding="utf-8").read() if a.reading else ""
        page = report.build({**out, "_idx": idx}, rows, SIGNS, VARGAS, a.style, a.lang, a.name, a.place, notes, a.plain)
        with open(a.html, "w", encoding="utf-8") as f: f.write(page)
        out["html"] = a.html
    for r in rows.values(): r["lon"] = round(r["lon"], 4)
    return out

def panchang(a):
    check_place(a.lat, a.lon)
    z = ZoneInfo(a.tz); d0 = local(a.date, "00:00", a.tz)
    ob = A.Observer(a.lat, a.lon, 0)
    rise = A.SearchRiseSet(A.Body.Sun, ob, A.Direction.Rise, atime(d0), 1)
    sset = rise and A.SearchRiseSet(A.Body.Sun, ob, A.Direction.Set, rise, 1)
    if not sset: sys.exit("No sunrise or sunset there on that date.")
    loc = lambda t: t.Utc().replace(tzinfo=timezone.utc).astimezone(z)
    fmt = lambda t: loc(t).strftime("%d %b %H:%M")
    diff = lambda t: (sid("Moon", t) - sid("Sun", t)) % 360
    tot = lambda t: (sid("Moon", t) + sid("Sun", t)) % 360
    def item(f, span, name):
        x = f(rise); k = int(x / span); need = (k + 1) * span - x
        lo, hi = 0.0, 1.6
        for _ in range(40):
            m = (lo + hi) / 2
            if (f(rise.AddDays(m)) - x) % 360 < need: lo = m
            else: hi = m
        return {"at_sunrise": name(k), "until": fmt(rise.AddDays(hi)), "then": name((k + 1) % round(360 / span))}
    def tithi(k): return ("Shukla " if k < 15 else "Krishna ") + (TITHI[k % 15] if k % 15 < 14 else ("Purnima" if k < 15 else "Amavasya"))
    def karana(k): return "Kimstughna" if k == 0 else ["Shakuni", "Chatushpada", "Naga"][k - 57] if k > 56 else KARANA[(k - 1) % 7]
    rise2 = A.SearchRiseSet(A.Body.Sun, ob, A.Direction.Rise, sset, 1)
    if not rise2: sys.exit("No sunrise there on the next day.")
    wd = d0.weekday()
    return {"date": a.date, "vara": VARA[wd], "sunrise": fmt(rise), "sunset": fmt(sset),
            "tithi": item(diff, 12, tithi), "nakshatra": item(lambda t: sid("Moon", t), NSPAN, lambda k: NAK[k]),
            "yoga": item(tot, NSPAN, lambda k: YOGA[k]), "karana": item(diff, 6, karana),
            "moon_sign": SIGNS[int(sid("Moon", rise) / 30)], "sun_sign": SIGNS[int(sid("Sun", rise) / 30)],
            **J.day_periods(rise, sset, rise2, wd, fmt)}


# ---------- Ashtakoot matching ----------
YONI_N = ["Horse", "Elephant", "Sheep", "Serpent", "Dog", "Cat", "Rat", "Cow", "Buffalo", "Tiger", "Deer", "Monkey", "Mongoose", "Lion"]
YONI = [0, 1, 2, 3, 3, 4, 5, 2, 5, 6, 6, 7, 8, 9, 8, 9, 10, 10, 4, 11, 12, 11, 13, 0, 13, 7, 1]
YTAB = ["42232221013321", "24332222312320", "23421213312031", "33242111122202", "22124212210211", "22212402213321", "22111042222212",
        "12312224303221", "03312223412221", "11121120141121", "32220323214221", "33022322212432", "22301212222342", "10121121111224"]
GANA = "DMRMDMDDRRMMDRDRDRRMMDRRMMD"
GTAB = {"DD": 6, "DM": 6, "DR": 1, "MD": 5, "MM": 6, "MR": 0, "RD": 1, "RM": 0, "RR": 6}  # boy, girl
NADI = [0, 1, 2, 2, 1, 0]
VARNA = [3, 2, 1, 4] * 3
FR = J.FR
VTAB = {"CC": 2, "CM": 1, "CJ": 1, "CV": 0, "CK": 1, "MM": 2, "MJ": .5, "MV": 0, "MK": 1, "JJ": 2, "JV": 1, "JK": 1, "VV": 2, "VK": 0, "KK": 2}

def vashya(x):
    s = int(x / 30)
    if s == 8: return "M" if x % 30 < 15 else "C"
    if s == 9: return "C" if x % 30 < 15 else "J"
    return "CCMJVMMK..MJ"[s]

def rel(a, b):
    if a == b: return 1
    return 1 if b in FR[a][0].split() else -1 if b in FR[a][1].split() else 0

def match(a):
    def person(s):
        f = s.split()
        if len(f) != 5: sys.exit('Each person needs "YYYY-MM-DD HH:MM Timezone lat lon".')
        adult(f[0]); lat, lon = float(f[3]), float(f[4]); check_place(lat, lon)
        return positions(atime(local(f[0], f[1], f[2])), lat, lon)
    return koota(person(a.boy), person(a.girl))

def koota(B, G):
    bx, gx = B["Moon"]["lon"], G["Moon"]["lon"]
    bs, gs, bn, gn = int(bx / 30), int(gx / 30), nak(bx)[0], nak(gx)[0]
    vb, vg = vashya(bx), vashya(gx)
    tara = sum(0 if ((y - x) % 27 + 1) % 9 in (3, 5, 7) else 1.5 for x, y in ((bn, gn), (gn, bn)))
    r = tuple(sorted((rel(LORDS[bs], LORDS[gs]), rel(LORDS[gs], LORDS[bs]))))
    k = {"Varna": (int(VARNA[bs] >= VARNA[gs]), 1),
         "Vashya": (VTAB.get(vb + vg, VTAB.get(vg + vb)), 2),
         "Tara": (tara, 3),
         "Yoni": (int(YTAB[YONI[bn]][YONI[gn]]), 4),
         "Graha Maitri": ({(1, 1): 5, (0, 1): 4, (0, 0): 3, (-1, 1): 1, (-1, 0): .5, (-1, -1): 0}[r], 5),
         "Gana": (GTAB[GANA[bn] + GANA[gn]], 6),
         "Bhakoot": (0 if (gs - bs) % 12 in (1, 11, 4, 8, 5, 7) else 7, 7),
         "Nadi": (0 if NADI[bn % 6] == NADI[gn % 6] else 8, 8)}
    who = lambda R, n: {"moon_sign": R["Moon"]["sign"], "nakshatra": R["Moon"]["nakshatra"], "pada": R["Moon"]["pada"],
                        "yoni": YONI_N[YONI[n]], "gana": {"D": "Deva", "M": "Manushya", "R": "Rakshasa"}[GANA[n]],
                        "nadi": ["Adi", "Madhya", "Antya"][NADI[n % 6]], "manglik": manglik(R)}
    return {"boy": who(B, bn), "girl": who(G, gn), "koots": {n: {"score": s, "max": m} for n, (s, m) in k.items()},
            "total": sum(s for s, _ in k.values()), "out_of": 36,
            "note": "18+ is the traditional pass mark. Vashya and Gana tables, and dosha cancellations, differ between traditions."}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)
    for n in ("chart", "panchang"):
        q = sp.add_parser(n)
        q.add_argument("--date", required=True); q.add_argument("--tz", required=True)
        q.add_argument("--lat", type=float, required=True); q.add_argument("--lon", type=float, required=True)
        if n == "chart":
            q.add_argument("--time", required=True); q.add_argument("--svg"); q.add_argument("--charts", default="D1,D9", help="charts to draw: all, or a list such as D1,D7,D10")
            q.add_argument("--style", choices=["north", "south", "both"], default="both"); q.add_argument("--lang", choices=["en", "hi"], default="en")
            q.add_argument("--html", help="write the full janam patrika page"); q.add_argument("--reading", help="text file with the written reading to include (## for headings)")
            q.add_argument("--name", default=""); q.add_argument("--place", default=""); q.add_argument("--plain", action="store_true", help="leave out the Ganesha invocation"); q.add_argument("--on", help="date for dasha and transits; default today")
    q = sp.add_parser("match"); q.add_argument("--boy", required=True); q.add_argument("--girl", required=True)
    a = p.parse_args()
    print(json.dumps({"chart": chart, "panchang": panchang, "match": match}[a.cmd](a), ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
