#!/usr/bin/env python3
"""Love, marriage timing and couple reports (Indian first, Western alongside). Adults only.

  couple.py love   --person "1990-08-15 14:30 Asia/Kolkata 28.61 77.21" [--years 6] [--on 2027-01-01]
  couple.py couple --p1 "1990-08-15 14:30 Asia/Kolkata 28.61 77.21" --p2 "1992-03-01 06:10 Asia/Kolkata 19.07 72.88" \\
                   --n1 Aman --n2 Riya [--html couple.html --reading reading.txt] [--style north|south|both] [--years 6]
  p1 takes the groom's place in gun milan, p2 the bride's; the swapped total is also given.
"""
import argparse, json, os, sys
from datetime import date, datetime, timedelta, timezone
from html import escape as E
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kundli as K, jyotish as J, western as W, draw as D, report as R

PLACE = {1: "through your own initiative, close to home ground", 2: "through family or a family introduction, food or money matters", 3: "in the neighbourhood, on short trips, through siblings, messages or online",
         4: "near home, through mother's side, schooling or property", 5: "through romance, studies, arts, sport or children's events", 6: "through daily work, service, health or fitness settings",
         7: "through a direct proposal, partnership or business", 8: "through in-laws' circles, research, or a sudden unplanned meeting", 9: "through travel, higher study, teachers, or a religious or cultural place",
         10: "through career or a public event", 11: "through friends, groups, networks or an elder sibling", 12: "far from home, abroad, or in a quiet or retreat-like place"}
DIRN = {"Sun": "east", "Venus": "south-east", "Mars": "south", "Saturn": "west", "Moon": "north-west", "Mercury": "north", "Jupiter": "north-east"}
DIST = ["often from some distance (movable sign)", "often from nearby (fixed sign)", "often from a middling distance (dual sign)"]
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def load(s, today):
    f = s.split()
    if len(f) != 5: sys.exit('Each person needs "YYYY-MM-DD HH:MM Timezone lat lon".')
    K.adult(f[0], today)
    la, lo = float(f[3]), float(f[4]); K.check_place(la, lo)
    b = K.local(f[0], f[1], f[2]); t = K.atime(b); rows = K.positions(t, la, lo)
    sg = {p: r["sign_no"] - 1 for p, r in rows.items()}
    c = W.houses(t, la, lo); wb = W.bodies(t, c)
    return {"birth": b, "rows": rows, "sg": sg, "dasha": K.vimshottari(rows["Moon"]["lon"], b), "cusps": c, "west": wb,
            "pts": {**{p: r["lon"] for p, r in wb.items()}, "Ascendant": c[0], "Midheaven": c[9]}}

def significators(p):
    """Planets whose periods tradition links with marriage, with the reason."""
    sg, L = p["sg"], p["sg"]["Lagna"]; out = {}
    add = lambda q, why: out.setdefault(q, []).append(why)
    add(J.LORDS[(L + 6) % 12], "7th lord")
    for q in J.P7 + ["Rahu", "Ketu"]:
        if sg[q] == (L + 6) % 12: add(q, "in the 7th house")
    add("Venus", "natural significator")
    add(J.karakas(p["rows"])["Darakaraka (spouse)"], "Darakaraka")
    n = K.varga(9, p["rows"]["Lagna"]["lon"]); add(J.LORDS[(n + 6) % 12], "7th lord of navamsa")
    return out

