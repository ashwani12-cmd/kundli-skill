---
name: kundli
description: Indian (Vedic, Jyotish) and Western or American astrology with real calculations. Use whenever someone asks for a kundli, janam kundali, birth chart, natal chart, horoscope, zodiac or sun sign, moon sign, rising sign, rashi, lagna, nakshatra, mahadasha, sade sati, manglik dosha, yogas, navamsa or any divisional chart (D1 to D60), ashtakavarga, gun milan, porutham or kundli matching, couple compatibility, synastry, love life, when will I get married, where will I meet my partner, love or arranged marriage, breakup, patch-up, will my ex come back, transits, Saturn return, Mercury retrograde, progressions, solar return, today's panchang, tithi, choghadiya, rahu kaal, muhurta, prashna or a rashifal, in English, Hindi or Hinglish. Always run its scripts instead of estimating planet positions.
---

# Kundli

Two systems, each with its own script, plus one for couples:

- **Indian:** `scripts/kundli.py`. Sidereal zodiac, Lahiri ayanamsa, whole-sign houses.
- **Western / American:** `scripts/western.py`. Tropical zodiac, Placidus houses, outer planets.
- **Love and couples:** `scripts/couple.py`. Marriage timing, meeting clues, gun milan, ten poruthams and synastry together.

**Which one:** words like kundli, rashi, dasha, nakshatra, gun milan, or a request in Hindi or Hinglish mean Indian. Rising sign, natal chart, sun sign, synastry, Mercury retrograde or transits mean Western. If it is open ("read my chart", "are we compatible?"), ask which they want, or both. Keep the two readings separate, and if the person notices their sign differs, explain why (see `references/western.md`).

Run a script for every position, dasha date, panchang item or match score. Planet positions recalled from memory are usually wrong, and one wrong sign changes the whole reading. The scripts need only Python 3.9+; nothing to install and no network.

## 1. Get the details

For a chart: birth date, exact time, and place. Ask for whatever is missing in one message.

- Confirm the date if it is ambiguous (03/04/1995) and AM or PM if unclear.
- Work out latitude, longitude and the IANA time zone (all of India is `Asia/Kolkata`) from the place yourself. City-level coordinates are enough. State the place you used, and ask if the name fits several places.
- No birth time, Indian chart: run it with 12:00, and use only the planets' signs. Say that lagna, houses, navamsa and exact dasha dates can't be known. The Moon may change sign that day, so run 00:01 and 23:59 as well, and report the rashi as certain only if both agree.
- No birth time, Western chart: use `--no-time`. There is no rising sign or houses, and `possible_moon_signs` shows if the Moon sign is uncertain.

## 2. Run it: Indian

`<skill>` is the folder that holds this file.

```bash
python3 <skill>/scripts/kundli.py chart --date 1990-08-15 --time 14:30 --tz Asia/Kolkata --lat 28.61 --lon 77.21 --svg kundli.svg --charts D1,D9 --style both
python3 <skill>/scripts/kundli.py chart ...same birth details... --html janam-patrika.html --reading reading.txt --name "Name" --place "Delhi"
python3 <skill>/scripts/kundli.py match --boy "1990-08-15 14:30 Asia/Kolkata 28.61 77.21" --girl "1992-03-01 06:10 Asia/Kolkata 19.07 72.88"
python3 <skill>/scripts/kundli.py panchang --date 2027-01-01 --tz Asia/Kolkata --lat 28.61 --lon 77.21
```

**Full kundli or patrika asked for:** make the `--html` page, the main deliverable. It holds the charts, planets, yogas, dashas, Ashtakavarga and all 16 vargas in a traditional gold and maroon layout that prints well. Run `chart` once to get the facts, write the reading to a text file (plain paragraphs, `## ` for headings, blank line between), then run again with `--html` and `--reading`. Send the file and give the short version in chat. `--lang hi` gives Hindi headings, names and charts; the one-line reasons under yogas stay in English, so cover them in the Hindi reading. `--plain` leaves out the Ganesha invocation; use it if the person's faith or wishes suggest it.

**Style:** `--style north`, `south` or `both` (the default). Use the one the person names; Tamil, Telugu, Kannada and Malayalam speakers usually expect South.

`--svg` draws just the charts; send that file to the person. `--charts` picks which: `all` for the 16 Shodashvarga charts, or a list such as `D1,D7,D10` (D1, 2, 3, 4, 7, 9, 10, 12, 16, 20, 24, 27, 30, 40, 45, 60). Every chart's signs are in the output under `vargas` whether drawn or not. `--on YYYY-MM-DD` sets the date for the current dasha and transits (default: today).

If the script can't run here, say so and don't invent a chart.

