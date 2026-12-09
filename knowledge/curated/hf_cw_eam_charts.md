# Tactical Signal, HF / CW / Prosigns, Q-Codes & Time Standard Charts

**Doctrine Alignment:** FM 6-02 (Signal Support to Operations), ATP 6-02.53 (Techniques for Tactical Radio Operations), ITU Radio Regulations

---

## 1. ITU Phonetic Alphabet & Numeral Pronunciation

| Letter | Phonetic | Morse (CW) | Letter | Phonetic | Morse (CW) |
| :---: | :--- | :---: | :---: | :--- | :---: |
| **A** | ALFA | `.-` | **N** | NOVEMBER | `-.` |
| **B** | BRAVO | `-...` | **O** | OSCAR | `---` |
| **C** | CHARLIE | `-.-.` | **P** | PAPA | `.--.` |
| **D** | DELTA | `-..` | **Q** | QUEBEC | `--.-` |
| **E** | ECHO | `.` | **R** | ROMEO | `.-.` |
| **F** | FOXTROT | `..-.` | **S** | SIERRA | `...` |
| **G** | GOLF | `--.` | **T** | TANGO | `-` |
| **H** | HOTEL | `....` | **U** | UNIFORM | `..-` |
| **I** | INDIA | `..` | **V** | VICTOR | `...-` |
| **J** | JULIETT | `.---` | **W** | WHISKEY | `.--` |
| **K** | KILO | `-.-` | **X** | X-RAY | `-..-` |
| **L** | LIMA | `.-..` | **Y** | YANKEE | `-.--` |
| **M** | MIKE | `--` | **Z** | ZULU | `--..` |

**Numerals:** `0` ZE-RO (`-----`), `1` WUN (`.----`), `2` TOO (`..---`), `3` TREE (`...--`), `4` FOW-ER (`....-`), `5` FIFE (`.....`), `6` SIX (`-....`), `7` SEV-EN (`--...`), `8` AIT (`---..`), `9` NIN-ER (`----.`).

---

## 2. Essential CW Prosigns & Tactical Procedure Signals

Prosigns are transmitted as a **single continuous character** without inter-letter spacing (denoted with angle brackets `< >`):

| Prosign | Morse Pattern | Meaning & Tactical Usage |
| :---: | :---: | :--- |
| `<AR>` | `.-.-.` | End of formal message / ICS 213 text block |
| `<AS>` | `.-...` | Wait / Stand by (follow with minutes if known) |
| `<BK>` | `-...-.-` | Break-in (pause to allow receiving station to interrupt or confirm) |
| `<BT>` | `-...-` | Separator / Double dash (separates header, body, and signature) |
| `<CT>` | `-.-.-` | Attention / Start of transmission (`KA`) |
| `<KN>` | `-.--.` | Go ahead — **named station ONLY** (directed net discipline) |
| `<SK>` | `...-.-` | End of contact / Clear (silent key / end of work) |
| `<SOS>` | `...---...` | International distress signal (grave and imminent danger ONLY) |
| `K` | `-.-` | Over — invitation to transmit (any station) |
| `R` | `.-.` | Roger — received complete and understood |
| `EEEEEEEE` | `........` | Error correction — disregard previous word and resend |

---

## 3. Operational Q-Codes (CW & Voice Reference)

| Code | As Question (`?`) | As Statement / Answer |
| :---: | :--- | :--- |
| **QRM** | Are you being interfered with? | I have man-made / adjacent-station interference (1–5) |
| **QRN** | Are you troubled by static? | I have atmospheric / lightning static noise (1–5) |
| **QRO** | Shall I increase transmitter power? | Increase transmitter power |
| **QRP** | Shall I decrease transmitter power? | Decrease power / Low-power operation (<= 5W CW, <= 10W SSB) |
| **QRQ** | Shall I send faster? | Send faster (WPM) |
| **QRS** | Shall I send more slowly? | Send more slowly (WPM) |
| **QRT** | Shall I stop sending? | Stop sending / Closing station |
| **QRU** | Have you anything for me? | I have **no** traffic for you |
| **QRV** | Are you ready? | I am ready to copy |
| **QRX** | When will you call me again? | Stand by; I will call you at [time/frequency] |
| **QRZ** | Who is calling me? | You are being called by [callsign] |
| **QSL** | Can you acknowledge receipt? | I acknowledge receipt (message confirmed) |
| **QSO** | Can you communicate with [call]? | Direct two-way communication established |
| **QSY** | Shall I change frequency to [freq]? | Change frequency to [freq] |
| **QTC** | How many messages do you have? | I have [N] formal messages (ICS 213) for you |
| **QTH** | What is your location? | My location is [MGRS / Grid Square / Site Name] |