def love(p):
    sg, L = p["sg"], p["sg"]["Lagna"]
    s7 = (L + 6) % 12; l7 = J.LORDS[s7]; l5 = J.LORDS[(L + 4) % 12]
    h = lambda q: (sg[q] - L) % 12 + 1
    link = None
    if l5 == l7: link = f"{l5} rules both the 5th and 7th"
    elif sg[l5] == sg[l7]: link = f"5th lord {l5} and 7th lord {l7} are together"
    elif J.LORDS[sg[l5]] == l7 and J.LORDS[sg[l7]] == l5: link = f"5th lord {l5} and 7th lord {l7} exchange signs"
    elif h(l5) == 7 or h(l7) == 5: link = f"5th lord {l5} is in the 7th" if h(l5) == 7 else f"7th lord {l7} is in the 5th"
    asp = J.aspects_on(sg)[7]
    n9 = K.varga(9, p["rows"]["Lagna"]["lon"])
    return {"seventh_house": {"sign": K.SIGNS[s7], "lord": l7, "lord_sits_in_house": h(l7), "lord_dignity": p["rows"][l7]["dignity"] or "ordinary", "planets_in_7th": asp["sits"], "aspected_by": asp["aspected_by"]},
            "venus": {"sign": p["rows"]["Venus"]["sign"], "house": h("Venus"), "dignity": p["rows"]["Venus"]["dignity"] or "ordinary"},
            "darakaraka": J.karakas(p["rows"])["Darakaraka (spouse)"], "navamsa_7th_sign": K.SIGNS[(n9 + 6) % 12], "upapada": K.SIGNS[J.arudhas(sg)[11]],
            "love_marriage_link": link or "no direct 5th-7th link; tradition leans to an introduced match, which is not a rule",
            "where_you_meet": {"setting": PLACE[h(l7)], "direction_from_birthplace": DIRN[l7], "distance": DIST[s7 % 3], "because": f"7th lord {l7} is in house {h(l7)}"},
            "manglik": K.manglik(p["rows"]), "marriage_significators": {k: ", ".join(v) for k, v in significators(p).items()}}

def months(p, start, n, sky):
    """Month by month: how many marriage supports are active, strains, and ease. Uses the 15th of each month."""
    sg, L = p["sg"], p["sg"]["Lagna"]; sig = significators(p); s7 = (L + 6) % 12; l7s = sg[J.LORDS[s7]]
    on = lambda pl, x, s: (s - x) % 12 + 1 in (1,) + J.ASPECTS[pl]
    out = []
    for i in range(n):
        y, m = start.year + (start.month - 1 + i) // 12, (start.month - 1 + i) % 12 + 1
        d = f"{y}-{m:02d}-15"
        md = next((x for x in p["dasha"] if x["start"] <= d < x["end"]), None)
        ad = md and next((x for x in md["antardasha"] if x["start"] <= d < x["end"]), None)
        ju, sa, ra = sky[i]; good, hard, ease = [], [], []
        if ad and ad["lord"] in sig: good.append(f"{ad['lord']} sub-period ({sig[ad['lord']][0]})")
        if md and md["lord"] in sig: good.append(f"{md['lord']} main period ({sig[md['lord']][0]})")
        if on("Jupiter", ju, s7) or on("Jupiter", ju, l7s): good.append("Jupiter touches the 7th house or its lord")
        if on("Saturn", sa, s7) or on("Saturn", sa, l7s): good.append("Saturn touches the 7th house or its lord")
        if (sa - sg["Moon"]) % 12 in (0, 6): hard.append("Saturn on or opposite the Moon: heavy mood, distance")
        if (sa - sg["Venus"]) % 12 in (0, 6): hard.append("Saturn on or opposite Venus: affection feels tested")
        if (ra - sg["Venus"]) % 6 == 0: hard.append("Rahu-Ketu over Venus: confusion or restlessness in love")
        if ad and ad["lord"] not in sig and ad["lord"] in J.P7 and {h for h in J.functional(sg)[ad["lord"]]} & {6, 8, 12}: hard.append(f"{ad['lord']} sub-period (rules a difficult house)")
        for q in ("Moon", "Venus"):
            if on("Jupiter", ju, sg[q]): ease.append(f"Jupiter supports {q}")
        out.append({"month": d[:7], "good": good, "hard": hard, "ease": ease})
    return out

def windows(ms, test, why):
    out = []
    for i, m in enumerate(ms):
        if not test(m): continue
        r = why(m)
        if out and out[-1]["_i"] == i - 1: out[-1].update(to=m["month"], _i=i); out[-1]["because"] += [x for x in r if x not in out[-1]["because"]]
        else: out.append({"from": m["month"], "to": m["month"], "because": list(r), "_i": i})
    for o in out: o.pop("_i")
    return out

