"""Builds the janam patrika: one self-contained HTML page that prints well."""
from datetime import date
from html import escape as E
import draw as D

T = {"patrika": ("Janam Patrika", "जन्म पत्रिका"), "born": ("Birth", "जन्म"), "place": ("Place", "स्थान"), "lagna": ("Lagna", "लग्न"), "rashi": ("Rashi", "राशि"),
     "nak": ("Nakshatra", "नक्षत्र"), "pada": ("pada", "चरण"), "dasha": ("Current dasha", "वर्तमान दशा"), "until": ("until", "तक"), "graha": ("Planets", "ग्रह स्थिति"),
     "planet": ("Planet", "ग्रह"), "sign": ("Sign", "राशि"), "deg": ("Degree", "अंश"), "house": ("House", "भाव"), "state": ("State", "अवस्था"), "strength": ("Strength /20", "बल /20"),
     "yoga": ("Yogas found", "योग"), "vim": ("Vimshottari dasha", "विंशोत्तरी दशा"), "from": ("From", "से"), "to": ("To", "तक"), "age": ("Age", "आयु"), "av": ("Ashtakavarga", "अष्टकवर्ग"),
     "total": ("Total", "कुल"), "jai": ("Jaimini karakas", "जैमिनी कारक"), "varga": ("Divisional charts", "षोडशवर्ग"), "read": ("Reading", "फलादेश"),
     "north": ("North Indian", "उत्तर भारतीय"), "south": ("South Indian", "दक्षिण भारतीय"), "sade": ("Sade sati", "साढ़े साती"), "no": ("no", "नहीं"), "now": ("now", "अभी")}
PH = {"Sun": "सूर्य", "Moon": "चंद्र", "Mars": "मंगल", "Mercury": "बुध", "Jupiter": "गुरु", "Venus": "शुक्र", "Saturn": "शनि", "Rahu": "राहु", "Ketu": "केतु", "Lagna": "लग्न"}
SH = ["मेष", "वृषभ", "मिथुन", "कर्क", "सिंह", "कन्या", "तुला", "वृश्चिक", "धनु", "मकर", "कुंभ", "मीन"]
NH = ["अश्विनी", "भरणी", "कृत्तिका", "रोहिणी", "मृगशिरा", "आर्द्रा", "पुनर्वसु", "पुष्य", "आश्लेषा", "मघा", "पूर्वाफाल्गुनी", "उत्तराफाल्गुनी", "हस्त", "चित्रा", "स्वाति",
      "विशाखा", "अनुराधा", "ज्येष्ठा", "मूल", "पूर्वाषाढ़ा", "उत्तराषाढ़ा", "श्रवण", "धनिष्ठा", "शतभिषा", "पूर्वाभाद्रपद", "उत्तराभाद्रपद", "रेवती"]
STATE = {"exalted": "उच्च", "debilitated": "नीच", "own sign": "स्वराशि", "retrograde": "वक्री", "combust": "अस्त", "vargottama": "वर्गोत्तम"}
VH = {1: ("राशि", "सम्पूर्ण जीवन"), 2: ("होरा", "धन"), 3: ("द्रेष्काण", "भाई-बहन, साहस"), 4: ("चतुर्थांश", "घर, संपत्ति"), 7: ("सप्तांश", "संतान"), 9: ("नवांश", "विवाह, धर्म"),
      10: ("दशांश", "करियर"), 12: ("द्वादशांश", "माता-पिता"), 16: ("षोडशांश", "वाहन, सुख"), 20: ("विंशांश", "साधना"), 24: ("चतुर्विंशांश", "शिक्षा"), 27: ("भांश", "बल, दुर्बलता"),
      30: ("त्रिंशांश", "कठिनाइयाँ"), 40: ("खवेदांश", "मातृ पक्ष"), 45: ("अक्षवेदांश", "पितृ पक्ष"), 60: ("षष्ट्यंश", "समग्र, पूर्व कर्म")}
KH = ["आत्मकारक (स्वयं)", "अमात्यकारक (करियर)", "भ्रातृकारक (भाई-बहन)", "मातृकारक (माता)", "पुत्रकारक (संतान)", "ज्ञातिकारक (संबंधी, प्रतिद्वंद्वी)", "दाराकारक (जीवनसाथी)"]
YH = {"Ruchaka": "रुचक", "Bhadra": "भद्र", "Hamsa": "हंस", "Malavya": "मालव्य", "Shasha": "शश", "Gajakesari": "गजकेसरी", "Budha-Aditya": "बुधादित्य", "Chandra-Mangala": "चंद्र-मंगल",
      "Durudhara": "दुरुधरा", "Sunapha": "सुनफा", "Anapha": "अनफा", "Kemadruma": "केमद्रुम", "Ubhayachari": "उभयचरी", "Vesi": "वेशि", "Vosi": "वोशि", "Adhi": "अधि", "Amala": "अमला",
      "Dharma-Karmadhipati Raja": "धर्म-कर्माधिपति राज", "Raja": "राज", "Yogakaraka": "योगकारक", "Dhana": "धन", "Harsha": "हर्ष", "Sarala": "सरल", "Vimala": "विमल", "Parivartana": "परिवर्तन",
      "Neecha Bhanga": "नीचभंग", "Debilitated planet": "नीच ग्रह", "Kaal Sarp": "काल सर्प"}
