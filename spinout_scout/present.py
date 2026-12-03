"""Presentation helpers: turn raw database values into readable text for the app.

Kept separate from the Streamlit page so they can be tested on their own.
"""
import re
from collections import Counter

# Legal forms and particles that have a fixed spelling when we fix ALL-CAPS names
_FIXED = {"GMBH": "GmbH", "MBH": "mbH", "AG": "AG", "SA": "SA", "SARL": "Sàrl", "SE": "SE", "KG": "KG",
          "UG": "UG", "CO.KG": "Co.KG", "CO.": "Co.", "CO": "Co", "OG": "OG", "EV": "e.V.", "E.V.": "e.V.",
          "GMBH,": "GmbH,", "AI": "AI", "IT": "IT", "EU": "EU", "IOT": "IoT", "TU": "TU", "ETH": "ETH",
          "EPFL": "EPFL", "KIT": "KIT", "RWTH": "RWTH", "FUR": "für", "UND": "und", "ZU": "zu", "DER": "der",
          "DES": "des", "FUER": "für", "AND": "and", "OF": "of", "FOR": "for"}
_SMALL = {"für", "und", "zu", "der", "des", "and", "of", "for"}

COUNTRY_NAMES = {"DE": "Germany", "AT": "Austria", "CH": "Switzerland"}


def pretty_name(raw: str | None) -> str:
    """'CODASIP GMBH' -> 'Codasip GmbH'. Names that already use mixed case are left alone."""
    if not raw:
        return ""
    raw = " ".join(raw.split())
    if any(c.islower() for c in raw):
        return raw  # e.g. 'RealWear Switzerland AG': the company wrote it this way, keep it
    words = []
    for i, word in enumerate(raw.split(" ")):
        fixed = _FIXED.get(word.upper())
        if fixed and not (i == 0 and fixed in _SMALL):
            words.append(fixed)
        else:
            # Capitalise each part of hyphenated or dotted words: 'FORSCHUNGS-' -> 'Forschungs-'
            words.append(re.sub(r"[A-Za-zÀ-ÿ]+", lambda m: m.group(0).capitalize(), word.lower()))
    return " ".join(words)


_LEGAL_TAIL = re.compile(r"\s+(GmbH|mbH|AG|SA|Sàrl|SE|KG|UG|OG|Co\.KG|e\.V\.)(\s.*)?$")


def brand_name(raw: str | None, *texts: str | None) -> str:
    """'ENLITEAI GMBH' + its homepage title 'FLEX by EnliteAI Energy' -> 'EnliteAI'.

    CORDIS stores many names in capitals, so 'ENLITEAI' alone would become 'Enliteai'. The company's
    own texts (page titles, description) show how it writes its name: we take the most frequent
    spelling found there that isn't ALL CAPS. Web addresses ('simscale.com') don't count.
    """
    short = _LEGAL_TAIL.sub("", pretty_name(raw))
    if not short:
        return ""
    words = r"[\s:\-]?".join(re.escape(w) for w in short.split())
    pattern = re.compile(rf"(?<![\w./@]){words}(?![\w]|\.\w)", re.IGNORECASE)
    # isinstance: pandas passes missing text as NaN (a float), not None
    seen = Counter(m.group(0) for t in texts if isinstance(t, str) for m in pattern.finditer(t))
    for spelling, _ in seen.most_common():
        if spelling != spelling.upper():
            return spelling
    return short


def full_name(raw: str | None, *texts: str | None) -> str:
    """Like brand_name, but keeps the legal form: 'QUANTPI GMBH' -> 'QuantPi GmbH' (for the analyst tool)."""
    legal = _LEGAL_TAIL.search(pretty_name(raw))
    return brand_name(raw, *texts) + (legal.group(0) if legal else "")


def fmt_eur(amount: float | None) -> str:
    """25199531 -> '€25.2M', 330681 -> '€331k', 0/None -> '–'."""
    if not amount:
        return "–"
    if amount >= 1_000_000:
        return f"€{amount / 1_000_000:.1f}M"
    if amount >= 1_000:
        return f"€{amount / 1_000:.0f}k"
    return f"€{amount:.0f}"