MARRY = lambda m: len(m["good"]) >= 3
CARE = lambda m: len(m["hard"]) >= 2
EASE = lambda m: bool(m["ease"]) and not m["hard"]

def combine(ma, mb):
    """Months that stand out for both people together."""
    return [{"month": x["month"], "good": ["x"] if min(len(x["good"]), len(y["good"])) >= 2 and len(x["good"]) + len(y["good"]) >= 6 else [],
             "hard": ["x"] if x["hard"] and y["hard"] and len(x["hard"]) + len(y["hard"]) >= 3 else [],
             "ease": ["x"] if x["ease"] and y["ease"] and not x["hard"] and not y["hard"] else []} for x, y in zip(ma, mb)]

def sky_months(start, n):
    out = []
    for i in range(n):
        y, m = start.year + (start.month - 1 + i) // 12, (start.month - 1 + i) % 12 + 1
        t = K.atime(datetime(y, m, 15, tzinfo=timezone.utc)); out.append(tuple(int(K.sid(p, t) / 30) for p in ("Jupiter", "Saturn", "Rahu")))
    return out

def venus_retro(start, n):
    t, out, cur = K.atime(datetime(start.year, start.month, start.day, tzinfo=timezone.utc)), [], None
    for d in range(n * 30):
        x = t.AddDays(d); r = W.diff(W.lon("Venus", x.AddDays(.5)), W.lon("Venus", x.AddDays(-.5))) < 0
        day = str(x.Utc().date())
        if r and not cur: cur = [day, day]
        elif r: cur[1] = day
        elif cur: out.append({"from": cur[0], "to": cur[1]}); cur = None
    return out + ([{"from": cur[0], "to": cur[1]}] if cur else [])

def timing(p, start, n, sky):
    ms = months(p, start, n, sky)
    return ms, {"marriage_favoured": windows(ms, MARRY, lambda m: m["good"]), "needs_patience": windows(ms, CARE, lambda m: m["hard"]), "easier_to_talk": windows(ms, EASE, lambda m: m["ease"])}

def porutham(b, g):
    """The ten South Indian poruthams, counted from the bride's star."""
    bn, gn = K.nak(b["rows"]["Moon"]["lon"])[0], K.nak(g["rows"]["Moon"]["lon"])[0]; bs, gs = b["sg"]["Moon"], g["sg"]["Moon"]
    n, r = (bn - gn) % 27 + 1, (bs - gs) % 12 + 1
    ga, gb = K.GANA[gn], K.GANA[bn]; lo = (K.rel(J.LORDS[bs], J.LORDS[gs]), K.rel(J.LORDS[gs], J.LORDS[bs]))
    rj = [0, 1, 2, 3, 4, 3, 2, 1, 0]; vas = [(4, 7), (3, 6), (5,), (7, 8), (6,), (2, 11), (5, 9), (3,), (11,), (0, 10), (0,), (9,)]
    ved = bn != gn and ({bn, gn} <= {4, 13, 22} or (bn + gn == 17 and max(bn, gn) > 13) or (bn + gn == 26 and 18 <= max(bn, gn) <= 21) or (bn + gn == 35 and max(bn, gn) > 22))
    t = {"Dina (health, daily life)": n % 9 in (2, 4, 6, 8, 0), "Gana (temperament)": ga == gb or {ga, gb} == {"D", "M"}, "Mahendra (family growth)": n in (4, 7, 10, 13, 16, 19, 22, 25),
         "Stree Deergha (wellbeing)": n > 13, "Yoni (physical ease)": K.YTAB[K.YONI[bn]][K.YONI[gn]] != "0", "Rasi (family harmony)": r in (1, 7, 9, 10, 11, 12),
         "Rasyadhipati (friendship of lords)": sum(lo) >= 0, "Vasya (attraction)": bs in vas[gs], "Rajju (long bond)": rj[bn % 9] != rj[gn % 9], "Vedha (no obstruction)": not ved}
    return {"matches": {k: bool(v) for k, v in t.items()}, "total": sum(t.values()), "out_of": 10, "note": "Rajju and Vedha get the most weight. Cut-offs for Dina, Stree Deergha and Rasi differ between families and regions."}

