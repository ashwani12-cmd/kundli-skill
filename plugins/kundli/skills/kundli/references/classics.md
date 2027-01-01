# Reading guide from the classical tradition

Open this for a full reading, or when asked where a rule comes from. Contents: texts, how to weigh a chart, planets, houses, signs, nakshatras, yogas, dashas, Ashtakavarga, Jaimini, muhurta and prashna.

## The texts, honestly dated

| Text | Traditionally by | What it gives | Date |
|---|---|---|---|
| Vedanga Jyotisha | Lagadha | Calendar and ritual timing, not birth charts | Disputed: proposals run from about 1400 BCE to the last centuries BCE |
| Yavanajataka | Sphujidhvaja | Early Sanskrit birth-chart astrology with Greek influence | Long given as 270 CE, now disputed |
| Brihat Jataka | Varahamihira | Compact classic on birth charts | 6th century CE |
| Saravali | Kalyanavarma | Detailed planet and yoga results | Medieval |
| Brihat Parashara Hora Shastra | Parashara | Vargas, dashas, Ashtakavarga, the base of most practice today | Attributed to a sage; the surviving version was compiled later and its age is uncertain |
| Jaimini Sutras | Jaimini | Chara karakas, arudhas, sign aspects | Uncertain |
| Phaladeepika | Mantreshvara | Clear practical results | Late medieval |

The tradition is very old; an exact "this rule is 2000 years old" claim usually can't be supported. Name a text only when you are sure the idea is in it. Never invent a verse, a verse number or a Sanskrit quotation.

## How to weigh a chart

1. Lagna, its lord, and the Moon: the base. Strong ones lift everything else.
2. For any topic, look at three things: the house, its lord, and the natural significator. Two or more agreeing is a real signal; one alone is weak.
3. Check the same topic in its divisional chart. Support there strengthens it, conflict softens it.
4. Dasha says when. A promise shows in the period of a planet tied to it.
5. Transits only trigger what the dasha allows. Saturn and Jupiter matter most.
6. Whether a planet is helpful depends on the houses it rules (`rules_houses`), not just on being a natural benefic or malefic. Lords of 1, 5 and 9 help; lords of 3, 6 and 11 strain; 8 and 12 depend on the rest.
7. Contradictions are normal. State both sides.

## Planets

| Planet | Stands for | Strong | Strained |
|---|---|---|---|
| Sun | self, father, authority, vitality | leadership, clarity | pride, friction with authority |
| Moon | mind, mother, public | warmth, memory | restlessness |
| Mars | drive, siblings, land, engineering | courage, skill | haste, quarrels |
| Mercury | speech, study, trade | analysis, wit | scattered effort |
| Jupiter | wisdom, children, teachers | judgement, generosity | overconfidence |
| Venus | love, art, comfort | charm, taste | indulgence |
| Saturn | work, time, discipline | endurance | delay, heaviness |
| Rahu | ambition, the foreign, technology | bold originality | obsession |
| Ketu | detachment, insight | depth, research | withdrawal |

## Houses

1 self, body · 2 money, speech, family · 3 courage, siblings, writing · 4 home, mother, schooling · 5 children, intellect, romance · 6 work, debt, rivals · 7 spouse, partnership · 8 change, inheritance, research · 9 fortune, father, higher study, dharma · 10 career, standing · 11 income, friends · 12 expense, foreign places, retreat

Angles (kendra) 1, 4, 7, 10 · Trines (trikona) 1, 5, 9 · Difficult (dusthana) 6, 8, 12 · Improving with time (upachaya) 3, 6, 10, 11

## Signs

Fire (Aries, Leo, Sagittarius) acts · Earth (Taurus, Virgo, Capricorn) builds · Air (Gemini, Libra, Aquarius) thinks · Water (Cancer, Scorpio, Pisces) feels. Movable starts, fixed holds, dual adapts.

## Nakshatras and their deities

Ashwini: Ashvins · Bharani: Yama · Krittika: Agni · Rohini: Prajapati · Mrigashira: Soma · Ardra: Rudra · Punarvasu: Aditi · Pushya: Brihaspati · Ashlesha: Nagas · Magha: Pitrs · Purva Phalguni: Bhaga · Uttara Phalguni: Aryaman · Hasta: Savitar · Chitra: Tvashtar · Swati: Vayu · Vishakha: Indra and Agni · Anuradha: Mitra · Jyeshtha: Indra · Mula: Nirriti · Purva Ashadha: Apas · Uttara Ashadha: Vishvedevas · Shravana: Vishnu · Dhanishta: Vasus · Shatabhisha: Varuna · Purva Bhadrapada: Aja Ekapada · Uttara Bhadrapada: Ahirbudhnya · Revati: Pushan

(Some texts swap Bhaga and Aryaman.)

## Yogas the script finds

| Yoga | Traditional sense |
|---|---|
| Ruchaka, Bhadra, Hamsa, Malavya, Shasha | The five Mahapurushas: Mars courage, Mercury intellect, Jupiter wisdom, Venus grace, Saturn authority |
| Gajakesari | Good name, sound judgement |
| Budha-Aditya | Intelligence; very common |
| Sunapha, Anapha, Durudhara | Support around the Moon: self-made means, good bearing, both |
| Kemadruma | Feeling unsupported; nearly always cancelled by something |
| Raja, Dharma-Karmadhipati | Rise in position, when the two lords are strong and their dasha runs |
| Dhana | Earning power |
| Harsha, Sarala, Vimala | Gain out of difficulty |
| Neecha Bhanga | Early weakness that turns into strength |
| Parivartana | Two houses tied together |

Most charts have several yogas. Weigh them by the strength of the planets and whether their dasha falls in working life. Don't announce a yoga as a guarantee.

## Dashas

Read a period through: the houses the planet rules, where it sits, its strength, and what joins or aspects it. Then the antardasha lord's place counted from the mahadasha lord: 6, 8 or 12 away tends to friction, angles and trines to flow. Yogini dasha (36-year cycle) is a second opinion; agreement between the two is worth mentioning.

## Ashtakavarga

`sarva` lists points per sign starting from Aries; the total is always 337, so about 28 is average. Signs at 30 or more take transits well, at 25 or fewer less so. Saturn or Jupiter crossing a high sign tends to go better.

The Moon's and Venus's tables exist in two versions. This uses the more widely printed one; the total is the same, but single signs can differ by a point from other software.

## Jaimini

Atmakaraka is the planet furthest through its sign: the main theme of the life. Darakaraka describes the partner, Amatyakaraka the work. Karakamsa is the Atmakaraka's navamsa sign. Arudha Lagna (A1) is how the world sees the person; A7 is how relationships appear; Upapada (A12) relates to marriage. The script uses seven karakas and single lords (Mars for Scorpio, Saturn for Aquarius); some schools use eight, or add Ketu and Rahu as co-lords.

## Muhurta and prashna

**Muhurta (choosing a time):** run `panchang` for each candidate day. Prefer waxing Moon and Shubh, Labh, Amrit or Char choghadiya. Avoid Rahu Kaal, Vishti (Bhadra) karana, Amavasya and the 4th, 9th and 14th tithis. Abhijit is generally good, and is skipped on Wednesdays. For weddings or griha pravesh, families usually follow their own regional panchang and priest, so call this a shortlist.

**Prashna (a question with no birth data):** run `chart` for the moment and place of asking. Lagna is the asker, the house of the topic is the matter, and the Moon shows how it moves. One reading per question.
