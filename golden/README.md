# Golden set: how to label (about 45–60 minutes for the minimum of 15)

**Easiest way:** open the app and click **Label data** in the top bar. It shows one company at a time with the right links, gives you buttons for each answer, and saves into this folder's `golden_set.csv`. The rest of this page explains the rules, and how to use Excel instead.

`golden_set.csv` lists 25 companies. You check each one by hand, using only public sources, and fill in the
empty columns. Your labels become the "truth" the AI check is measured against: an accuracy number, and evidence
for choosing Opus or Sonnet.

**Do it before looking at the AI's verdict for that company in the app**, so your judgement stays independent.

## Columns you fill in

| Column | What to write | How to decide |
|---|---|---|
| `website_correct` | `yes` / `no` | Open `website_we_use`. Is it this company's own official site? |
| `is_startup` | `yes` / `no` / `unclear` | A young, independent, product-driven company aiming to grow fast and plausibly VC-fundable. **No** for consultancies, service firms, project offices, subsidiaries of larger groups, non-profits, established small businesses. |
| `ai_core` | `yes` / `no` / `unclear` | Is AI or machine learning central to the company's **own product**? Taking part in an AI research project is not enough. |
| `founded_year` | e.g. `2019`, or leave empty | Only if a source states it (imprint/"Impressum", about page, press). |
| `spinout_of` | e.g. `TU München`, or leave empty | Only if a source says it is a spin-off of that university or institute. |
| `source_urls` | links, separated by ` \| ` | Where you found the answers (about page, imprint, press article). Required for every label. |
| `notes` | free text | Anything odd: acquired, renamed, closed, unsure. |

## Rules
- **Unknown beats a guess**: leave a field empty, or write `unclear`.
- Use the company's own site, its imprint (Impressum), the CORDIS link and reputable press. No LinkedIn.
- Save as CSV (UTF-8). Excel: *File → Save As → CSV UTF-8*.

When you're done, run the quality report. It compares your labels with the AI's answers:

```bash
.venv\Scripts\python.exe -m spinout_scout.quality.report
```