def exceptions(b, g, koots):
    """Cancellations many traditions accept for the two biggest doshas."""
    bn, gn = (K.nak(x["rows"]["Moon"]["lon"]) for x in (b, g)); bs, gs = b["sg"]["Moon"], g["sg"]["Moon"]; out = []
    if not koots["Nadi"]["score"]:
        if bn[0] == gn[0] and bn[1] != gn[1]: out.append("Nadi: same nakshatra but different pada")
        elif bs == gs and bn[0] != gn[0]: out.append("Nadi: same rashi but different nakshatra")
    if not koots["Bhakoot"]["score"]:
        l1, l2 = J.LORDS[bs], J.LORDS[gs]
        if l1 == l2: out.append(f"Bhakoot: both rashis are ruled by {l1}")
        elif K.rel(l1, l2) == 1 and K.rel(l2, l1) == 1: out.append(f"Bhakoot: rashi lords {l1} and {l2} are friends")
    a, c = (any(K.manglik(x["rows"])[k] for k in ("from_lagna", "from_moon")) for x in (b, g))
    out.append("Manglik: both have it, which tradition treats as balanced" if a and c else "Manglik: neither has it" if not (a or c) else "Manglik: only one has it; check the traditional cancellations before giving it weight")
    return out

def syn(a, b, n1, n2):
    key = {"Sun", "Moon", "Venus", "Mars", "Saturn", "Ascendant", "Mercury", "Jupiter"}
    out = []
    for r in W.aspects(a["pts"], b["pts"], .75, ("quincunx",)):
        if not {r["a"], r["b"]} <= key: continue
        s, pair = r["aspect"], {r["a"], r["b"]}
        tone = "flowing" if s in ("trine", "sextile") else "friction" if s in ("square", "opposition") else "friction" if pair & {"Saturn", "Mars"} and not pair & {"Venus"} and r["a"] != r["b"] else "close"
        theme = ("attraction" if pair == {"Venus", "Mars"} else "commitment or pressure" if "Saturn" in pair else "feelings" if "Moon" in pair else "communication" if "Mercury" in pair
                 else "affection" if "Venus" in pair else "energy or temper" if "Mars" in pair else "growth, goodwill" if "Jupiter" in pair else "identity, recognition")
        out.append({"a": f"{n1}'s {r['a']}", "aspect": s, "b": f"{n2}'s {r['b']}", "orb": r["orb"], "tone": tone, "theme": theme})
    return out[:14]


CSS = """
.pair{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:8px 34px}.pair h3{font-size:22px;margin-top:8px}
.big{display:flex;flex-wrap:wrap;gap:12px 46px;margin:18px 0 6px}.big div{font-size:15px;color:var(--soft)}.big b{display:block;font-size:42px;line-height:1.15;color:var(--m)}
.cal td,.cal th{text-align:center;padding:4px 2px;border:0}.cal td:first-child{font-weight:600;padding-right:8px}.cal i{display:block;height:26px;min-width:20px;border-radius:3px;background:#f0e6cd}
.cal i.m,.k.m{background:#b8862b}.cal i.c,.k.c{background:#a8433f}.cal i.e,.k.e{background:#7d9a6a}.cal i.x{background:linear-gradient(135deg,#b8862b 50%,#a8433f 50%)}
.k{display:inline-block;width:14px;height:14px;border-radius:3px;margin:0 6px -2px 0}.key span{margin-right:20px;white-space:nowrap}"""

def nice(m): return f"{MON[int(m[5:7]) - 1]} {m[:4]}"
def span(w): return nice(w["from"]) if w["from"] == w["to"] else f'{nice(w["from"])} to {nice(w["to"])}'

