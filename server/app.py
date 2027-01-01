"""Kundli as an online MCP connector. Uses the plugin's own calculation scripts; stores nothing."""
import functools, os, sys
from datetime import date as Date, datetime
from html import escape
from pathlib import Path
from types import SimpleNamespace as NS
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

import anyio
import uvicorn
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field
from starlette.routing import Route
from starlette.responses import FileResponse, HTMLResponse, PlainTextResponse

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/kundli/skills/kundli/scripts"))
import couple as C, draw as D, jyotish as J, kundli as K, western as W  # noqa: E402

K.print = lambda *a, **k: None  # the script's clock-change warning names a birth date; keep it out of server logs
REPO = "https://github.com/ashwani12-cmd/kundli-skill"
NOTE = "Traditional indications, not scientific predictions."
TIMING = "Periods come from traditional rules. About a third of all months count as favoured for an average person, so a period is a loose season, not a date or a prediction."
LIMIT = anyio.CapacityLimiter(4)

mcp = MCPServer("kundli", title="Kundli", version="1.0.0", website_url=REPO, log_level="WARNING",
                description="Indian (Jyotish) and Western astrology calculations.",
                instructions="Calculates Indian (sidereal, Lahiri) and Western (tropical, Placidus) charts from birth date, time, time zone and coordinates.")

Day = Annotated[str, Field(pattern=r"^(19|20)\d\d-\d\d-\d\d$", description="Date as YYYY-MM-DD, 1900 to 2099")]
Clock = Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$", description="Local clock time as 24-hour HH:MM")]
Zone = Annotated[str, Field(max_length=40, description="IANA time zone of the place, such as Asia/Kolkata")]
Lat = Annotated[float, Field(ge=-66, le=66, description="Latitude in degrees, north positive")]
Lon = Annotated[float, Field(ge=-180, le=180, description="Longitude in degrees, east positive")]
Years = Annotated[int, Field(ge=1, le=10, description="How many years ahead to look")]
On = Annotated[str | None, Field(pattern=r"^(19|20)\d\d-\d\d-\d\d$", description="Date for the current period and transits, YYYY-MM-DD; today if left out")]
Varga = Literal["D1", "D2", "D3", "D4", "D7", "D9", "D10", "D12", "D16", "D20", "D24", "D27", "D30", "D40", "D45", "D60"]


class Birth(BaseModel):
    """One person's birth details."""
    date: Day
    time: Clock
    timezone: Zone
    latitude: Lat
    longitude: Lon


def tool(title):
    """Register a read-only tool: runs in a worker thread and turns script errors into readable messages."""
    def deco(fn):
        @functools.wraps(fn)
        async def run(**kw):
            def call():
                try:
                    return fn(**kw)
                except SystemExit as e:
                    raise ToolError(str(e.code)) from None
                except ToolError:
                    raise
                except Exception:
                    raise ToolError("Could not calculate that. Check the date, time, time zone and coordinates.") from None
            return await anyio.to_thread.run_sync(call, limiter=LIMIT)
        return mcp.tool(title=title, structured_output=False,
                        annotations=ToolAnnotations(title=title, read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False))(run)
    return deco

def zone(tz):
    try:
        ZoneInfo(tz)
    except Exception:
        raise ToolError("Unknown time zone. Use an IANA name such as Asia/Kolkata.") from None
    return tz

def real(d):
    try:
        datetime.strptime(d, "%Y-%m-%d")
    except ValueError:
        raise ToolError("That date does not exist. Use YYYY-MM-DD.") from None
    return d

def today(b):
    return str(datetime.now(ZoneInfo(b.timezone)).date())

def ns(b: Birth, **kw):
    return NS(date=real(b.date), time=b.time, tz=zone(b.timezone), lat=b.latitude, lon=b.longitude, **kw)

def text(b: Birth):
    return f"{real(b.date)} {b.time} {zone(b.timezone)} {b.latitude} {b.longitude}"

def vedic(b, on):
    return K.chart(ns(b, on=real(on) if on else today(b), svg=None, html=None, charts="D1", style="north", lang="en"))


@tool("Indian birth chart (kundli)")
def kundli_chart(birth: Birth, divisional_charts: Annotated[list[Varga], Field(max_length=16, description="Divisional charts to include")] = ["D9", "D10"], on: On = None):
    """Calculates an Indian birth chart: lagna, rashi, nakshatra, planets by sign and house, yogas, Vimshottari and Yogini dasha, sade sati, manglik check, Ashtakavarga, Jaimini karakas and current transits. Use when someone asks for a kundli, rashi, lagna, dasha or other Indian chart details."""
    o = vedic(birth, on)
    cur = (o["current_dasha"]["mahadasha"] or {}).get("start")
    for m in o["vimshottari"]:
        if m["start"] != cur: m.pop("antardasha")
    o["vargas"] = {k: v for k, v in o["vargas"].items() if k in set(divisional_charts) | {"D1"}}
    o["yogini_dasha"] = o["yogini_dasha"]["current"]
    return {**o, "note": NOTE}


