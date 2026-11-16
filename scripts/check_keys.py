"""Setup check: are the keys in .env present, and do they work? Prints NO secrets.

Run from the project folder:
    .venv\\Scripts\\python.exe scripts\\check_keys.py

- EPO OPS: asks for a sign-in token (free) and reports whether it was granted.
- Anthropic: lists the available models (free: no text is generated, no tokens are used).
"""
import os
import sys
from pathlib import Path

import anthropic
import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
ok = True


def describe(name: str) -> str | None:
    value = (os.getenv(name) or "").strip()
    print(f"{name:20} {'set, length ' + str(len(value)) if value else 'MISSING'}")
    return value or None


print("== Keys in .env (values are never shown)")
epo_key, epo_secret = describe("EPO_OPS_KEY"), describe("EPO_OPS_SECRET")
claude_key = describe("ANTHROPIC_API_KEY")

print("\n== EPO Open Patent Services sign-in (free)")
if epo_key and epo_secret:
    r = httpx.post("https://ops.epo.org/3.2/auth/accesstoken", data={"grant_type": "client_credentials"},
                   auth=(epo_key, epo_secret), timeout=30)
    if r.status_code == 200 and r.json().get("access_token"):
        print(f"OK: token granted, valid for {r.json().get('expires_in', '?')} seconds")
    else:
        ok = False
        print(f"FAILED: HTTP {r.status_code}. Check that the Consumer Key and Secret were copied fully.")
else:
    ok = False
    print("SKIPPED: key or secret missing")

print("\n== Anthropic API key (free check: lists models, generates nothing)")
if claude_key:
    try:
        models = anthropic.Anthropic(api_key=claude_key).models.list(limit=5)
        print(f"OK: key accepted ({len(models.data)} models listed)")
    except anthropic.AuthenticationError:
        ok = False
        print("FAILED: key rejected. Was it copied fully, or has it expired?")
    except anthropic.APIConnectionError:
        ok = False
        print("FAILED: could not reach Anthropic (internet connection?)")
else:
    ok = False
    print("SKIPPED: key missing")

print("\nAll good." if ok else "\nSomething needs fixing (see above).")
sys.exit(0 if ok else 1)