def page(o, ps, names, cal, style, notes, plain):
    tb = lambda h, rows, c="": f'<div class="tb"><table class="{c}"><tr>' + "".join(f"<th>{x}</th>" for x in h) + "</tr>" + "".join("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for r in rows) + "</table></div>"
    n = [E(x) for x in names]; styles = ["north", "south"] if style == "both" else [style]
    h = ["<header>", "" if plain else '<div class="inv">॥ श्री गणेशाय नमः ॥</div>', f'<h1>{n[0]} &amp; {n[1]}</h1><div class="sub">Couple compatibility, Indian and Western</div></header>']
    g, po = o["gun_milan"], o["porutham"]; fl = sum(x["tone"] == "flowing" for x in o["synastry"]); fr = sum(x["tone"] == "friction" for x in o["synastry"])
    fm = lambda x: f"{x:g}"
    h.append(f'<div class="big"><div><b>{fm(g["total"])} / 36</b>Gun milan</div><div><b>{po["total"]} / 10</b>Porutham (South)</div><div><b>{fl} : {fr}</b>Western links, flowing to friction</div></div>')
    if notes:
        h.append("<h2>Reading</h2>")
        for para in notes.replace("\r", "").split("\n\n"):
            for ln in (para.strip().split("\n", 1) if para.strip().startswith("## ") else [para.strip()]):
                if ln: h.append(f"<h3>{E(ln[3:])}</h3>" if ln.startswith("## ") else f"<p>{E(ln)}</p>")
    h.append('<h2>The two kundlis</h2><div class="pair">')
    for p, nm in zip(ps, n):
        r = p["rows"]; retro = [q for q in r if r[q].get("retrograde")]
        h.append(f'<div><h3>{nm}</h3><p>{r["Lagna"]["sign"]} lagna, {r["Moon"]["sign"]} rashi, {r["Moon"]["nakshatra"]} {r["Moon"]["pada"]}</p>')
        for d in (1, 9):
            at = {q: K.varga(d, r[q]["lon"]) for q in r}
            for s in styles: h.append(f'<figure style="margin-bottom:20px"><figcaption>D{d} {K.VARGAS[d][0]}<span>{s.title()} Indian</span></figcaption><svg viewBox="-12 -12 424 424" role="img" aria-label="{nm} D{d}">{D.chart(at, retro, s, False, f"D{d}")}</svg></figure>')
        h.append("</div>")
    h.append("</div><h2>Gun milan</h2>" + tb(["Koot", "Looks at", "Score"], [[k, KOOT[k], f'{fm(v["score"])} / {v["max"]}'] for k, v in g["koots"].items()] + [["<b>Total</b>", "18 is the traditional pass mark", f'<b>{fm(g["total"])} / 36</b>']]))
    h.append('<ul class="y">' + "".join(f"<li>{x}</li>" for x in o["exceptions"]) + "</ul>")
    h.append("<h2>Ten poruthams</h2>" + tb(["Porutham", "Result"], [[k, "Match" if v else "No match"] for k, v in po["matches"].items()]))
    h.append("<h2>Western synastry</h2>" + tb(["", "Sun", "Moon", "Rising", "Venus", "Mars"], [[f"<b>{nm}</b>", p["west"]["Sun"]["sign"], p["west"]["Moon"]["sign"], W.SIGNS[int(p["cusps"][0] / 30)], p["west"]["Venus"]["sign"], p["west"]["Mars"]["sign"]] for p, nm in zip(ps, n)]))
    h.append("<br>" + tb(["Link", "Tone", "Theme"], [[f'{E(x["a"])} {x["aspect"]} {E(x["b"])}', x["tone"], x["theme"]] for x in o["synastry"]]))
    h.append('<h2>Timing for both together</h2><p class="key"><span><i class="k m"></i>marriage favoured</span><span><i class="k c"></i>needs patience</span><span><i class="k e"></i>easier to talk</span></p>')
    yrs = {}
    for m, c in cal: yrs.setdefault(m[:4], {})[int(m[5:])] = c
    h.append(tb([""] + [x[0] for x in MON], [[y] + [f'<i class="{r.get(k, "")}" title="{MON[k - 1]} {y}"></i>' if k in r else "" for k in range(1, 13)] for y, r in yrs.items()], "cal"))
    wl = lambda k, none: '<ul class="y">' + ("".join(f'<li><b>{span(w)}</b></li>' for w in o["together"][k]) or f"<li>{none}</li>") + "</ul>"
    h.append("<h3>Marriage favoured</h3>" + wl("marriage_favoured", "No shared window in this range. Each person's own windows are still useful.") + "<h3>Needs patience</h3>" + wl("needs_patience", "None stands out.") + "<h3>Easier to talk or reconnect</h3>" + wl("easier_to_talk", "None stands out."))
    for nm, raw in zip(n, names):
        w = o[raw]["timing"]["marriage_favoured"][:4]
        h.append(f"<h3>{nm} alone: marriage favoured</h3><p>" + (", ".join(span(x) for x in w) or "No window in this range") + "</p>")
    h.append("<footer>These are traditional indications, not promises. No chart can decide whether two people should marry, stay or part; how you treat each other matters far more. Astrology is not scientifically proven to predict events.</footer>")
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{n[0]} and {n[1]} - compatibility</title><style>{R.CSS}{CSS}{D.CSS}</style></head>'
            f'<body><main><div class="fr">{"".join(h)}</div></main></body></html>')

