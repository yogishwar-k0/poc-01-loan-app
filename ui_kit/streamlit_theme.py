"""Shared LAMS look and feel for every Streamlit UI (Phases 1-5).

Usage, after ``st.set_page_config(...)``::

    from ui_kit import apply_theme, badge, page_header
    apply_theme()
    page_header("Overview", "Portfolio health across every application.")

Every helper here returns or renders plain HTML that uses the class names styled in ``_CSS``.
The design tokens mirror ``frontend/src/styles.css`` and ``.streamlit/config.toml``.
"""
import base64
import html
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

import streamlit as st

_ROOT = Path(__file__).resolve().parent
LOGO = str(_ROOT / "assets" / "logo.svg")
LOGO_MARK = str(_ROOT / "assets" / "mark.svg")

STATUSES = ["submitted", "under_review", "approved", "rejected", "disbursed"]
LOAN_TYPES = ["personal", "home", "auto"]

# Mark colour (validated categorical set), readable text shade, tint: same values as the React app.
STATUS_COLORS = {
    "submitted": ("#4a90d9", "#1f5fa6", "#eef4fb"),
    "under_review": ("#c08308", "#855600", "#fbf4e4"),
    "approved": ("#1f7a4d", "#1a6b43", "#eaf5ef"),
    "rejected": ("#b42318", "#a11f16", "#fcefee"),
    "disbursed": ("#6a3fa0", "#5b3490", "#f3eefa"),
}

# Lucide icon geometry (24x24, stroke), so status never relies on colour alone.
_ICON_PATHS = {
    "submitted": '<path d="M14.536 21.686a.5.5 0 0 0 .937-.024l6.5-19a.496.496 0 0 0-.635-.635l-19 6.5a.5.5 0 0 0-.024.937l7.93 3.18a2 2 0 0 1 1.112 1.11z"/><path d="m21.854 2.147-10.94 10.939"/>',
    "under_review": '<circle cx="12" cy="12" r="10"/><path d="M12 6v6h4.5"/>',
    "approved": '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
    "rejected": '<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6"/><path d="m9 9 6 6"/>',
    "disbursed": '<rect width="20" height="12" x="2" y="6" rx="2"/><circle cx="12" cy="12" r="2"/><path d="M6 12h.01M18 12h.01"/>',
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "file": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M10 13h4M10 17h4"/>',
    "dashed": '<path d="M10.1 2.18a9.93 9.93 0 0 1 3.8 0M17.6 3.71a9.95 9.95 0 0 1 2.69 2.7M21.82 10.1a9.93 9.93 0 0 1 0 3.8M20.29 17.6a9.95 9.95 0 0 1-2.7 2.69M13.9 21.82a9.94 9.94 0 0 1-3.8 0M6.4 20.29a9.95 9.95 0 0 1-2.69-2.7M2.18 13.9a9.93 9.93 0 0 1 0-3.8M3.71 6.4a9.95 9.95 0 0 1 2.7-2.69"/>',
    "shield": '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/>',
}


def icon(name: str, size: int = 14, stroke: float = 2, color: str = "#8b8f97") -> str:
    # A data-URI <img>, because st.html sanitises inline <svg> away. It can't inherit currentColor,
    # so the stroke colour is passed in.
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round">{_ICON_PATHS[name]}</svg>'
    )
    return (f'<img src="data:image/svg+xml;utf8,{quote(svg)}" width="{size}" height="{size}" alt="" '
            f'style="display:inline-block;vertical-align:middle;flex-shrink:0">')


def label(value: str | None) -> str:
    text = (value or "").replace("_", " ")
    text = text[:1].upper() + text[1:]
    return "ID" + text[2:] if text.startswith("Id ") else text


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""))


# --------------------------------------------------------------------------- formatting


def fmt_inr(amount: float | None) -> str:
    """Indian digit grouping: 12345678 -> ₹1,23,45,678."""
    value = int(round(amount or 0))
    sign, digits = ("-" if value < 0 else ""), str(abs(value))
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        digits = ",".join(([head] if head else []) + groups) + "," + tail
    return f"{sign}₹{digits}"


def _trim(n: float) -> str:
    return f"{n:.2f}".rstrip("0").rstrip(".")


def fmt_inr_compact(amount: float | None) -> str:
    value = amount or 0
    if value >= 1e7:
        return f"₹{_trim(value / 1e7)} Cr"
    if value >= 1e5:
        return f"₹{_trim(value / 1e5)} L"
    return fmt_inr(value)


