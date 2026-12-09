# AUXCOMM Field Operations & COML Integration Checklist

**Doctrine Alignment:** CISA Auxiliary Communications Field Operations Guide (AUXFOG), NIMS ICS Logistics Section
**OPSEC Reminder:** Populate local repeater frequencies, CTCSS tones, Winlink passwords, and operator callsigns ONLY in LUKS2-encrypted `/data/ordnance-local/`.

---

## 1. COML Check-In & Integration Protocol

AUXCOMM operators do **not** self-deploy. Upon activation by the requesting Emergency Management Agency (EMA) or State Defense Force signal element:

1. **Report to Staging / Check-In (ICS 211):** Present agency credentials, FCC license copy (if operating under Part 97), and FEMA IS-100/200/700/800 + AUXCOMM qualification records.
2. **Receive Briefing from COML / AUXC:**
   - Obtain current **ICS 205 (Incident Radio Communications Plan)** and **ICS 205A (Communications List)**.
   - Confirm assigned tactical callsign (e.g., *"Shelter Alpha"*, *"EOC Winlink 1"*) vs. FCC legal station ID requirement (identify with FCC callsign every 10 minutes and at end of transmission on Part 97 bands).
   - Confirm time standard: **UTC (Zulu)** for cross-jurisdiction HF/Winlink nets or **24-hour Local** as specified on ICS 205.
   - Verify EMCON / OPSEC guidance: Part 97 amateur transmissions are **unencrypted and public** — NEVER transmit PII, HIPAA patient names, law-enforcement tactical movements, or security vulnerabilities over unencrypted amateur radio.
3. **Open Station Logs Immediately:**
   - Start personal/unit **ICS 214 (Activity Log)**.
   - Start radio desk **ICS 309 (Communications Log)** with Station Name, Operator Callsign, Operational Period, and Tactical Net ID.

---

## 2. PACE Communications Planning Matrix

Every AUXCOMM link must establish **PACE** redundancy with the COML:

| Level | Meaning | Typical AUXCOMM Implementation |
| :---: | :--- | :--- |
| **P** | **Primary** | Agency LMR trunked/VHF repeater or local VHF/UHF FM voice + Winlink VARA FM gateway |
| **A** | **Alternate** | Simplex VHF/UHF tactical frequency (with cross-band relay if terrain-masked) or Meshtastic/LoRa local mesh |
| **C** | **Contingency** | HF NVIS (40m / 80m) voice (SSB) or Winlink VARA HF / ARDOP / JS8Call regional relay |
| **E** | **Emergency** | HF CW (narrowband Morse) on designated emergency frequency or physical courier with hardcopy **ICS 213** |

---

## 3. Directed Net Control Station (NCS) Scripts

### A. Opening a Directed Tactical Net
> *"Calling all stations on [Net Name / ICS 205 Channel]. This is [Tactical Call / FCC Call], Net Control for the [Incident Name] Auxiliary Communications Net. This is a **DIRECTED NET** — all traffic must pass through Net Control. Stations with **EMERGENCY** or **PRIORITY** traffic may break at any time by stating 'PRIORITY' or 'EMERGENCY' followed by their callsign. All stations on frequency, check in with tactical callsign, FCC callsign, location, and traffic status. Over."*

### B. Message Precedence Order
1. **EMERGENCY:** Immediate threat to life or critical safety. Clears the net instantly.
2. **PRIORITY:** Time-critical operational traffic (resource orders, shelter capacity crises, ICS 213 marked Priority).
3. **WELFARE:** Health-and-welfare inquiries (handled only after Emergency and Priority queues are clear).
4. **ROUTINE:** Administrative updates, weather observations, standard status reports.

### C. Closing / Transferring Net Control
1. Verify all pending **ICS 213** messages have confirmed receipts and are logged on **ICS 309**.
2. Pass active station roster, open priority tickets, and frequency anomalies to relieving NCS.
3. Announce: *"Net Control for [Net Name] is transferring from [Outgoing Call] to [Incoming Call] at [Time]. [Incoming Call], acknowledge receipt of net control. Over."*

---

## 4. Multi-Mode Transport Handoff (Voice -> Winlink -> Mesh -> CW)

### Voice to ICS 213 Written Record
- Always transcribe formal requests onto **ICS 213 (General Message)**.
- Read back critical numbers (quantities, grid coordinates, frequencies, dates) using ITU phonetics and digit-by-digit pronunciation (*"ONE-FOUR-SEVEN DECIMAL FIVE-TWO-FIVE"*).
- Record exact **Time Received**, **Sender**, **Recipient**, and **Relay Operator** on **ICS 309**.

### Winlink / VARA (Digital Store-and-Forward)
- Use built-in standard **ICS 213**, **ICS 205**, **ICS 309**, and **ARC Shelter Report** templates to keep payload size under 2 KB.
- When internet gateways (RMS) are down, switch to **Peer-to-Peer (P2P)** VARA HF (NVIS 80m/40m) or VARA FM (2m simplex) on the ICS 205 designated frequency.
- Keep attachments out of HF Winlink unless explicitly authorized by COML; plain-text ICS 213 XML/JSON transmits 10x faster under marginal SNR.

### Meshtastic / LoRa Tactical Mesh (Local Area)
- Role: Low-power situational awareness, GPS/MGRS position beacons, and short tactical text (< 200 bytes) around ICP, Staging, and Shelters.
- Configuration discipline:
  - Set `CLIENT` role for handhelds; reserve `ROUTER` strictly for high-elevation solar relay nodes (excess routers degrade airtime via collisions).
  - Verify channel preset (`LongFast` vs `MediumFast`), frequency slot, and encryption PSK match the ICS 205A mesh addendum.
  - Disable position broadcasting under EMCON or sensitive operations.

### CW (Morse Code) Last-Resort Handoff
- When voice SNR drops below +3 dB and digital modems fail to sync, **CW succeeds down to -15 dB SNR** at 5–20 watts QRP.
- Send ICS 213 fields compactly: `NR <msg#> <prec> <from> <to> <timeZ> BT <concise text> AR K`.
- Keep speed at **12–15 WPM** during stress/QRN; prioritize 100% copy on first pass over speed.

---

## 5. Field Power & Go-Kit Pre-Deployment Verification

- **Battery Budgeting:** Calculate `Amp-Hours = (RX_Amps * 0.8 + TX_Amps * 0.2) * Hours`. Plan for **72-hour autonomous operation** with LiFePO4 (12.8V nominal) + folding solar + MPPT charge controller (check for RF noise on 80m/40m before deployment!).
- **RF Grounding & Safety:** Keep VHF/UHF antennas clear of power lines (minimum 2x mast height clearance); verify SWR < 2.0:1 across all ICS 205 channels before full-power transmit.
- **OrdnanceOS Integration:**
  - Verify `wiki.ordnance.local` or `127.0.0.1:8088` loads Tier 0 Doctrine + interactive ICS forms.
  - Confirm **EMCON** state before enabling LAN hotspot (`10.88.0.1`).
  - Toggle **Red-Light Night Vision Mode** during nighttime field operations to preserve operator dark adaptation.