SS = {"first": "पहला चरण", "peak": "मध्य चरण", "last": "अंतिम चरण"}
CSS = """
:root{--m:#7a1f1f;--g:#b8862b;--ink:#2a1d14;--soft:#7d5a36}
*{box-sizing:border-box}body{margin:0;background:#efe2c4;color:var(--ink);font:16px/1.6 Georgia,"Noto Serif Devanagari","Kohinoor Devanagari","Nirmala UI",serif}
main{max-width:960px;margin:0 auto;background:#fffaf0;padding:20px;min-height:100vh}
.fr{border:3px double var(--g);outline:1px solid var(--m);outline-offset:5px;margin:6px;padding:26px 24px 34px}
header{text-align:center;border-bottom:1px solid var(--g);padding-bottom:22px;margin-bottom:24px}
.inv{color:var(--m);font-size:17px}h1{font-size:clamp(34px,8vw,54px);line-height:1.2;margin:6px 0 4px;color:var(--m);font-weight:600}
.who{font-size:22px}.sub{color:var(--soft)}
dl{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px 26px;margin:0 0 10px}dt{color:var(--soft);font-size:14px}dd{margin:0;font-size:18px;font-weight:600}
h2{color:var(--m);font-size:26px;line-height:1.3;margin:40px 0 14px;padding-bottom:6px;border-bottom:1px solid var(--g);font-weight:600}h3{margin:20px 0 4px;color:var(--m);font-size:19px}
.ch{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:26px}figure{margin:0;break-inside:avoid}figcaption{font-weight:600;color:var(--m);margin-bottom:8px}figcaption span{font-weight:400;color:var(--soft);float:right;font-size:14px}
svg{width:100%;height:auto;display:block;font-family:system-ui,"Noto Sans Devanagari","Kohinoor Devanagari",sans-serif}
.tb{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:15px}th{color:var(--m);text-align:left;border-bottom:2px solid var(--g);padding:7px 10px 7px 0;white-space:nowrap}td{border-bottom:1px solid #ead9b4;padding:7px 10px 7px 0}
.num td,.num th{padding-left:5px;padding-right:5px}.num td:not(:first-child),.num th:not(:first-child){text-align:center}tr.on td{background:#f8e9c4;font-weight:600}tr.tot td{font-weight:700;border-top:2px solid var(--g)}
.y{margin:0;padding:0;list-style:none}.y li{padding:8px 0;border-bottom:1px solid #ead9b4}.y b{color:var(--m)}
footer{margin-top:40px;font-size:14px;color:var(--soft);border-top:1px solid var(--g);padding-top:14px}
@media(max-width:560px){main{padding:8px}.fr{padding:18px 12px 24px}}
@media print{body,main{background:#fff}main{max-width:none;padding:0}h2{break-after:avoid}tr,li{break-inside:avoid}}
"""

