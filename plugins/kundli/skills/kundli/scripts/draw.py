"""North and South Indian chart drawing (plain SVG)."""
ABBR = {"Sun": "Su", "Moon": "Mo", "Mars": "Ma", "Mercury": "Me", "Jupiter": "Ju", "Venus": "Ve", "Saturn": "Sa", "Rahu": "Ra", "Ketu": "Ke"}
HI = {"Sun": "सू", "Moon": "चं", "Mars": "मं", "Mercury": "बु", "Jupiter": "गु", "Venus": "शु", "Saturn": "श", "Rahu": "रा", "Ketu": "के", "Lagna": "ल"}
SHORT = ["Ari", "Tau", "Gem", "Can", "Leo", "Vir", "Lib", "Sco", "Sag", "Cap", "Aqu", "Pis"]
SHORT_HI = ["मेष", "वृष", "मिथुन", "कर्क", "सिंह", "कन्या", "तुला", "वृश्चिक", "धनु", "मकर", "कुंभ", "मीन"]
CSS = (".l{fill:none;stroke:#7a1f1f;stroke-width:1.5}.o{fill:#fffdf6;stroke:#b8862b;stroke-width:5}.i{fill:none;stroke:#7a1f1f;stroke-width:1.5}"
       ".t{font-size:20px;font-weight:600;fill:#6b1515}.s{font-size:14px;text-anchor:end;fill:#8a5a2a}.n{font-size:12px;text-anchor:middle;fill:#a06a24}"
       ".p{font-size:15px;font-weight:600;text-anchor:middle;fill:#231a12}.m{font-size:11.5px}.c{font-size:17px;font-weight:600;text-anchor:middle;fill:#6b1515}"
       ".g{font-size:11.5px;fill:#a06a24}.a{fill:#f8e9c4;stroke:none}.q{stroke:#7a1f1f;stroke-width:1.2}")
NC = [(200, 100), (100, 40), (38, 100), (100, 200), (38, 300), (100, 360), (200, 300), (300, 360), (362, 300), (300, 200), (362, 100), (300, 40)]
NN = [(200, 180), (100, 88), (88, 104), (180, 204), (88, 304), (100, 322), (200, 230), (300, 322), (312, 304), (220, 204), (312, 104), (300, 88)]
SC = [(1, 0), (2, 0), (3, 0), (3, 1), (3, 2), (3, 3), (2, 3), (1, 3), (0, 3), (0, 2), (0, 1), (0, 0)]

def _names(at, retro, s, hi):
    return [(HI if hi else ABBR)[p] + (("(व)" if hi else "(R)") if p in retro else "") for p in ABBR if at[p] == s]

def _lines(o, ps, per, x, y, small, flip=False, hi=False):
    ls = [" ".join(ps[i:i + per]) for i in range(0, len(ps), per)]
    if flip: ls.reverse()
    gap = (15 if small else 21) if hi else (14 if small else 17)
    for i, l in enumerate(ls):
        o.append(f'<text x="{x}" y="{y + (i - (len(ls) - 1) / 2) * gap + 4:.0f}" class="p{" m" if small else ""}">{l}</text>')

FRAME = '<path d="M-7 -7H407V407H-7Z" class="o"/><path d="M0 0H400V400H0Z" class="i"/>'

def north(at, retro=(), hi=False):
    o = [FRAME, '<path d="M0 0L400 400M400 0L0 400M200 0L400 200L200 400L0 200Z" class="l"/>']
    for h in range(12):
        s = (at["Lagna"] + h) % 12
        o.append(f'<text x="{NN[h][0]}" y="{NN[h][1]}" class="n">{s + 1}</text>')
        ps = _names(at, retro, s, hi)
        side = h in (2, 4, 8, 10)
        small = h % 3 != 0 and len(ps) > 4
        _lines(o, ps, (2 if len(ps) > 6 else 1) if side else 3, NC[h][0], NC[h][1], small, h in (5, 7), hi)
    return "".join(o)

def south(at, retro=(), hi=False, title=""):
    o = [FRAME]
    for s, (c, r) in enumerate(SC):
        x, y = c * 100, r * 100
        if s == at["Lagna"]: o.append(f'<path d="M{x + 1} {y + 1}h98v98h-98Z" class="a"/>')
    o.append('<path d="M100 0V400M300 0V400M0 100H400M0 300H400M200 0V100M200 300V400M0 200H100M300 200H400" class="l"/>')
    for s, (c, r) in enumerate(SC):
        x, y = c * 100, r * 100
        o.append(f'<text x="{x + 94}" y="{y + 93}" class="g" text-anchor="end">{(SHORT_HI if hi else SHORT)[s]}</text>')
        ps = _names(at, retro, s, hi)
        if s == at["Lagna"]:
            o.append(f'<path d="M{x} {y + 24}L{x + 24} {y}" class="q"/>')
            ps = [HI["Lagna"] if hi else "Asc"] + ps
        _lines(o, ps, 2 if len(ps) < 7 else 3, x + 50, y + 44, len(ps) > 6, False, hi)
    o.append(f'<text x="200" y="206" class="c">{title}</text>')
    return "".join(o)

def chart(at, retro, style, hi=False, title=""):
    return south(at, retro, hi, title) if style == "south" else north(at, retro, hi)

def sheet(items):
    """items: (title, caption, inner svg). Two per row."""
    w, h = 25 + 450 * min(len(items), 2), 480 * ((len(items) + 1) // 2) + 14
    g = "".join(f'<g transform="translate({25 + 450 * (k % 2)},{62 + 480 * (k // 2)})"><text x="0" y="-18" class="t">{t}</text><text x="400" y="-18" class="s">{c}</text>{s}</g>'
                for k, (t, c, s) in enumerate(items))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="sans-serif"><style>{CSS}</style><rect width="{w}" height="{h}" fill="#fbf3df"/>{g}</svg>')
