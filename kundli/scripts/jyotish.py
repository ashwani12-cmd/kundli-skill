"""Classical layers on top of the positions: aspects, yogas, Ashtakavarga, Jaimini, strength, Yogini dasha, day periods."""
from datetime import timedelta

P7 = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"]
LORDS = ["Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter"]
EXALT = {"Sun": 0, "Moon": 1, "Mars": 9, "Mercury": 5, "Jupiter": 3, "Venus": 11, "Saturn": 6}
FR = {"Sun": ("Moon Mars Jupiter", "Venus Saturn"), "Moon": ("Sun Mercury", ""), "Mars": ("Sun Moon Jupiter", "Mercury"),
      "Mercury": ("Sun Venus", "Moon"), "Jupiter": ("Sun Moon Mars", "Mercury Venus"), "Venus": ("Mercury Saturn", "Sun Moon"),
      "Saturn": ("Mercury Venus", "Sun Moon Mars")}
ASPECTS = {"Mars": (4, 7, 8), "Jupiter": (5, 7, 9), "Saturn": (3, 7, 10)}
COMBUST = {"Moon": (12, 12), "Mars": (17, 17), "Mercury": (14, 12), "Jupiter": (11, 11), "Venus": (10, 8), "Saturn": (15, 15)}

# Benefic places for each planet's Bhinnashtakavarga, counted from Sun, Moon, Mars, Mercury, Jupiter, Venus, Saturn, Lagna.
BAV = {
    "Sun": "1,2,4,7,8,9,10,11|3,6,10,11|1,2,4,7,8,9,10,11|3,5,6,9,10,11,12|5,6,9,11|6,7,12|1,2,4,7,8,9,10,11|3,4,6,10,11,12",
    "Moon": "3,6,7,8,10,11|1,3,6,7,10,11|2,3,5,6,9,10,11|1,3,4,5,7,8,10,11|1,4,7,8,10,11,12|3,4,5,7,9,10,11|3,5,6,11|3,6,10,11",
    "Mars": "3,5,6,10,11|3,6,11|1,2,4,7,8,10,11|3,5,6,11|6,10,11,12|6,8,11,12|1,4,7,8,9,10,11|1,3,6,10,11",
    "Mercury": "5,6,9,11,12|2,4,6,8,10,11|1,2,4,7,8,9,10,11|1,3,5,6,9,10,11,12|6,8,11,12|1,2,3,4,5,8,9,11|1,2,4,7,8,9,10,11|1,2,4,6,8,10,11",
    "Jupiter": "1,2,3,4,7,8,9,10,11|2,5,7,9,11|1,2,4,7,8,10,11|1,2,4,5,6,9,10,11|1,2,3,4,7,8,10,11|2,5,6,9,10,11|3,5,6,12|1,2,4,5,6,7,9,10,11",
    "Venus": "8,11,12|1,2,3,4,5,8,9,11,12|3,5,6,9,11,12|3,5,6,9,11|5,8,9,10,11|1,2,3,4,5,8,9,10,11|3,4,5,8,9,10,11|1,2,3,4,5,8,9,11",
    "Saturn": "1,2,4,7,8,10,11|3,6,11|3,5,6,10,11,12|6,8,9,10,11,12|5,6,11,12|6,11,12|3,5,6,11|1,3,4,6,10,11"}
VIMSHOPAKA = {1: 3.5, 2: 1, 3: 1, 4: .5, 7: .5, 9: 3, 10: .5, 12: .5, 16: 2, 20: .5, 24: .5, 27: .5, 30: 1, 40: .5, 45: .5, 60: 4}
YOGINI = [("Mangala", "Moon", 1), ("Pingala", "Sun", 2), ("Dhanya", "Jupiter", 3), ("Bhramari", "Mars", 4),
          ("Bhadrika", "Mercury", 5), ("Ulka", "Saturn", 6), ("Siddha", "Venus", 7), ("Sankata", "Rahu", 8)]