def amount_in_words(amount: float | None) -> str:
    value = amount or 0
    if value >= 1e7:
        return f"{_trim(value / 1e7)} crore"
    if value >= 1e5:
        return f"{_trim(value / 1e5)} lakh"
    if value >= 1e3:
        return f"{_trim(value / 1e3)} thousand"
    return ""


def fmt_tenure(months: int | None) -> str:
    m = int(months or 0)
    if not m:
        return ""
    years, rest = divmod(m, 12)
    if not years:
        return f"{m} months"
    return " ".join(p for p in (f"{years} yr{'s' if years > 1 else ''}", f"{rest} mo" if rest else "") if p)


# --------------------------------------------------------------------------- theme


@lru_cache(maxsize=1)
def _font_faces() -> str:
    faces = []
    for file, unicode_range in (
        ("inter-latin-wght-normal.woff2",
         "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,"
         "U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD"),
        ("inter-latin-ext-wght-normal.woff2",
         "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,"
         "U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF"),
    ):
        data = base64.b64encode((_ROOT / "fonts" / file).read_bytes()).decode()
        faces.append(
            "@font-face{font-family:Inter;font-style:normal;font-display:swap;font-weight:100 900;"
            f"src:url(data:font/woff2;base64,{data}) format('woff2');unicode-range:{unicode_range};}}"
        )
    return "".join(faces)


