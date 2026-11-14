# Decision log

Newest first. Each entry records what was decided, the alternatives, and why. This file is meant to be read in interviews.

---

## 2026-11-14: Kickoff decisions

### D9. Public demo shows pre-computed results; live runs need a password
- **Decision:** The public link shows stored shortlists and memos. Running a new thesis needs a password.
- **Why:** A public app connected to a paid API lets anyone spend my credit. Pre-computed results also make the demo fast and reliable.

### D8. No inventor names stored; company-level data only
- **Decision:** From patents we keep the applicant, title, dates and number, but not inventor names. No founder profiles.
- **Why:** GDPR. Inventor and founder names are personal data, and the use case doesn't need them. Data minimisation is the principle here, and it's an easy one to defend.

### D7. Python 3.12 for the project, not the installed 3.15
- **Decision:** Run the project on Python 3.12 in its own virtual environment.
- **Why:** 3.15 is very new. Libraries like Streamlit and pandas may not ship ready-made packages for it yet, and Streamlit Community Cloud only offers a fixed set of versions. 3.12 is mature and widely supported.
- **Open:** install method (`uv` or python.org), see SPEC §12.

### D6. Stack: Python + SQLite + Streamlit + Claude API, hosted on Streamlit Community Cloud
- **Alternatives considered:**
  - A Next.js/React web app: nicer UI, but much more code, and Jun doesn't read JavaScript.
  - n8n workflows: good for scheduled monitoring, weak for an interactive UI.
  - Postgres: unnecessary at this size.
- **Why:** Cheapest (€0 hosting), fastest to a clickable demo, and all in one language Jun can read.

### D5. Default AI model: Claude Opus 5.5, with the cheaper-model decision left to Jun
- **Why:** Start with the most capable model so memo quality isn't the bottleneck. Then compare Sonnet and Haiku on five real memos before deciding where cheaper is good enough.
- **Expected cost:** about $15–25 a month on Opus, $5–12 on Sonnet. Spending cap in the Anthropic Console.

### D4. Transparency is the core feature: an evidence table plus mandatory citations
- **Decision:** Every fact is stored with its source URL and retrieval date. The AI may only cite stored evidence, and uncited factual sentences are flagged.
- **Why:** This is the gap against black-box scores in commercial tools and against "just ask ChatGPT". It also enforces the project rule "no invented facts".

### D3. Concept chosen: Spin-out Scout (thesis → shortlist → first-screen memo)
- **Alternatives:**
  - Berlin signal digest: weakest. Press coverage arrives too late, and the job API is unofficial.
  - Inbound memo from a URL or deck: smallest, but easy to dismiss as "ChatGPT does this", and it covers screening, not sourcing.
- **Why:** Narrow niche, one workflow done end to end, and transparent. That covers all three ways a student project can stand out. The inbound memo becomes a cheap v2, because the memo writer is shared.

### D2. Rejected: discovering Berlin startups via the Handelsregister
- **Finding:** The register portal has no API or bulk download. Its terms cap automated use at 60 lookups an hour and it blocks IPs that go over. Startupdetector already sells "new German registrations → startup shortlist".
- **Why rejected:** It's both against the terms at scale and already commercialised. Grants and patents are open, official and often earlier signals.

### D1. Niche: European university spin-outs (DACH first), for VC analysts in general
- **Alternatives:**
  - Mongolia/Central Asia: real personal edge, but too few startups for a convincing demo.
  - Berlin pre-seed: crowded, and the key data source is blocked (see D2).
- **Why:** Open, structured data exists (CORDIS, EPO, EIC). Spin-outs show up in grant and patent records before they raise. And the deep-tech funds investing in them are a clear user group.