KOOT = {"Varna": "outlook", "Vashya": "mutual pull", "Tara": "wellbeing", "Yoni": "physical ease", "Graha Maitri": "friendship of minds", "Gana": "temperament", "Bhakoot": "family and growth together", "Nadi": "constitution"}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)
    q1, q2 = sp.add_parser("love"), sp.add_parser("couple")
    q1.add_argument("--person", required=True)
    for n in ("--p1", "--p2"): q2.add_argument(n, required=True)
    q2.add_argument("--n1", default="Person 1"); q2.add_argument("--n2", default="Person 2"); q2.add_argument("--html"); q2.add_argument("--reading")
    q2.add_argument("--style", choices=["north", "south", "both"], default="north"); q2.add_argument("--plain", action="store_true")
    for q in (q1, q2): q.add_argument("--years", type=int, default=6, choices=range(1, 16), metavar="1-15"); q.add_argument("--on")
    a = p.parse_args()
    if a.cmd == "couple" and a.n1 == a.n2: a.n1, a.n2 = a.n1 + " (1)", a.n2 + " (2)"
    start = date.fromisoformat(a.on) if a.on else date.today(); n = a.years * 12; sky = sky_months(start, n)
    note = "Windows come from traditional rules (dasha of marriage significators, Jupiter and Saturn touching the 7th). In 200 random charts about a third of all months counted as favoured for one person, so a window is a loose season, not a date. They are not predictions; no method has been shown to forecast these events."
    if a.cmd == "love":
        x = load(a.person, start); out = {**love(x), "as_of": str(start), "timing": timing(x, start, n, sky)[1], "venus_retrograde": venus_retro(start, n), "note": note}
    else:
        A_, B_ = load(a.p1, start), load(a.p2, start)
        g, sw = K.koota(A_["rows"], B_["rows"]), K.koota(B_["rows"], A_["rows"])
        (ma, ta), (mb, tb_) = timing(A_, start, n, sky), timing(B_, start, n, sky)
        both = combine(ma, mb)
        lab = [(m["month"], "x" if m["good"] and m["hard"] else "m" if m["good"] else "c" if m["hard"] else "e" if m["ease"] else "") for m in both]
        tog = {k: [{"from": w["from"], "to": w["to"]} for w in windows(both, lambda m, f=f: bool(m[f]), lambda m: [])] for k, f in (("marriage_favoured", "good"), ("needs_patience", "hard"), ("easier_to_talk", "ease"))}
        out = {"as_of": str(start), "gun_milan": g, "gun_milan_if_swapped": sw["total"], "exceptions": exceptions(A_, B_, g["koots"]), "porutham": porutham(A_, B_), "synastry": syn(A_, B_, a.n1, a.n2),
               a.n1: {**love(A_), "timing": ta}, a.n2: {**love(B_), "timing": tb_}, "together": tog, "venus_retrograde": venus_retro(start, n), "note": note}
        if a.html:
            notes = open(a.reading, encoding="utf-8").read() if a.reading else ""
            with open(a.html, "w", encoding="utf-8") as f: f.write(page(out, (A_, B_), (a.n1, a.n2), lab, a.style, notes, a.plain))
            out["html"] = a.html
    print(json.dumps(out, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
