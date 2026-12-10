# Putting scoured. online (free, ~15 minutes)

Since D64 the public version is **one static website**: the front page and the web app in the `site/` folder,
both reading one data file. No server runs, nothing sleeps, and it loads instantly.

| Piece | What it is | Address |
|---|---|---|
| Front page | `site/index.html` | `https://<name>.pages.dev/` |
| The tool | `site/app/` (HTML, CSS, JavaScript) | `https://<name>.pages.dev/app/` |
| The data | `site/data/companies.json`, from the public demo copy | loaded by both |

**Nothing online calls the Claude API.** The site only shows results already in the data file, so no API key
goes online and visitors can't run up costs. The GitHub repository can **stay private**: Cloudflare Pages'
"direct upload" doesn't need it.

The Streamlit app (`app/main.py`) stays on your laptop as the back office: the "Label data" page, quick checks
while running the pipeline. It doesn't need hosting any more.

---

## 1. Build the site (free, 1 minute)

```powershell
.venv\Scripts\python.exe -m spinout_scout.site
```

One command: the data-quality gate, a fresh public copy of the data (`demo/scoured_demo.db`: person names
redacted, no copied web pages, DECISIONS D56), the web app's data file and the front page.

Look at it on your laptop first:

```powershell
.venv\Scripts\python.exe -m http.server 8600 --directory site
```

Then open http://localhost:8600 (front page) and http://localhost:8600/app/ (the tool). Opening `index.html`
by double-click doesn't work: browsers block loading the data file from a plain file.

## 2. Upload to Cloudflare Pages (~10 minutes, first time)

1. Go to dash.cloudflare.com and create a free account.
2. **Workers & Pages → Create → Pages → Upload assets** ("direct upload").
3. Name the project, e.g. `scoured` → `https://scoured.pages.dev`, and drag the whole `site` folder in. Deploy.
4. To update later: run step 1 again, then upload the folder again as a new deployment.

Button names change from time to time; the idea stays the same: upload the `site` folder as a static site.

**Alternative once the repository is public (week 3):** GitHub Pages can serve the `site` folder straight from
the repository (Settings → Pages). Free for public repositories, paid for private ones.

## 3. Optional: your own domain (paid, ask first)

A domain such as `scoured.vc` or `getscoured.com` costs roughly €10–40 a year. Cloudflare sells domains at cost
and connects them to Pages in a few clicks (Pages project → Custom domains).

## 4. Before sharing the link: checklist

- [ ] `python -m spinout_scout.site` run after the latest checks (the snapshot date shows on the front page)
- [ ] The `site` folder uploaded as a new deployment
- [ ] Open the link in a private browser window: front page → "Open the shortlist" → tool; open a company,
      download a memo, try "Overrule the AI", switch light/dark
- [ ] Once the repository is public: rebuild with `--github https://github.com/<you>/<repo>` so the header and
      footer link to the code