def ashtakavarga(sg):
    """Points per sign (Aries first). sg maps planet or Lagna to sign index."""
    bav = {}
    for p, spec in BAV.items():
        row = [0] * 12
        for ref, places in zip(P7 + ["Lagna"], spec.split("|")):
            for h in places.split(","):
                row[(sg[ref] + int(h) - 1) % 12] += 1
        bav[p] = row
    return {"bhinna": bav, "sarva": [sum(r[i] for r in bav.values()) for i in range(12)]}

def relation(a, b, sg):
    """Compound (panchadha) relation of planet a towards b: 2 great friend ... -2 great enemy."""
    nat = 1 if b in FR[a][0].split() else -1 if b in FR[a][1].split() else 0
    return nat + (1 if (sg[b] - sg[a]) % 12 + 1 in (2, 3, 4, 10, 11, 12) else -1)

def vimshopaka(lons, sg, varga):
    """Strength out of 20 over the 16 divisional charts."""
    out = {}
    for p in P7:
        t = 0
        for n, w in VIMSHOPAKA.items():
            s = varga(n, lons[p]); l = LORDS[s]
            t += w * (20 if l == p or EXALT[p] == s else {2: 18, 1: 15, 0: 10, -1: 7, -2: 5}[relation(p, l, sg)])
        out[p] = round(t / 20, 1)
    return out

def combust(rows):
    out = []
    for p, orb in COMBUST.items():
        d = abs((rows[p]["lon"] - rows["Sun"]["lon"] + 180) % 360 - 180)
        if d < orb[1 if rows[p].get("retrograde") else 0]: out.append(p)
    return out

def karakas(rows):
    names = ["Atmakaraka (self)", "Amatyakaraka (career)", "Bhratrukaraka (siblings)", "Matrukaraka (mother)",
             "Putrakaraka (children)", "Gnatikaraka (rivals, relatives)", "Darakaraka (spouse)"]
    return dict(zip(names, sorted(P7, key=lambda p: -(rows[p]["lon"] % 30))))

def arudhas(sg):
    """Pada of each house: as far from the lord as the lord is from the house; 1st or 7th results move to the 10th from there."""
    out = []
    for h in range(12):
        s = (sg["Lagna"] + h) % 12
        a = (2 * sg[LORDS[s]] - s) % 12
        out.append((a + 9) % 12 if (a - s) % 12 in (0, 6) else a)
    return out

def yogini(moon, birth, today):
    span = 360 / 27
    i, f = (int(moon / span) + 3) % 8, moon % span / span
    yr = timedelta(days=365.25)
    s, out = birth - yr * (YOGINI[i][2] * f), []
    while len(out) < 24:
        n, l, y = YOGINI[i]; e = s + yr * y
        out.append({"yogini": n, "lord": l, "start": str(max(s, birth).date()), "end": str(e.date())})
        s, i = e, (i + 1) % 8
    return {"current": next((d for d in out if d["start"] <= today < d["end"]), None), "periods": out}

def aspects_on(sg):
    """For each house: which planets sit there and which aspect it (classical full aspects; nodes not given any)."""
    out = {}
    for h in range(12):
        s = (sg["Lagna"] + h) % 12
        out[h + 1] = {"sits": [p for p in P7 + ["Rahu", "Ketu"] if sg[p] == s],
                      "aspected_by": [p for p in P7 if (s - sg[p]) % 12 + 1 in ASPECTS.get(p, (7,))],
                      "lord": LORDS[s], "lord_in_house": (sg[LORDS[s]] - sg["Lagna"]) % 12 + 1}
    return out