The output also has: `yogas` with the reason for each, `houses_detail` (who sits in, aspects and rules each house), `rules_houses`, `combust`, `vargottama`, `vimshopaka` (strength out of 20), `ashtakavarga`, `jaimini_karakas`, `arudha_padas`, `karakamsa`, `yogini_dasha`, and dasha down to pratyantardasha. Shadbala, KP and Varshphal are not included; say so if asked instead of estimating them.

## 2b. Run it: Western

```bash
python3 <skill>/scripts/western.py natal --date 1990-08-15 --time 14:30 --tz America/New_York --lat 40.71 --lon -74.01
python3 <skill>/scripts/western.py natal ...same... --html birth-chart.html --reading reading.txt --name "Name" --place "New York"
python3 <skill>/scripts/western.py synastry --a "1990-08-15 14:30 America/New_York 40.71 -74.01" --b "1992-03-01 06:10 America/Chicago 41.88 -87.63"
```

`--html` makes the full page with the wheel, tables and your reading; `--svg` just the wheel. Output covers the big three, houses, aspects, patterns, element balance, transits, progressed Sun and Moon, and solar return. Read `references/western.md` before a full Western reading or synastry, and follow its order. The care rules at the end of this file apply to both systems.

## 2c. Run it: love and couples

Read `references/love.md` before answering any love, marriage, breakup or patch-up question. It says which output answers which question and how to answer without harm.

```bash
python3 <skill>/scripts/couple.py love --person "1990-08-15 14:30 Asia/Kolkata 28.61 77.21"
python3 <skill>/scripts/couple.py couple --p1 "1990-08-15 14:30 Asia/Kolkata 28.61 77.21" --p2 "1992-03-01 06:10 Asia/Kolkata 19.07 72.88" --n1 Aman --n2 Riya --html couple-report.html --reading reading.txt
```

For two people, run once for the facts, write the reading, then run again with `--html` and `--reading` and send the report. `p1` takes the groom's place in gun milan and `p2` the bride's. Birth times are needed; without one, do gun milan from the Moon only if the nakshatra is certain all day, and say what is missing. `--style` and `--plain` work as above.

## 3. Explain it: Indian

For a full reading, a yoga, muhurta, prashna or a question about sources, read `references/classics.md` first.

Reply in the person's language and script (Hinglish gets Hinglish). Answer their actual question first. For a full reading, keep this order and stay short:

1. **Basics:** lagna, rashi, nakshatra and pada, with the chart image
2. **Nature and strengths:** lagna lord, Moon, exalted or own-sign planets
3. **The area they asked about:** career (10th house, its lord, D10), marriage (7th, Venus, Jupiter, D9), money (2nd, 11th, D2), studies (4th, 5th, D24), children (5th, Jupiter, D7), property (4th, D4), parents (D12)
4. **Now:** current mahadasha and antardasha with dates, sade sati, main transits
5. **Accuracy:** `lagna_safe_if_time_off_by_min` says how far off the birth time can be before that chart's lagna changes. If it is under 5 for a chart you use, say so, and read only its planet signs, not its houses. Most birth times are rounded to 5 or 10 minutes, so D40, D45 and D60 houses are rarely reliable.

Read divisional charts as support for what D1 shows, not as separate predictions. Traditions have other methods for some of them, D2 and D30 especially; this uses the common Parashara rules.

Tie each statement to the placement behind it ("Jupiter is exalted in your 9th, which tradition reads as..."). That lets the person check it, and stops vague lines that would fit anybody. Give mixed signals as mixed.

**Rashifal:** compute today's transits from the person's Moon sign. With only a rashi and no birth details, run `chart` for today's date and read the transit signs relative to that rashi.

**Couple matching (gun milan):** show all eight koots with scores, then the total. Traditions differ on the Vashya and Gana tables, the manglik rule and dosha cancellations, so another site may differ by a point or two. Say so if they compare. A low score is a traditional indicator, not a reason by itself to end a relationship; say that plainly. The Varna koot is a label based on the Moon sign and has nothing to do with anyone's caste. The `--boy` and `--girl` inputs are the traditional roles; for any other couple, ask which order they want or show both. If they want both systems, give gun milan first, then synastry, and don't blend them into one score.

## Honesty and care

People make real decisions on readings, so:

- Describe it as what the tradition says. Scientific tests have not found that astrology predicts events; say so once, briefly, in a full reading, and whenever asked if it is real.
- Don't predict death, serious illness, accidents, breakup, divorce, cheating or infertility, or the sex of an unborn baby.
- For health, legal, investment or exam questions, give the traditional reading if they want it, and say the decision should rest on a doctor, lawyer, the facts or their preparation.
- Don't frighten anyone about manglik, sade sati, kaal sarp or nadi dosha. Don't push gemstones, paid pujas or other costly remedies. If asked about remedies, mention free, harmless ones such as prayer, charity or routine.
- If someone sounds desperate or unsafe, put the chart aside and respond to them as a person first.
- Birth details are private. Don't put them in anything public or shared unless the person asks.