def build(c, rows, signs_of, vargas, style, lang, name, place, notes, plain, tithi=""):
    hi = lang == "hi"
    if hi: vargas = VH
    t = lambda k: T[k][1 if hi else 0]
    pn = lambda p: PH[p] if hi else p
    sn = lambda i: SH[i] if hi else signs_of[i]
    nn = lambda r: NH[int(r["lon"] / (360 / 27))] if hi else r["nakshatra"]
    st = lambda s: STATE.get(s, s) if hi else s
    dt = lambda s: f"{int(s[8:])} {['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][int(s[5:7]) - 1]} {s[:4]}" if not hi else f"{s[8:]}-{s[5:7]}-{s[:4]}"
    styles = ["north", "south"] if style == "both" else [style]
    retro = [p for p in rows if rows[p].get("retrograde")]
    idx = lambda n: c["_idx"][n]
    def fig(n, s, cap=None):
        title = f"D{n}"
        return (f'<figure><figcaption>{title} {vargas[n][0]}<span>{cap if cap is not None else vargas[n][1]}</span></figcaption>'
                f'<svg viewBox="-12 -12 424 424" role="img" aria-label="{title} {vargas[n][0]}, {s} style">{D.chart(idx(n), retro, s, hi, title)}</svg></figure>')
    def table(head, body, cls=""):
        return (f'<div class="tb"><table class="{cls}"><tr>' + "".join(f"<th>{h}</th>" for h in head) + "</tr>"
                + "".join(f'<tr{k}>' + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for k, r in body) + "</table></div>")
    L, M = rows["Lagna"], rows["Moon"]
    b = c["birth"]; cur = c["current_dasha"]; md, ad = cur["mahadasha"], cur["antardasha"]
    o = ['<header>', "" if plain else '<div class="inv">॥ श्री गणेशाय नमः ॥</div>', f'<h1>{t("patrika")}</h1>',
         f'<div class="who">{E(name)}</div>' if name else "", f'<div class="sub">{dt(b[:10])}, {b[11:16]} (UTC{b[-6:]}){", " + E(place) if place else ""}</div></header>']
    facts = [(t("lagna"), f'{sn(L["sign_no"] - 1)} {L["degree"]}'), (t("rashi"), sn(M["sign_no"] - 1)), (t("nak"), f'{nn(M)}, {t("pada")} {M["pada"]}')]
    if md: facts.append((t("dasha"), f'{pn(md["lord"])} / {pn(ad["lord"])}<br><small>{dt(ad["end"])} {t("until")}</small>' if hi else f'{md["lord"]} / {ad["lord"]}<br><small>until {dt(ad["end"])}</small>'))
    facts.append((t("sade"), t("no") if c["sade_sati_now"] == "no" else SS[c["sade_sati_now"].split()[0]] if hi else E(c["sade_sati_now"])))
    o.append("<dl>" + "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in facts) + "</dl>")
    o.append('<div class="ch" style="margin-top:28px">' + "".join(fig(n, s, t(s)) for n in (1, 9) for s in styles) + "</div>")
    if notes:
        o.append(f'<h2>{t("read")}</h2>')
        for para in notes.replace("\r", "").split("\n\n"):
            para = para.strip()
            for ln in ([para] if not para.startswith("## ") else para.split("\n", 1)):
                if ln.startswith("## "): o.append(f"<h3>{E(ln[3:])}</h3>")
                elif ln.strip(): o.append(f"<p>{E(ln)}</p>")
    body = []
    for p, r in rows.items():
        s = [r["dignity"]] if r["dignity"] else []
        s += ["retrograde"] if r.get("retrograde") else []
        s += ["combust"] if p in c["combust"] else []
        s += ["vargottama"] if p in c["vargottama"] else []
        body.append(("", [pn(p), sn(r["sign_no"] - 1), r["degree"], r["house"], f'{nn(r)} {r["pada"]}', ", ".join(st(x) for x in s), c["vimshopaka"].get(p, "")]))
    o.append(f'<h2>{t("graha")}</h2>' + table([t(k) for k in ("planet", "sign", "deg", "house", "nak", "state", "strength")], body))
    o.append(f'<h2>{t("yoga")}</h2><ul class="y">' + ("".join(f'<li><b>{E(YH.get(y["yoga"].split(" (")[0], y["yoga"]) if hi else y["yoga"])}</b>: {E(y["because"])}</li>' for y in c["yogas"]) or "<li>None of the yogas checked.</li>") + "</ul>")
    by = int(b[:4]) + (int(b[5:7]) - 1) / 12 + int(b[8:10]) / 365
    yrs = lambda s: max(0, int(int(s[:4]) + (int(s[5:7]) - 1) / 12 + int(s[8:10]) / 365 - by + .01))
    o.append(f'<h2>{t("vim")}</h2>' + table([t("planet"), t("from"), t("to"), t("age")],
             [(' class="on"' if md and m["start"] == md["start"] else "", [pn(m["lord"]), dt(m["start"]), dt(m["end"]), f'{yrs(m["start"])}-{yrs(m["end"])}']) for m in c["vimshottari"]]))
    if md:
        full = next(m for m in c["vimshottari"] if m["start"] == md["start"])
        o.append(f'<h3>{pn(md["lord"]) + " की अंतर्दशाएँ" if hi else "Periods within " + md["lord"]}</h3>' + table([t("planet"), t("from"), t("to")], [(' class="on"' if s["start"] == ad["start"] else "", [f'{pn(md["lord"])} / {pn(s["lord"])}', dt(s["start"]), dt(s["end"])]) for s in full["antardasha"]]))
    av = c["ashtakavarga"]
    o.append(f'<h2>{t("av")}</h2>' + table([""] + (SH if hi else D.SHORT) + [t("total")],
             [("", [pn(p)] + v + [sum(v)]) for p, v in av["bhinna"].items()] + [(' class="tot"', [t("total")] + av["sarva"] + [sum(av["sarva"])])], "num"))
    o.append(f'<h2>{t("jai")}</h2>' + table(["", t("planet")], [("", [KH[i] if hi else k, pn(v)]) for i, (k, v) in enumerate(c["jaimini_karakas"].items())]))
    o.append(f'<h2>{t("varga")}</h2><div class="ch">' + "".join(fig(n, s) for n in vargas if n not in (1, 9) for s in styles) + "</div>")
    o.append("<footer>लाहिरी अयनांश, पूर्ण राशि भाव, मध्यम राहु-केतु। यह ज्योतिष परंपरा और आस्था पर आधारित है; यह भविष्य का वैज्ञानिक प्रमाण नहीं है और चिकित्सा, कानूनी या वित्तीय सलाह नहीं है।</footer>" if hi else "<footer>Lahiri ayanamsa, whole-sign houses, mean Rahu and Ketu. Made from the traditions of Jyotish, as a matter of belief and culture; it is not scientific proof of future events, and not medical, legal or financial advice.</footer>")
    return (f'<!DOCTYPE html><html lang="{"hi" if hi else "en"}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{t("patrika")}{" - " + E(name) if name else ""}</title>'
            f'<style>{CSS}{D.CSS}</style></head><body><main><div class="fr">{"".join(o)}</div></main></body></html>')
