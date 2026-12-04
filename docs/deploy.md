# Putting scoured. online (free)

Two pieces, two free hosts:

| Piece | What it is | Host | Address you get |
|---|---|---|---|
| Landing page | `site/index.html`, a static page | Cloudflare Pages | `https://<name>.pages.dev` |
| The tool | `app/main.py`, a Streamlit app | Streamlit Community Cloud | `https://<name>.streamlit.app` |

The GitHub repository can **stay private**: Streamlit Community Cloud allows one private app per account, and
Cloudflare Pages' "direct upload" doesn't need the repository at all.

**The hosted tool never calls the Claude API.** It only shows results that are already in the demo database,
so no API key goes online and visitors can't run up costs. Do not add the Anthropic key to Streamlit's secrets.

---

## 1. Refresh the public data (free, 1 minute)

```powershell
.venv\Scripts\python.exe -m spinout_scout.demo
```

This writes `demo/scoured_demo.db` (~3.5 MB) from the working database: the 445 companies the tool lists,
their EU records, the latest checked AI answer, one-liners, sectors and funding. It leaves out copied website
text, quarantined records and costs, and removes person names (DECISIONS D56). Commit and push it.

When the working database (`data/spinout_scout.db`) isn't there, as on Streamlit's servers, the app opens
the demo copy automatically and runs in **public mode**: no "Label data" page.

To try public mode on your own laptop first:

```powershell
$env:SCOURED_DB = 'C:\vc-sourcing-tool\demo\scoured_demo.db'; .venv\Scripts\python.exe -m streamlit run app/main.py --server.port 8502
```

## 2. The tool on Streamlit Community Cloud (~10 minutes)

1. Go to share.streamlit.io and sign in with your GitHub account. Allow access to the repository when asked.
2. **Create app** → "Deploy a public app from GitHub":
   - Repository: your scoured repository, branch `main`
   - Main file path: `app/main.py`
   - App URL: pick a name, e.g. `scoured` → `https://scoured.streamlit.app`
   - Advanced settings → Python version **3.12**
3. Deploy. The first start installs the libraries from `requirements.txt` and takes a few minutes.
4. After step 3 below, come back to the app's **Settings → Secrets** and add one line, so the logo leads to the
   landing page:
   ```toml
   SCOURED_LANDING_URL = "https://<your-name>.pages.dev"
   ```
   (Streamlit passes top-level secrets to the app as environment variables.)

**Sleep:** a free app falls asleep after about 12 hours without visitors. The first visitor then sees a
"wake up" button and waits ~30 seconds. **Open the link yourself a few minutes before any demo or interview.**

## 3. The landing page on Cloudflare Pages (~10 minutes)

1. Rebuild the page so "Open the tool" points at the hosted tool:
   ```powershell
   .venv\Scripts\python.exe -m spinout_scout.site --tool-url https://scoured.streamlit.app
   ```
2. Go to dash.cloudflare.com, create a free account, then **Workers & Pages → Create → Pages →
   Upload assets** ("direct upload").
3. Name the project (e.g. `scoured` → `https://scoured.pages.dev`) and drag the whole `site` folder in.
   Deploy.
4. To update later: rebuild (step 1) and upload the folder again as a new deployment.

## 4. Optional: your own domain (paid, ask first)

A domain such as `scoured.vc` or `getscoured.com` costs roughly €10–40 a year. Cloudflare sells domains at cost
and connects them to Pages in a few clicks (Pages project → Custom domains). The tool keeps its
`*.streamlit.app` address; the landing page links to it, which is enough.

Button names on both sites change from time to time; if a step doesn't match what you see, the idea stays the
same (connect GitHub, pick `app/main.py`; upload the `site` folder).

## 5. Before sharing the link: checklist

- [ ] `python -m spinout_scout.demo` run after the latest checks, and the file pushed
- [ ] The landing page rebuilt with `--tool-url` and uploaded
- [ ] `SCOURED_LANDING_URL` set in Streamlit's secrets
- [ ] Open both links in a private browser window: logo → landing page, "Open the tool" → tool, no "Label data"
- [ ] Wake the tool before every demo
