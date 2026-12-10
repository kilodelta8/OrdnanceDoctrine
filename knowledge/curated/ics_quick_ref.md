# NIMS / ICS Command Structure & Role Quick Reference

**Doctrine Alignment:** FEMA IS-100.C, IS-200.C, IS-700.B, IS-800.D, ICS 420-1 Field Operations Guide (FOG)
**OPSEC Reminder:** Keep unit-specific rosters, callsigns, and incident logs strictly in LUKS2-encrypted `/data/ordnance-local/`.

---

## 1. Core NIMS / ICS Management Characteristics

1. **Common Terminology:** Use plain language across agencies. Avoid agency-specific 10-codes, jargon, or non-standard acronyms on multi-agency tactical nets.
2. **Modular Organization:** Expand from the top down strictly as incident complexity requires. Only staff positions needed for the current Operational Period.
3. **Management by Objectives:** Establish measurable, achievable incident objectives for each Operational Period and track completion in the Incident Action Plan (IAP).
4. **Manageable Span of Control:** Optimal ratio is **1 supervisor to 5 subordinates** (acceptable operating range: **1:3 to 1:7**). Split into Branches, Divisions (geographic), or Groups (functional) before exceeding 1:7.
5. **Chain of Command & Unity of Command:** Every responder reports to **exactly one** ICS supervisor. Chain of command governs authority; Unity of Command eliminates conflicting orders.
6. **Unified Command (UC):** Used when multiple agencies hold jurisdictional or statutory authority. Participating Incident Commanders share a **single Incident Action Plan (IAP)**, common objectives, and a single Operations Section Chief without relinquishing agency legal authority.
7. **Accountability:** Mandatory check-in (ICS 211), resource tracking, assignment lists (ICS 204), and Activity Logs (ICS 214).

---

## 2. Command Staff vs. General Staff

### Command Staff (Reports Directly to Incident Commander)
| Role | Identifier | Primary Responsibilities |
| :--- | :--- | :--- |
| **Incident Commander (IC)** | IC | Overall incident authority, sets objectives/priorities, approves IAP and resource orders, and oversees responder safety. Performs all unstaffed functions until delegated. |
| **Public Information Officer** | PIO | Single point of contact for media and public warnings; coordinates with Joint Information Center (JIC); requires IC approval before release. |
| **Safety Officer** | SOFR | Monitors incident operations for hazards; holds **immediate emergency authority to stop or prevent unsafe acts** outside normal chain of command; prepares ICS 208 Safety Plan. |
| **Liaison Officer** | LOFR | Point of contact for Assisting and Cooperating Agencies (e.g., Red Cross, NGOs, State Defense Force LNO, AUXCOMM/ARES coordinators). |

### General Staff (Section Chiefs)
| Section | Chief | Core Function | Key Units / Branches |
| :--- | :--- | :--- | :--- |
| **Operations** | OSC | Executes tactical operations to achieve IAP objectives ("The Doers"). | Branches, Divisions (geographic), Groups (functional), Staging Areas, Air Ops |
| **Planning** | PSC | Collects/evaluates intel, tracks resources, develops IAP, demobilization ("The Thinkers"). | Resources Unit, Situation Unit, Documentation Unit, Demob Unit, Technical Specialists |
| **Logistics** | LSC | Provides facilities, services, equipment, food, medical, and **Communications** ("The Getters"). | **Service Branch** (Communications Unit / COML, Medical Unit, Food Unit); **Support Branch** (Supply, Facilities, Ground Support) |
| **Finance / Admin** | FSC | Tracks incident costs, procurement, timekeeping, compensation/claims ("The Payers"). | Time Unit, Procurement Unit, Compensation/Claims Unit, Cost Unit |

> **Where AUXCOMM Lives:** Auxiliary Communications operates inside the **Logistics Section -> Service Branch -> Communications Unit**, reporting to the **Communications Unit Leader (COML)**.

---

## 3. Standard ICS Facilities & Map Symbols

| Facility | Symbol | Purpose |
| :--- | :---: | :--- |
| **Incident Command Post (ICP)** | ICP | Field location for primary tactical-level on-scene command; only ONE ICP per incident. |
| **Staging Area** | S | Temporary holding location for available resources ready for deployment within **3 minutes**. |
| **Base** | B | Primary logistics and administrative support location (sleeping, maintenance, supply). |
| **Camp** | C | Satellite support locations providing food, water, rest, and sanitary services closer to the line. |
| **Emergency Operations Center (EOC)** | EOC | Off-scene strategic coordination, policy direction, resource acquisition, and multi-agency support (IS-700/IS-800). |

---

## 4. Operational Period Planning Cycle ("Planning P")

1. **Incident Occurs / Initial Response** -> Establish Command, size-up, document on **ICS 201 (Incident Briefing)**.
2. **Initial Unified Command Meeting** -> Align jurisdictional priorities and boundaries.
3. **IC / UC Objectives Meeting** -> Set measurable objectives for the upcoming Operational Period (typically 12 or 24 hours).
4. **Command & General Staff Meeting** -> Clarify roles, constraints, and support requirements.
5. **Preparing for Tactics Meeting** -> OSC drafts **ICS 215 (Operational Planning Worksheet)**; SOFR prepares **ICS 215A (Safety Analysis)**.
6. **Tactics Meeting** -> Validate resource assignments, communications coverage, and safety mitigations.
7. **Preparing for Planning Meeting** -> COML finalizes **ICS 205 (Incident Radio Communications Plan)** and **ICS 205A (Communications List)**.
8. **Planning Meeting** -> Formal approval of tactical plan, resource orders, and IAP components.
9. **IAP Prep & Approval** -> PSC assembles IAP; IC signs **ICS 202**.
10. **Operations Briefing** -> Distribute IAP and **ICS 205** to incoming shift supervisors; begin execution.

---

## 5. Essential ICS Forms Reference

| Form | Name | Owner | Tactical Usage & Cadence |
| :--- | :--- | :--- | :--- |
| **ICS 201** | Incident Briefing | Initial IC | Initial map/sketch, situation summary, current objectives, organization chart, and resource summary. Serves as the IAP during Operational Period 1. |
| **ICS 202** | Incident Objectives | PSC / IC | Concise measurable objectives and command emphasis for the Operational Period. |
| **ICS 205** | Incident Radio Communications Plan | COML | Authoritative channel/frequency assignment table (Zone, Function, Channel Name, RX/TX Freq, Tone/NAC, Mode, Remarks). **Never transmit off-plan without COML approval.** |
| **ICS 205A** | Communications List | COML | Non-radio contact directory (phone, satellite, Winlink addresses, Meshtastic node IDs, agency liaisons). |
| **ICS 213** | General Message | Any Staff | Formal written message requiring delivery, reply, and signature tracking across voice, Winlink, or tactical courier. |
| **ICS 214** | Activity Log | Every Unit / Individual | Chronological record of notable actions, personnel assigned, and time-stamped decisions. Legal and reimbursement record. |
| **ICS 309** | Communications Log | Radio Operator / AUXCOMM | Station-level log of all radio traffic sent and received (Time UTC/Local, From, To, Subject/ICS 213 #, Mode). |

---

## 6. Transfer of Command Checklist (Face-to-Face Preferred)

1. Incoming IC conducts full situation assessment with outgoing IC using **ICS 201** or current IAP.
2. Review current objectives, safety hazards, active tactical assignments, and uncommitted resources in Staging.
3. Review communications plan (**ICS 205**) and verify primary/alternate channels with COML.
4. Establish exact **effective time** of transfer.
5. Announce Transfer of Command clearly on Command and Tactical nets; log timestamp on **ICS 214**.