def cite(numbers: list[int], max_shown: int = 4) -> str:
    """[3, 4, 5, 9] -> '3–5, 9': compact footnote markers.

    Long runs are shortened so a sentence doesn't end in '1–116': [1..116] -> '1–4 …'
    (the full list is right below under the same heading).
    """
    if not numbers:
        return ""
    numbers = sorted(set(numbers))
    if len(numbers) > max_shown:
        return cite(numbers[:max_shown], max_shown) + " …"
    parts, start, prev = [], numbers[0], numbers[0]
    for n in numbers[1:] + [None]:
        if n is not None and n == prev + 1:
            prev = n
            continue
        parts.append(str(start) if start == prev else f"{start}–{prev}")
        if n is not None:
            start = prev = n
    return ", ".join(parts)


_EIC_RE = re.compile(r"EIC Accelerator funding for (.+) \((\d{4})–(\d{4})\)")
_UNI_RE = re.compile(r"Worked with (.+) on an EU research project")
_GRANT_RE = re.compile(r"\((?:HORIZON|H2020), (\d{4})–")


def pretty_fact(value: str) -> str:
    """Fix ALL-CAPS university names inside a stored fact, for display only (the stored text stays as is)."""
    m = _UNI_RE.search(value or "")
    return value.replace(m.group(1), pretty_name(m.group(1))) if m else (value or "")


def memo_lede(name: str, facts: list[dict]) -> list[tuple[str, str]]:
    """Build the profile's opening sentences from numbered evidence facts.

    `facts` = evidence rows in display order, each with 'n' (footnote number), 'claim_type'
    and 'value'. Returns (sentence, footnote markers) pairs. Every sentence only restates
    stored facts, so every sentence carries footnotes.
    """
    grants = [f for f in facts if f["claim_type"] == "eu_grant"]
    eic = [f for f in facts if f["claim_type"] == "eic_accelerator"]
    unis = [f for f in facts if f["claim_type"] == "university_partner"]
    out = []
    if grants:
        years = [int(m.group(1)) for f in grants if (m := _GRANT_RE.search(f["value"]))]
        since = f" since {min(years)}" if years else ""
        plural = "project" if len(grants) == 1 else "projects"
        out.append((f"{name} has taken part in {len(grants)} EU-funded research {plural}{since}.",
                    cite([f["n"] for f in grants])))
    if eic:
        m = _EIC_RE.search(eic[0]["value"])
        what = f" for {m.group(1)} ({m.group(2)}–{m.group(3)})" if m else ""
        out.append((f"It won EIC Accelerator funding{what}, the EU's main programme for startups.",
                    cite([f["n"] for f in eic])))
    if unis:
        names = [pretty_name(m.group(1)) for f in unis if (m := _UNI_RE.search(f["value"]))]
        including = f", including {' and '.join(names[:2])}" if len(names) > 1 else (
            f": {names[0]}" if names else "")
        plural = "university" if len(unis) == 1 else "universities"
        out.append((f"It has worked with {len(unis)} {plural} on EU research{including}.",
                    cite([f["n"] for f in unis])))
    return out


# ---------------------------------------------------------------- plain-language view (D40)
def first_sentence(text: str | None) -> str:
    """The list's one-liner: the first sentence of the AI's (verified) description, without brackets.
    'QuantPi sells a platform that tests AI systems (LLMs, RAG) before deployment. It reports ...'
    -> 'QuantPi sells a platform that tests AI systems before deployment.'"""
    text = text if isinstance(text, str) else ""  # pandas passes missing text as NaN
    text = re.sub(r"\s*\([^)]*\)", "", text.strip())
    m = re.match(r"(.+?[.!?])(?=\s+[A-Z]|$)", text)
    return (m.group(1) if m else text).strip()


def short_org(name: str | None, limit: int = 40) -> str:
    """'CISPA - Helmholtz Center for Information Security and Saarland University' -> 'CISPA';
    'German Research Center for Artificial Intelligence (DFKI)' -> 'DFKI'."""
    name = (name or "").strip()
    acronym = re.search(r"\(([A-Z]{2,})\)", name)
    if acronym:
        return acronym.group(1)
    name = re.split(r"\s+[-–]\s+|,|;", name)[0].strip()
    return name if len(name) <= limit else name[:limit].rsplit(" ", 1)[0] + "…"


def _lower_first(text: str) -> str:
    text = first_sentence(text).rstrip(".")
    return text[:1].lower() + text[1:] if text[:2] != text[:2].upper() else text