_CSS = """
:root{--bg:#f6f5f2;--surface:#fff;--surface-2:#faf9f7;--text:#16181d;--text-2:#5b5f68;--muted:#8b8f97;
--border:#e6e3dd;--border-soft:#efede8;--hover:#f2f0ec;--ink:#16181d;--data:#3f4652;}
html,body,.stApp{font-feature-settings:'cv11';-webkit-font-smoothing:antialiased;}
[data-testid="stHeader"]{background:transparent;}
.block-container{padding-top:2.5rem;padding-bottom:4rem;max-width:1160px;}
[data-testid="stSidebar"]{border-right:1px solid var(--border);}
[data-testid="stSidebarNav"] a{border-radius:8px;}
h1,h2,h3{letter-spacing:-0.015em;}
/* Bordered containers and metrics read as white cards on the stone canvas. */
[class*="st-key-lams-card"],[data-testid="stMetric"]{background:var(--surface);box-shadow:0 1px 2px rgba(22,24,29,.04);}
[data-testid="stMetric"]{padding:18px 20px !important;}
[data-testid="stMetricLabel"] p{color:var(--text-2);font-weight:500;}
[data-testid="stMetricDelta"]{color:var(--muted) !important;background:none !important;padding:0 !important;}
[data-testid="stMetricDelta"] svg{display:none;}
.stButton button,.stFormSubmitButton button,.stDownloadButton button{font-weight:550;}
/* Tertiary sidebar buttons act as a list of links (e.g. sample questions): left-aligned, quiet. */
[data-testid="stSidebar"] .stButton button[kind="tertiary"]{justify-content:flex-start;text-align:left;
font-weight:450;color:var(--text-2);padding:6px 8px;border-radius:8px;}
[data-testid="stSidebar"] .stButton button[kind="tertiary"]:hover{background:var(--hover);color:var(--text);}
[data-testid="stSidebar"] .stButton button[kind="tertiary"] p{text-align:left;}
[data-testid="stSidebar"] .stButton button[kind="tertiary"] > div{width:100%;justify-content:flex-start;}
.lams-eyebrow,.lams-label{font-size:12px;font-weight:550;color:var(--muted);letter-spacing:.06em;text-transform:uppercase;}
.lams-header{display:flex;justify-content:space-between;align-items:flex-end;gap:24px;margin:0 0 8px;}
.lams-header h1{font-size:1.75rem;font-weight:600;letter-spacing:-.02em;margin:4px 0 0;padding:0;line-height:1.25;}
.lams-header p{color:var(--text-2);margin:6px 0 0;}
.lams-title-row{display:flex;align-items:center;gap:12px;flex-wrap:wrap;}
.lams-hero{font-size:2rem;font-weight:600;letter-spacing:-.025em;line-height:1.2;margin-top:6px;}
.lams-right{text-align:right;}
.lams-muted{color:var(--text-2);} .lams-subtle{color:var(--muted);} .lams-small{font-size:12.5px;}
.lams-badge{display:inline-flex;align-items:center;gap:5px;height:24px;padding:0 9px 0 7px;border-radius:999px;
font-size:12.5px;font-weight:550;white-space:nowrap;vertical-align:middle;line-height:1;}
.lams-tag{display:inline-flex;align-items:center;gap:5px;height:24px;padding:0 9px;border-radius:999px;font-size:12px;
font-weight:550;color:var(--text-2);background:var(--hover);white-space:nowrap;}
.lams-tag.ok{color:#1a6b43;background:#eaf5ef;}
.lams-dot{display:inline-block;width:8px;height:8px;border-radius:50%;flex-shrink:0;}
.lams-card-title{font-size:15px;font-weight:600;margin:0;}
.lams-card-sub{font-size:12.5px;color:var(--text-2);margin-top:2px;}
.lams-share{display:flex;gap:2px;height:12px;border-radius:4px;overflow:hidden;background:var(--hover);margin:16px 0 8px;}
.lams-share span{flex-basis:0;min-width:4px;}
.lams-legend{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;}
.lams-legend td{padding:10px 0;border-top:1px solid var(--border-soft);}
.lams-legend td.k{display:flex;align-items:center;gap:10px;font-weight:500;}

.lams-legend td.n{text-align:right;font-weight:550;width:60px;}
.lams-legend td.p{text-align:right;color:var(--text-2);width:60px;}
.lams-hbars{display:flex;flex-direction:column;gap:18px;margin-top:16px;}
.lams-hbar{display:grid;grid-template-columns:84px 1fr;align-items:center;gap:16px;}
.lams-hbar .t{display:flex;align-items:center;gap:10px;}
.lams-hbar .f{flex-shrink:0;height:20px;min-width:2px;border-radius:0 4px 4px 0;background:var(--data);}
.lams-hbar .v{font-weight:550;font-variant-numeric:tabular-nums;white-space:nowrap;}
.lams-steps{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));}
.lams-step{position:relative;display:flex;flex-direction:column;gap:2px;padding-right:16px;}
.lams-step:after{content:'';position:absolute;left:30px;right:10px;top:9px;height:2px;border-radius:2px;background:var(--border);}
.lams-step:last-child:after{display:none;}
.lams-step.done:after{background:var(--text-2);}
.lams-step .m{position:relative;z-index:1;display:grid;place-items:center;width:20px;height:20px;border-radius:50%;
border:2px solid var(--border);background:var(--surface);color:#fff;margin-bottom:10px;box-sizing:border-box;}
.lams-step.done .m{background:var(--c);border-color:var(--c);}
.lams-step.current .m{border-color:var(--c);box-shadow:0 0 0 4px var(--surface),0 0 0 5px var(--c);}
.lams-step.current .m:after{content:'';width:8px;height:8px;border-radius:50%;background:var(--c);}
.lams-step.current.final .m{background:var(--c);}
.lams-step.current.final .m:after{background:#fff;width:6px;height:6px;}
.lams-step.skipped .m{border-style:dashed;}
.lams-step .t{font-weight:550;}
.lams-step.upcoming .t,.lams-step.skipped .t{color:var(--muted);font-weight:500;}
.lams-step .d{font-size:12.5px;color:var(--muted);font-variant-numeric:tabular-nums;}
.lams-dl{display:grid;grid-template-columns:130px 1fr;gap:10px 16px;margin:12px 0 4px;padding:0;}
.lams-dl dt,.lams-dl dd{margin:0;padding:0;}
.lams-dl dt{color:var(--muted);} .lams-dl dd{margin:0;overflow-wrap:anywhere;font-variant-numeric:tabular-nums;}
.lams-doc{display:flex;align-items:center;gap:12px;min-height:44px;}
.lams-doc .i{display:grid;place-items:center;width:34px;height:34px;border-radius:9px;flex-shrink:0;background:var(--hover);color:var(--text-2);}
.lams-doc.missing .i{background:transparent;border:1px dashed var(--border);color:var(--muted);}
.lams-doc .n{font-weight:550;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}
.lams-doc.missing .n{color:var(--text-2);}
.lams-doc .s{font-size:12.5px;color:var(--muted);}
.lams-meter{width:100%;height:6px;border-radius:999px;background:var(--hover);overflow:hidden;margin-top:6px;}
.lams-meter span{display:block;height:100%;border-radius:999px;background:var(--data);}
.lams-timeline{list-style:none;margin:8px 0 0;padding:0;}
.lams-timeline li{position:relative;padding:0 0 20px 36px;}
.lams-timeline li:last-child{padding-bottom:0;}
.lams-timeline li:after{content:'';position:absolute;left:11px;top:28px;bottom:4px;width:1px;background:var(--border);}
.lams-timeline li:last-child:after{display:none;}
.lams-timeline .m{position:absolute;left:0;top:0;display:grid;place-items:center;width:23px;height:23px;border-radius:50%;}
.lams-timeline .t{font-weight:550;}
.lams-timeline .d{font-size:12.5px;color:var(--muted);}
.lams-timeline .r{margin-top:8px;padding:8px 12px;border-radius:8px;background:var(--surface-2);border:1px solid var(--border-soft);
color:var(--text-2);font-size:13px;}
.lams-empty{padding:48px 16px;text-align:center;}
.lams-empty h3{font-size:15px;font-weight:600;margin:0;padding:0;}
.lams-empty p{color:var(--text-2);margin:4px 0 0;}
.lams-auth-aside{background:var(--ink);color:rgba(255,255,255,.72);border-radius:14px;padding:36px 36px 28px;}
.lams-auth-aside h2{color:#fff;font-size:1.5rem;font-weight:550;letter-spacing:-.02em;line-height:1.3;margin:28px 0 24px;padding:0;}
.lams-auth-aside ul{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:18px;}
.lams-auth-aside li{display:flex;gap:12px;margin:0;}
.lams-auth-aside li img{margin-top:2px;}
.lams-auth-aside strong{display:block;color:#fff;font-weight:550;}
.lams-brand{display:flex;align-items:center;gap:10px;font-weight:650;letter-spacing:.02em;}
.lams-brand small{display:block;font-size:11.5px;font-weight:450;letter-spacing:0;opacity:.6;}
.lams-user{display:flex;align-items:center;gap:10px;}
.lams-avatar{display:grid;place-items:center;flex-shrink:0;width:32px;height:32px;border-radius:50%;background:var(--hover);
color:var(--text);font-size:12px;font-weight:600;box-shadow:inset 0 0 0 1px var(--border);}
.lams-user .n{font-weight:550;line-height:1.3;} .lams-user .r{font-size:12px;color:var(--muted);line-height:1.3;}
@media (max-width:640px){.lams-steps{grid-template-columns:repeat(2,minmax(0,1fr));row-gap:18px;}
.lams-step:after{display:none;}.lams-header{flex-direction:column;align-items:flex-start;}.lams-right{text-align:left;}}
"""