def yogas(rows, sg):
    L, found = sg["Lagna"], []
    add = lambda n, why, kind="good": found.append({"yoga": n, "because": why, "kind": kind})
    hs = lambda p: (sg[p] - L) % 12 + 1
    fr = lambda p, q: (sg[p] - sg[q]) % 12 + 1          # house of p counted from q
    lord = lambda h: LORDS[(L + h - 1) % 12]
    strong = lambda p: LORDS[sg[p]] == p or EXALT[p] == sg[p]
    asp = lambda a, b: (sg[b] - sg[a]) % 12 + 1 in ASPECTS.get(a, (7,))
    def link(a, b):
        if sg[a] == sg[b]: return "are together"
        if LORDS[sg[a]] == b and LORDS[sg[b]] == a: return "exchange signs"
        if asp(a, b) and asp(b, a): return "aspect each other"
    for p, n in {"Mars": "Ruchaka", "Mercury": "Bhadra", "Jupiter": "Hamsa", "Venus": "Malavya", "Saturn": "Shasha"}.items():
        if hs(p) in (1, 4, 7, 10) and strong(p): add(n + " (Mahapurusha)", f"{p} is in its own or exaltation sign in house {hs(p)}")
    if fr("Jupiter", "Moon") in (1, 4, 7, 10): add("Gajakesari", f"Jupiter is {fr('Jupiter', 'Moon')} from the Moon")
    if sg["Sun"] == sg["Mercury"]: add("Budha-Aditya", "Sun and Mercury are together (common, as they are never far apart)")
    if sg["Moon"] == sg["Mars"]: add("Chandra-Mangala", "Moon and Mars are together")
    near = {h: [p for p in P7 if p not in ("Sun", "Moon") and fr(p, "Moon") == h] for h in (2, 12)}
    if near[2] and near[12]: add("Durudhara", f"planets on both sides of the Moon: {', '.join(near[2] + near[12])}")
    elif near[2]: add("Sunapha", f"{', '.join(near[2])} 2nd from the Moon")
    elif near[12]: add("Anapha", f"{', '.join(near[12])} 12th from the Moon")
    else:
        c = [p for p in P7 if p != "Moon" and (hs(p) in (1, 4, 7, 10) or fr(p, "Moon") in (1, 4, 7, 10))]
        add("Kemadruma" + (" (cancelled)" if c else ""), "no planet 2nd or 12th from the Moon" + (f", but {', '.join(c)} in an angle cancels it" if c else ""), "mixed" if c else "hard")
    ns = {h: [p for p in P7 if p not in ("Sun", "Moon") and fr(p, "Sun") == h] for h in (2, 12)}
    if ns[2] and ns[12]: add("Ubhayachari", f"planets on both sides of the Sun: {', '.join(ns[2] + ns[12])}")
    elif ns[2]: add("Vesi", f"{', '.join(ns[2])} 2nd from the Sun")
    elif ns[12]: add("Vosi", f"{', '.join(ns[12])} 12th from the Sun")
    if all(fr(p, "Moon") in (6, 7, 8) for p in ("Mercury", "Jupiter", "Venus")): add("Adhi", "Mercury, Jupiter and Venus are all 6th to 8th from the Moon")
    for p in ("Jupiter", "Venus", "Mercury"):
        if hs(p) == 10: add("Amala", f"{p}, a natural benefic, is in the 10th house")
    for h1, h2 in ((1, 5), (1, 9), (4, 5), (4, 9), (7, 5), (7, 9), (10, 5), (10, 9), (1, 4), (1, 7), (1, 10)):
        a, b = lord(h1), lord(h2)
        if a != b and link(a, b):
            add("Dharma-Karmadhipati Raja" if (h1, h2) == (10, 9) else "Raja", f"lords of houses {h1} and {h2} ({a}, {b}) {link(a, b)}")
    for p in P7:
        own = [h for h in range(1, 13) if lord(h) == p]
        if set(own) & {4, 7, 10} and set(own) & {5, 9}: add("Yogakaraka", f"{p} rules houses {own[0]} and {own[1]}")
    for h1, h2 in ((2, 11), (2, 5), (2, 9), (11, 5), (11, 9), (1, 2), (1, 11)):
        a, b = lord(h1), lord(h2)
        if a != b and link(a, b): add("Dhana", f"lords of houses {h1} and {h2} ({a}, {b}) {link(a, b)}")
    for h, n in {6: "Harsha", 8: "Sarala", 12: "Vimala"}.items():
        if hs(lord(h)) in (6, 8, 12): add(n + " (Viparita Raja)", f"lord of house {h} ({lord(h)}) is in house {hs(lord(h))}", "mixed")
    for i, a in enumerate(P7):
        for b in P7[i + 1:]:
            if LORDS[sg[a]] == b and LORDS[sg[b]] == a: add("Parivartana", f"{a} and {b} are in each other's signs")
    for p in P7:
        if sg[p] == (EXALT[p] + 6) % 12:
            saviours = {LORDS[sg[p]], LORDS[EXALT[p]]} - {p}
            ok = [q for q in sorted(saviours) if hs(q) in (1, 4, 7, 10) or fr(q, "Moon") in (1, 4, 7, 10)]
            add("Neecha Bhanga" if ok else "Debilitated planet", f"{p} is debilitated" + (f", eased by {', '.join(ok)} in an angle" if ok else ""), "mixed" if ok else "hard")
    arc = [(rows[p]["lon"] - rows["Rahu"]["lon"]) % 360 < 180 for p in P7]
    if all(arc) or not any(arc): add("Kaal Sarp", "all seven planets are on one side of the Rahu-Ketu line (a later idea, not in the main classical texts)", "mixed")
    return found