def why_items(res: dict, facts: list[dict], eic: bool) -> tuple[str, list[dict]]:
    """The panel's plain answer: a heading and 1-3 short items, each with a source link.

    Built only from parts of the AI answer that passed verification and from EU records,
    so it adds no new claims. Items: {'mark': '✓' | '✕' | '?', 'text': ..., 'url': ...}."""
    smap = res.get("source_map", {})

    def url(ids):
        return next((smap[i]["url"] for i in ids or [] if i in smap), "")

    def first(reasons, prefix, mark):
        r = (reasons or [None])[0]
        return [{"mark": mark, "text": f"{prefix}{_lower_first(r['text'])}", "url": url(r["sources"])}] if r else []

    s, a = res.get("is_startup"), res.get("ai_core")
    if s == "yes" and a == "yes":
        items = []
        year = res.get("founded_year") if res.get("founded_year") not in (None, "", "unknown") else ""
        parent = res.get("spinout_of") or ""
        if year or parent:
            parts = ([f"founded {year}"] if year else []) + ([f"spun out of {short_org(parent)}"] if parent else [])
            items.append({"mark": "✓", "text": "A real startup: " + ", ".join(parts),
                          "url": url(res.get("founded_sources") if year else res.get("spinout_sources"))})
        else:
            items += first(res.get("startup_reasons"), "A real startup: ", "✓")
        items += first(res.get("ai_reasons"), "AI is the product: ", "✓")
        eic_fact = next((f for f in facts if f["claim_type"] == "eic_accelerator"), None)
        uni_fact = next((f for f in facts if f["claim_type"] == "university_partner"), None)
        if eic and eic_fact:
            items.append({"mark": "✓", "text": "Won the EU's top startup programme (EIC Accelerator)",
                          "url": eic_fact["source_url"]})
        elif uni_fact and (m := _UNI_RE.search(uni_fact["value"])):
            items.append({"mark": "✓", "text": f"Does EU research with {short_org(pretty_name(m.group(1)))}",
                          "url": uni_fact["source_url"]})
        return "Why it's on the list", items
    if "no" in (s, a):
        items = (first(res.get("startup_reasons"), "Not a startup: ", "✕") if s == "no" else []) + \
                (first(res.get("ai_reasons"), "AI isn't the product: ", "✕") if a == "no" else [])
        return "Why it's not on the list", items
    age = res.get("age_check") or {}
    if s == "unclear" and age and not age.get("year"):  # D48: shortlisted by the AI, but its age isn't proven
        items = [{"mark": "?", "text": "Its founding year couldn't be verified on a public page, so we can't "
                                      "confirm it's a young company", "url": ""}]
        items += first(res.get("ai_reasons"), "AI is the product: ", "✓")
        return "Not clear yet: age not confirmed", items
    items = (first(res.get("startup_reasons"), "", "?") if s == "unclear" else []) + \
            (first(res.get("ai_reasons"), "", "?") if a == "unclear" else [])
    return "Not clear yet: the sources don't settle it", items


# ---------------------------------------------------------------- wordmark wave (D44)
def wave_keyframes(prefix: str, n: int, step: int = 80, half: int = 170, pause: int = 360,
                   lift: str = "-0.08em") -> tuple[str, int]:
    """CSS keyframes for a wave that runs over n letters left to right, back right to left, then rests.

    Letter i rises at i*step on the way out and at (2(n-1)-i)*step on the way back. The way back stops
    at letter 1, so the next loop's start at letter 0 continues it smoothly (no double rise at either end). Each rise lasts 2*half ms. The loop ends with `pause` ms of rest, so stopping at the
    end of a loop never makes a letter jump. Returns (css, loop length in ms); keyframe names are
    prefix0 .. prefix{n-1}."""
    period = 2 * (n - 1) * step + 2 * half + pause

    def pct(ms: float) -> str:
        return f"{ms / period * 100:.2f}%"

    rest, up = "transform:translateY(0)", f"transform:translateY({lift})"
    css = []
    for i in range(n):
        back = {half + (2 * (n - 1) - i) * step} if 0 < i < n - 1 else set()  # the way back stops at letter 1
        peaks = sorted({half + i * step} | back)
        spans: list[list[int]] = []
        for c in peaks:  # two rises close together merge into one longer rise
            if spans and c - spans[-1][1] < 2 * half:
                spans[-1][1] = c
            else:
                spans.append([c, c])
        frames = [f"0%{{{rest}}}"]
        for a, b in spans:
            frames += [f"{pct(a - half)}{{{rest}}}", f"{pct(a)}{{{up}}}", f"{pct(b)}{{{up}}}", f"{pct(b + half)}{{{rest}}}"]
        frames.append(f"100%{{{rest}}}")
        css.append(f"@keyframes {prefix}{i}{{{''.join(frames)}}}")
    return "\n".join(css), period