def apply_theme() -> None:
    """Inject the Inter font faces and LAMS component styles. Call once per script run."""
    st.html(f"<style>{_font_faces()}{_CSS}</style>")


def render(markup: str) -> None:
    st.html(markup)


def card(name: str, **kwargs):
    """A white bordered card. `name` must be unique on the page; the key is what the card CSS matches."""
    return st.container(border=True, key=f"lams-card-{name}", **kwargs)


# --------------------------------------------------------------------------- components


def badge(status: str) -> str:
    mark, text, bg = STATUS_COLORS.get(status, ("#8b8f97", "#5b5f68", "#f2f0ec"))
    glyph = icon(status, 13, 2.25, mark) if status in _ICON_PATHS else ""
    return f'<span class="lams-badge" style="color:{text};background:{bg}">{glyph}{esc(label(status))}</span>'


def page_header(title: str, description: str = "", eyebrow: str = "", title_suffix: str = "", aside: str = "") -> None:
    parts = ['<div class="lams-header"><div>']
    if eyebrow:
        parts.append(f'<div class="lams-eyebrow">{esc(eyebrow)}</div>')
    parts.append(f'<div class="lams-title-row"><h1>{esc(title)}</h1>{title_suffix}</div>')
    if description:
        parts.append(f"<p>{esc(description)}</p>")
    parts.append("</div>")
    if aside:
        parts.append(f'<div class="lams-right">{aside}</div>')
    parts.append("</div>")
    render("".join(parts))


def card_title(title: str, subtitle: str = "") -> None:
    sub = f'<div class="lams-card-sub">{esc(subtitle)}</div>' if subtitle else ""
    render(f'<div class="lams-card-title">{esc(title)}</div>{sub}')


def empty_state(title: str, text: str = "") -> None:
    render(f'<div class="lams-empty"><h3>{esc(title)}</h3><p>{esc(text)}</p></div>')


