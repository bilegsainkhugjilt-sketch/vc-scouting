# Progress

## Status (2026-11-14)
**Phase:** Week 1 (verify and set up) mostly done. **No features built yet.**

## Done
- Discovery, concept choice (Spin-out Scout), SPEC/DECISIONS/README, repo skeleton, first commit.
- Installed uv (package manager) and python.org **Python 3.12.10**. Created `.venv`, installed and pinned libraries, checked that they import (D13, D15).
- **EPO Deep Tech Finder checked and dropped:** no reuse licence stated, Dealroom-sourced data (D10).
- **CORDIS verified (CC BY 4.0) and downloaded:** Horizon Europe and Horizon 2020 CSVs, in `data/raw/cordis/` (git-ignored, re-downloadable).
- **EIC Accelerator found inside CORDIS:** no PDFs needed (D11).
- **Sector counts:** 1,211 DACH candidate companies.
- **Demo focus chosen:** research-backed AI startups, any sector: 337 candidates, 21 EIC Accelerator winners (D16).
- **Found noise in the SME flag**, so a startup-check step was added to the spec (D12).

## Next
- [ ] EPO OPS: Jun signed up on 2026-11-14 and is **waiting for EPO admin approval**. Once approved, put the key and secret in `.env`. Not blocking until week 3 (patents).
- [ ] Jun: decide on the Anthropic API account and spending cap (needed from week 2 for the startup check, about $6 on Opus 5.5 or $3 on Sonnet 5.5 for ~350 companies).
- [ ] Week 2: load CORDIS into SQLite, build the seed list and evidence table, first Streamlit page.

## Blockers
- None. (Smart App Control quirks solved: signed Python, pyarrow 25, `python -m` launches.)

## Notes
- GitHub repo: https://github.com/bilegsainkhugjilt-sketch/vc-scouting (**private**; make it public in week 7 for the demo). First push 2026-11-14.
- Before going public, re-read DECISIONS/PROGRESS for anything too personal (e.g. job-search details).
- Commits use Jun's GitHub noreply email (set only for this repo).
- `CLAUDE.md` is git-ignored on purpose (CV details). Jun decided to keep it private.
