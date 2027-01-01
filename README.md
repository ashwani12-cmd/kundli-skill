# Kundli: free Indian and Western astrology skill for Claude

Ask Claude in English, Hindi or Hinglish for:

**Indian (Jyotish)**

- Janam kundli with all 16 divisional charts (D1, D2, D3, D4, D7, D9, D10, D12, D16, D20, D24, D27, D30, D40, D45, D60), in North Indian and South Indian style
- A printable janam patrika page in English or Hindi
- Rashi, lagna, nakshatra, Vimshottari dasha, sade sati, manglik check
- Yogas with reasons, Ashtakavarga, Jaimini karakas and arudhas, Yogini dasha, planet strength (Vimshopaka)
- Gun milan out of 36
- Panchang: tithi, nakshatra, yoga, karana, choghadiya, hora, Abhijit, rahu kaal

**Western / American**

- Birth chart wheel: Sun, Moon, rising, Placidus houses, aspects and patterns
- Transits, progressions, solar return
- Couple compatibility (synastry)

**Love and couples** (18 and over)

- Printable couple report: both kundlis, gun milan, ten South Indian poruthams, synastry
- Marriage-favoured periods, how and where you may meet, tougher and easier phases

Positions are calculated, not guessed. The code runs without a network connection.

## Use it

**[Download kundli.skill](https://github.com/ashwani12-cmd/kundli-skill/raw/main/kundli.skill)**

Upload it where you manage your skills in Claude, then ask, for example:

> Meri kundli banao: 15 August 1990, 2:30 PM, Delhi

It also works from a terminal: `python3 kundli/scripts/kundli.py --help`

## Samples

In `samples/`, all with made-up birth details: a janam patrika, a Western chart, a couple report and a picture of all 16 divisional charts. Download the HTML files and open them in a browser.

![All 16 divisional charts](samples/all-16-charts.png)

## Method

Indian: Lahiri ayanamsa, whole-sign houses, mean Rahu and Ketu, 365.25-day dasha year. Western: tropical zodiac, Placidus houses, mean node. In 600 random charts (1930 to 2039), every position was within 0.4 arcminute of Swiss Ephemeris.

Traditions differ on some matching tables and dosha rules, so other sites can give slightly different scores.

Astrology is a traditional belief system, not a scientifically proven way to predict events. Don't use it in place of medical, legal or financial advice.

## Licence

MIT. Free to use, change and share. Includes [Astronomy Engine](https://github.com/cosinekitty/astronomy) by Don Cross, also MIT.