---

## 4. HF Time & Propagation Standard Stations (WWV / WWVH / CHU)

Use these AM reference beacons to synchronize system clocks (critical for JS8Call/FT8/Winlink without GPS/NTP) and immediately diagnose HF band propagation:

| Station | Location | Frequencies (kHz) | Notes |
| :--- | :--- | :--- | :--- |
| **WWV** | Fort Collins, CO | `2500`, `5000`, `10000`, `15000`, `20000`, `25000` | Male voice UTC announcement on the minute; solar flux / K-index geophysical alert at **:18 past the hour**. |
| **WWVH** | Kekaha, Kauai, HI | `2500`, `5000`, `10000`, `15000` | Female voice UTC announcement; geophysical alert at **:45 past the hour**. |
| **CHU** | Ottawa, Canada | `3330`, `7850`, `14670` | Upper Sideband (USB) + carrier; English/French UTC time ticks; ideal Northeast NVIS gauge (`3330` / `7850`). |

---

## 5. HF NVIS, Emergency, Digital & Field Reference Frequencies

> **Note:** Always defer to the active incident **ICS 205**. The frequencies below are standard North American public reference watering holes for monitoring, propagation checks, and regional coordination.

### A. NVIS (Near Vertical Incidence Skywave — 0 to 400 Miles Regional Fill)
- **Daytime NVIS (40m / 60m):** `5330.5–5403.5 kHz` (60m USB channels 1–5) and `7000–7300 kHz` (40m LSB voice / CW / digital).
- **Nighttime NVIS (80m / 160m):** `3500–4000 kHz` (80m LSB voice / CW / digital; 80m shines after sunset when foF2 drops below 5 MHz).
- **Optimal NVIS Antenna Height:** Horizontal half-wave dipole at **0.15 to 0.25 wavelengths** above ground (~15–30 ft for 40m, ~25–45 ft for 80m).

### B. Standard Monitoring, Digital & Field Calling Frequencies (US Region 2)
| Band | Mode | Frequency (kHz) | Standard Reference Usage |
| :--- | :--- | :--- | :--- |
| **80m** | CW / JS8Call / LSB | `3578` (JS8) / `3583` (CW EmComm) / `3985` (Regional LSB) | Nighttime NVIS regional nets & digital |
| **60m** | USB / CW | Ch 1 `5330.5`, Ch 2 `5346.5`, Ch 3 `5357.0`, Ch 4 `5371.5`, Ch 5 `5403.5` (dial) | Interoperability (5 channels, USB dial = channel center - 1.5 kHz, 100W ERP max) |
| **40m** | CW / JS8Call / LSB | `7078` (JS8) / `7110` (IARU EmComm) / `7240–7290` (Regional LSB) | Primary daytime NVIS & POTA activity |
| **30m** | CW / JS8Call | `10130` (JS8) / `10116` (QRP CW) | Day/night regional & continental digital/CW (no voice) |
| **20m** | CW / JS8Call / USB | `14078` (JS8) / `14300` (Maritime Mobile / Intercon Net) / `14325` (Hurricane Watch Net) | Long-haul continental (> 400 miles) daytime links |
| **2m** | FM Simplex | `146.520 MHz` (National Simplex Calling), `146.550`, `146.580`, `147.520` | Local line-of-sight tactical simplex & cross-band relay |
| **70cm** | FM Simplex | `446.000 MHz` (National Simplex Calling) | Urban / short-range tactical voice & VARA FM simplex |

### C. Quick Field Antenna Formulas
- **Half-Wave Dipole (Total Length in Feet):** `L_ft = 468 / f_MHz` (each leg = `234 / f_MHz`)
- **Quarter-Wave Vertical Radiator (Feet):** `L_ft = 234 / f_MHz` (pair with 4+ elevated or ground radials of equal length)
- **Full-Wave Loop (Feet):** `L_ft = 1005 / f_MHz`
- **Coax Velocity Factor Check:** RG-58 / RG-213 (`0.66`), LMR-400 (`0.85`).
- **EAM / Readiness Tone Check (Receiver Only):** U.S. HFGCS primary USB voice frequencies (`4724`, `6739`, `8992`, `11175`, `13200`, `15016 kHz` USB) provide continuous global HF propagation benchmarks (receive-only).