def functional(sg):
    L = sg["Lagna"]; out = {}
    for p in P7:
        h = [i + 1 for i in range(12) if LORDS[(L + i) % 12] == p]
        out[p] = h
    return out

def day_periods(rise, sset, rise2, wd, fmt):
    """wd: Monday = 0. Times are astronomy Time objects."""
    sun0 = (wd + 1) % 7
    d, n = (sset.ut - rise.ut) / 8, (rise2.ut - sset.ut) / 8
    DAY = ["Udveg", "Char", "Labh", "Amrit", "Kaal", "Shubh", "Rog"]; NIGHT = ["Shubh", "Amrit", "Char", "Rog", "Kaal", "Labh", "Udveg"]
    ds = DAY.index(["Udveg", "Amrit", "Rog", "Labh", "Shubh", "Char", "Kaal"][sun0])
    nt = NIGHT.index(["Shubh", "Char", "Kaal", "Udveg", "Amrit", "Rog", "Labh"][sun0])
    HORA = ["Sun", "Venus", "Mercury", "Moon", "Saturn", "Jupiter", "Mars"]
    h0 = HORA.index(["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"][sun0])
    seg = lambda k: [fmt(rise.AddDays(d * (k - 1))), fmt(rise.AddDays(d * k))]
    m = (sset.ut - rise.ut) / 15
    return {"rahu_kaal": seg([8, 2, 7, 5, 6, 4, 3][sun0]), "yamaganda": seg([5, 4, 3, 2, 1, 7, 6][sun0]), "gulika_kaal": seg([7, 6, 5, 4, 3, 2, 1][sun0]),
            "abhijit_muhurta": None if sun0 == 3 else [fmt(rise.AddDays(7 * m)), fmt(rise.AddDays(8 * m))],
            "choghadiya_day": [f"{DAY[(ds + i) % 7]} {fmt(rise.AddDays(d * i))}" for i in range(8)],
            "choghadiya_night": [f"{NIGHT[(nt + i) % 7]} {fmt(sset.AddDays(n * i))}" for i in range(8)],
            "hora_day": [f"{HORA[(h0 + i) % 7]} {fmt(rise.AddDays(d * 8 / 12 * i))}" for i in range(12)],
            "hora_night": [f"{HORA[(h0 + 12 + i) % 7]} {fmt(sset.AddDays(n * 8 / 12 * i))}" for i in range(12)]}