@tool("Draw Indian charts")
def kundli_drawing(birth: Birth, charts: Annotated[list[Varga], Field(min_length=1, max_length=4, description="Charts to draw")] = ["D1", "D9"],
                   style: Annotated[Literal["north", "south"], Field(description="North or South Indian layout")] = "north",
                   language: Annotated[Literal["en", "hi"], Field(description="Labels in English or Hindi")] = "en") -> str:
    """Returns an SVG drawing of up to four Indian charts in North or South Indian style. Use when someone wants to see the chart."""
    t = K.atime(K.local(real(birth.date), birth.time, zone(birth.timezone)))
    rows = K.positions(t, birth.latitude, birth.longitude)
    retro = [p for p in rows if rows[p].get("retrograde")]
    return D.sheet([(f"{c} {K.VARGAS[int(c[1:])][0]}", K.VARGAS[int(c[1:])][1],
                     D.chart({p: K.varga(int(c[1:]), r["lon"]) for p, r in rows.items()}, retro, style, language == "hi", c)) for c in dict.fromkeys(charts)])


@tool("Panchang for a day")
def panchang(date: Day, timezone: Zone, latitude: Lat, longitude: Lon):
    """Calculates the Hindu almanac for a date and place: sunrise, sunset, tithi, nakshatra, yoga, karana, rahu kaal, choghadiya, hora and Abhijit muhurta."""
    return K.panchang(NS(date=real(date), tz=zone(timezone), lat=latitude, lon=longitude))


@tool("Love and marriage timing (18+)")
def love_reading(birth: Birth, years: Years = 5, on: On = None):
    """Calculates traditional marriage indicators for one adult: 7th house, meeting setting, 5th-7th link, and periods tradition considers favourable or demanding. Refuses birth dates under 18 years ago."""
    s = Date.fromisoformat(real(on) if on else today(birth)); p = C.load(text(birth), Date.today()); n = years * 12
    return {**C.love(p), "as_of": str(s), "timing": C.timing(p, s, n, C.sky_months(s, n))[1], "venus_retrograde": C.venus_retro(s, n), "note": TIMING}


@tool("Couple compatibility (18+)")
def couple_compatibility(person1: Birth, person2: Birth, years: Years = 5, on: On = None):
    """Compares two adults' charts: gun milan out of 36 with the manglik check, ten South Indian poruthams, Western synastry aspects and shared timing. person1 takes the groom's place in gun milan and person2 the bride's. Refuses birth dates under 18 years ago."""
    s = Date.fromisoformat(real(on) if on else today(person1)); n = years * 12; sky = C.sky_months(s, n)
    a, b = C.load(text(person1), Date.today()), C.load(text(person2), Date.today())
    g = K.koota(a["rows"], b["rows"])
    (ma, ta), (mb, tb) = C.timing(a, s, n, sky), C.timing(b, s, n, sky); both = C.combine(ma, mb)
    shared = {k: [{"from": w["from"], "to": w["to"]} for w in C.windows(both, lambda m, f=f: bool(m[f]), lambda m: [])]
              for k, f in (("marriage_favoured", "good"), ("needs_patience", "hard"), ("easier_to_talk", "ease"))}
    return {"as_of": str(s), "gun_milan": g, "gun_milan_if_swapped": K.koota(b["rows"], a["rows"])["total"], "exceptions": C.exceptions(a, b, g["koots"]), "porutham": C.porutham(a, b),
            "synastry": C.syn(a, b, "Person 1", "Person 2"), "shared_timing": shared, "person1_marriage_favoured": ta["marriage_favoured"], "person2_marriage_favoured": tb["marriage_favoured"], "note": TIMING}


@tool("Western birth chart")
def western_chart(birth: Birth, time_known: Annotated[bool, Field(description="False if the birth time is unknown; houses and rising sign are then left out")] = True, on: On = None):
    """Calculates a Western natal chart: Sun, Moon and rising signs, planets, Placidus houses, aspects, patterns, element balance, transits, progressed Sun and Moon, and solar return."""
    return {**W.natal(ns(birth, on=real(on) if on else today(birth), svg=None, html=None, no_time=not time_known)), "note": NOTE}