def details_list(pairs: list[tuple[str, str]]) -> None:
    rows = "".join(f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>" for k, v in pairs)
    render(f'<dl class="lams-dl">{rows}</dl>')


def _pct(part: int, whole: int) -> int:
    return round(part / whole * 100) if whole else 0


def status_distribution(by_status: dict, total: int) -> None:
    """Part-to-whole share bar (2px surface gaps) plus a legend table that doubles as the table view."""
    segs = "".join(
        f'<span title="{label(s)}: {by_status.get(s, 0)}" style="flex-grow:{by_status.get(s, 0)};background:{STATUS_COLORS[s][0]}"></span>'
        for s in STATUSES if by_status.get(s)
    )
    rows = "".join(
        f'<tr><td class="k"><span class="lams-dot" style="background:{STATUS_COLORS[s][0]}"></span>{icon(s, 14, 1.75)}{label(s)}</td>'
        f'<td class="n">{by_status.get(s, 0)}</td><td class="p">{_pct(by_status.get(s, 0), total)}%</td></tr>'
        for s in STATUSES
    )
    aria = ", ".join(f"{label(s)} {by_status.get(s, 0)}" for s in STATUSES)
    render(f'<div class="lams-share" role="img" aria-label="{esc(aria)}">{segs}</div>'
           f'<table class="lams-legend"><tbody>{rows}</tbody></table>')


def loan_type_bars(by_loan_type: dict, total: int) -> None:
    """Single-series horizontal bars in the data ink, value at the tip."""
    peak = max([1, *(by_loan_type.get(t, 0) for t in LOAN_TYPES)])
    rows = "".join(
        f'<div class="lams-hbar"><span>{label(t)}</span><span class="t">'
        f'<span class="f" style="width:calc((100% - 88px) * {by_loan_type.get(t, 0) / peak})"></span>'
        f'<span class="v">{by_loan_type.get(t, 0)}<span class="lams-subtle"> · {_pct(by_loan_type.get(t, 0), total)}%</span></span>'
        f"</span></div>"
        for t in LOAN_TYPES
    )
    render(f'<div class="lams-hbars">{rows}</div>')


_STEP_INDEX = {"submitted": 0, "under_review": 1, "approved": 2, "rejected": 2, "disbursed": 3}


def progress_steps(status: str, history: list[dict], fmt_day) -> None:
    reached = _STEP_INDEX.get(status, 0)
    decision = "rejected" if status == "rejected" else "approved"
    steps = [("submitted", "Submitted"), ("under_review", "Under review"),
             (decision, label(decision) if reached >= 2 else "Decision"), ("disbursed", "Disbursed")]
    items = []
    for i, (key, text) in enumerate(steps):
        skipped = key == "disbursed" and status == "rejected"
        state = "skipped" if skipped else "done" if i < reached else "current" if i == reached else "upcoming"
        final = " final" if state == "current" and key in ("approved", "rejected", "disbursed") else ""
        when = next((h.get("changed_at") for h in history if h.get("new_status") == key), None)
        meta = "Not applicable" if skipped else "Pending" if state == "upcoming" else fmt_day(when)
        mark = icon("check", 12, 3, "#ffffff") if state == "done" else ""
        items.append(f'<li class="lams-step {state}{final}" style="--c:{STATUS_COLORS[key][0]}">'
                     f'<span class="m">{mark}</span><span class="t">{esc(text)}</span><span class="d">{esc(meta)}</span></li>')
    render(f'<ol class="lams-steps" aria-label="Application progress">{"".join(items)}</ol>')


def timeline(history: list[dict], fmt_dt) -> None:
    """Newest-first status audit trail."""
    items = []
    for entry in reversed(history):
        new = entry["new_status"]
        mark, _, bg = STATUS_COLORS.get(new, ("#8b8f97", "", "#f2f0ec"))
        title = f"Moved to {label(new).lower()}" if entry.get("old_status") else "Application submitted"
        remark = (f'<div class="r">{esc(entry["remarks"])}</div>'
                  if entry.get("remarks") and entry.get("old_status") else "")
        items.append(f'<li><span class="m" style="background:{bg};color:{mark}">{icon(new, 12, 2.25, mark)}</span>'
                     f'<div class="t">{esc(title)}</div><div class="d">{esc(fmt_dt(entry.get("changed_at")))} · '
                     f'{esc(entry.get("changed_by"))}</div>{remark}</li>')
    render(f'<ol class="lams-timeline">{"".join(items)}</ol>')


def doc_row(name: str, sub: str, missing: bool = False) -> str:
    glyph = icon("dashed", 16, 1.75) if missing else icon("file", 16, 1.75, "#5b5f68")
    return (f'<div class="lams-doc{" missing" if missing else ""}"><span class="i">{glyph}</span>'
            f'<div style="min-width:0"><div class="n">{esc(name)}</div><div class="s">{esc(sub)}</div></div></div>')


def tag(text: str, ok: bool = False) -> str:
    glyph = icon("shield", 13, 2, "#1a6b43") if ok else ""
    return f'<span class="lams-tag{" ok" if ok else ""}">{glyph}{esc(text)}</span>'


def user_block(name: str, role: str) -> None:
    initials = "".join(p[0].upper() for p in name.split()[:2]) or "?"
    render(f'<div class="lams-user"><span class="lams-avatar">{esc(initials)}</span>'
           f'<div><div class="n">{esc(name)}</div><div class="r">{esc(label(role))}</div></div></div>')
