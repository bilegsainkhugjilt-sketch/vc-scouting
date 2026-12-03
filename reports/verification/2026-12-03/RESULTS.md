# Independent verification: results (3 Dec 2026)

**Checker:** a different AI model, with web access, given only `verification_pack.md` (no answer key).
**Sample:** random (seed 2026) from the 281 companies checked under the current rules. Part A: 30 statements;
Part B: 15 companies judged blind (6 shortlisted, 5 rejected, 4 unclear by the tool).
Every disagreement below was reviewed by hand against the sources before counting it.

## Headline numbers

| Test | Result |
|---|---|
| Statements the source supports (Part A) | **26 of 30 fully, 4 partly, 0 not supported** |
| After review of the 4 "partly" | 2 real wording issues, 2 where the checker agrees in substance |
| Shortlist decision (startup **and** AI core), Part B | **agreed on 14 of 15** |
| Shortlisted companies the checker also shortlisted | **5 of 6** (Gridhound, Onlim, Multiwave, Synthara, QuantPi) |
| Rejected companies the checker would have shortlisted | **0 of 9** |
| Websites correct (Part B) | **11 of 15** |

## What the tool got wrong (2 real problems)

1. **One false positive on the shortlist: cogvis (B14).** The tool said "startup: yes", but Austria's company
   register shows cogvis was founded in **2007**, so it isn't a young company. The tool's own reasoning had
   flagged that "the sources give no founding date", and it still answered yes instead of "unclear".
   *Lesson:* when no source shows the company is young, "startup: yes" should not be allowed.
2. **Wrong websites for 4 of 15 companies.**
   - Three came from our free domain guessing, which matched **a different company with the same name**:
     quantis.ch (a different Quantis), partec.de (a metal-coating firm, not ParTec AG), and digitalworx.com
     (a US agency, not Digital Worx Stuttgart).
   - The fourth is a typo in the official EU record itself ("lead-disocvery.de").
   - *Good news:* in all four cases the tool answered **"unclear"** rather than inventing a verdict, so none
     reached the shortlist.
   - *Lesson:* a name match is not enough; the site must also show the company's city.

## Where the checker was stricter, or used more sources

- **Wording (A01, A07):** two statements claimed slightly more than the page says.
  - A01: "set up by the sister company"; the page says development was separated from the sister company's production.
  - A07: "points to an independent company" is a judgement but was labelled "stated".
  - Both are fair criticisms of wording, not of facts.
- **Checker misreads (A18, A25):**
  - A18: the checker confirms exactly what the statement says (taking part in an AI project doesn't make AI the product).
  - A25: it reads "no funding details" as "no EU funding". The tool meant company financing, which the checker also found nothing about.
- **"Unclear" vs a firm answer (B05, B12, B15):**
  - The tool reads only the homepage and about page. The checker also used product pages, other domains and business registers.
  - Two cases: Pessl (iSCOUT) and Amorph (airport forecasting) use AI in one product line, where the tool said "unclear". Both are established companies, so the shortlist decision doesn't change.

## Fixes this points to

1. **Website check:** require the company's city (or postcode) on the site, not just its name; re-check
   the ~140 guessed websites for free and re-run the startup check only where the site changes.
2. **Age check before "startup: yes":** when no founding year is found, look it up (company registers or a
   small web search) or answer "unclear". Applies first to the 19 shortlisted companies.
3. **Wording:** a statement that mixes a fact and a judgement is labelled "inferred".

*Honest caveat:* the checker is also an AI model and can be wrong (see A18, A25). This is a strong signal,
not ground truth; Jun's own hand labels (golden set) remain the reference.

## Fixes applied the same day (D47, D48)

- **Websites:** every site behind a verdict was re-checked for the company's city, and the 59 without one were compared
  with the EU record by an identity check. 15 belonged to someone else (including all 4 found here); their verdicts were
  withdrawn and the addresses blocked. A new search found 7 real sites; the re-checks agree with this checker
  (ParTec, Digital Worx, Lead Discovery Center: not startups).
- **Age:** "startup: yes" now needs a verified founding year of 2014 or later. cogvis (2007) and SimScale (2012) left
  the shortlist; 13 remain, each with a verified year; 4 are "unclear" because their year couldn't be verified.
- **Totals now:** 293 checked, 13 shortlisted, 34 unclear, 246 not a fit. Cost of the fixes: $6.43.