def plain_schema(node, defs):
    """Write shared blocks out in full and drop null options, so every parameter states its own type."""
    if isinstance(node, list):
        return [plain_schema(x, defs) for x in node]
    if not isinstance(node, dict):
        return node
    node = {k: v for k, v in node.items() if k != "$defs"}
    if "$ref" in node:
        node = {**defs[node.pop("$ref").split("/")[-1]], **node}
    options = [x for x in node.get("anyOf", []) if x.get("type") != "null"]
    if len(options) == 1:
        del node["anyOf"]
        node = {**options[0], **node}
        if node.get("default", "") is None: del node["default"]
    return {k: plain_schema(v, defs) for k, v in node.items()}

for _t in mcp._tool_manager.list_tools():
    _t.parameters = plain_schema(_t.parameters, _t.parameters.get("$defs", {}))


# ---------- plain pages ----------
CSS = "body{max-width:680px;margin:0 auto;padding:40px 20px;font:17px/1.6 Georgia,serif;color:#2a1d14;background:#fffaf0}h1,h2{color:#7a1f1f;line-height:1.25}a{color:#7a1f1f}code{background:#f3e6c6;padding:2px 6px;overflow-wrap:anywhere}"
def page(title, body):
    return HTMLResponse(f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title><link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" type="image/png" href="/favicon.png" sizes="256x256"><style>{CSS}</style></head><body>{body}</body></html>')

def contact():
    m = escape(os.environ.get("CONTACT_EMAIL", "").strip())
    return f'<a href="mailto:{m}">{m}</a>' if m else f'<a href="{REPO}/issues">GitHub issues</a> (public, so please leave out personal details)'

@mcp.custom_route("/", ["GET", "HEAD"])
async def home(request):
    url = escape(f"https://{request.headers.get('host', '')}/mcp")
    return page("Kundli connector", f"""<h1>Kundli connector for Claude</h1><p>Indian and Western astrology with real calculations: kundli, panchang, gun milan, couple compatibility and Western birth charts.</p>
<h2>Connect</h2><p>In Claude, add a custom connector with this address:</p><p><code>{url}</code></p><p>No sign-in is needed. Then ask, for example: "Meri kundli banao: 15 August 1990, 2:30 PM, Delhi".</p>
<h2>Good to know</h2><p>Astrology is a traditional belief, not a scientifically proven way to predict events. Love and couple readings are for people aged 18 or over.</p>
<p><a href="/privacy">Privacy</a> · <a href="{REPO}">Source code</a></p>""")

@mcp.custom_route("/privacy", ["GET", "HEAD"])
async def privacy(request):
    return page("Privacy - Kundli connector", f"""<h1>Privacy</h1><p>Last updated 1 January 2027</p>
<h2>What is received</h2><p>When you use this connector, Claude sends the birth date, time, time zone and coordinates needed for the chart. Names are not requested.</p>
<h2>How it is used</h2><p>The details are used in memory to calculate the answer, which is returned to Claude. This service does not save them, write them to its logs, sell them, or send them to anyone else. It has no database, accounts, cookies or advertising.</p>
<h2>Hosting</h2><p>The server runs on Render, which may keep standard technical records such as IP address and request time under its own privacy policy. Your conversation with Claude is covered by Anthropic's privacy policy.</p>
<h2>Age</h2><p>This service is not intended for people under 18.</p>
<h2>Keeping and deleting</h2><p>Because birth details are not kept, there is nothing for us to delete.</p><h2>Contact</h2><p>{contact()}</p><p><a href="/">Back</a></p>""")

@mcp.custom_route("/favicon.ico", ["GET", "HEAD"])
async def favicon_ico(request):
    return FileResponse(Path(__file__).with_name("favicon.ico"), media_type="image/x-icon", headers={"cache-control": "public, max-age=86400"})

@mcp.custom_route("/favicon.png", ["GET", "HEAD"])
async def favicon_png(request):
    return FileResponse(Path(__file__).with_name("favicon.png"), media_type="image/png", headers={"cache-control": "public, max-age=86400"})

@mcp.custom_route("/health", ["GET", "HEAD"])
async def health(request):
    return PlainTextResponse("ok")


# Public, read-only and without cookies or sign-in, so the Host check meant for local servers is switched off.
app = mcp.streamable_http_app(stateless_http=True, json_response=True, max_request_body_size=65536,
                              transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))
# A second address for the same connector, for when a client keeps an old copy of the tool list for /mcp.
_main = next(r for r in app.routes if getattr(r, "path", "") == "/mcp")
app.router.routes.append(Route("/v1/mcp", endpoint=_main.endpoint, methods=_main.methods))

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")), access_log=False, log_level="warning")
