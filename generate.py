"""
generate.py — MLB Daily HTML Generator
Converts structured model output (dict) into index.html for picks.millersteele.com.

Usage:
    from generate import render_daily, push_to_github
    render_daily(data)      # writes index.html
    push_to_github()        # commits + pushes

CLI:
    python3 generate.py sample    # generate sample page
    python3 generate.py push      # commit + push current index.html
"""

import json
import subprocess
from datetime import datetime
from pathlib import Path

REPO_DIR = Path(__file__).parent


# ─── Public API ──────────────────────────────────────────────────────────────

def render_daily(data: dict) -> None:
    """
    data shape (all keys optional — missing data renders gracefully):
    {
        "date": "2026-05-26",
        "pass_count": 3,
        "status": "complete",            # "complete" | "in_progress"
        "spend": 130,
        "spend_cap": 200,
        "top_play": "ATL ML -107 DK — 8.0/10",
        "top_play_sub": "ATL 36-18 priced at pick-em vs BOS 22-30",
        "plays": [
            {
                "id": 1,
                "matchup": "ATL @ BOS",
                "time": "6:46 PM",
                "bet": "ML",              # ML | RL | TT U
                "pick": "ATL",
                "odds": "-107",
                "book": "DK",
                "conf": 8.0,
                "stake": 20,
                "proj": "ATL 5 – BOS 3",
                "pass_num": 1,
                "rationale": ["bullet 1", "bullet 2"],
                "blind_spots": ["BS#11 ✅"]
            }
        ],
        "parlays": [
            {"id": "A", "legs": ["ATL ML", "TOR TT U3.5"], "odds": "+306", "stake": 10}
        ],
        "near_misses": [
            {"label": "PHI ML -101 FD", "conf": 7.5, "reason": "Late game 9pm ET rule", "matchup": "PHI @ SD"}
        ],
        "spend_breakdown": [
            {"label": "Game lines (2 plays)", "amount": 40}
        ],
        "slate": [
            {
                "matchup": "ATL @ BOS", "time": "6:46", "away_ml": "-107", "home_ml": "-112",
                "status": "play",    # "play" | "near" | "pass"
                "play": "ATL ML -107",
                "reason": ""
            }
        ],
        "scraped_at": "2026-05-26T14:38 UTC",
        "next_pass": "Pass 3 complete — no new plays."
    }
    """
    html = _build_html(data)
    out = REPO_DIR / "index.html"
    out.write_text(html, encoding="utf-8")
    print(f"✅ index.html written ({len(html):,} bytes)")


def push_to_github(message: str = "") -> None:
    """Commit and push index.html to the mlb-daily GitHub repo."""
    date_str = datetime.now().strftime("%Y-%m-%d")
    commit_msg = message or f"Daily update — {date_str}"
    try:
        subprocess.run(["git", "-C", str(REPO_DIR), "add", "index.html"], check=True)
        subprocess.run(["git", "-C", str(REPO_DIR), "commit", "-m", commit_msg], check=True)
        subprocess.run(["git", "-C", str(REPO_DIR), "push"], check=True)
        print(f"✅ Pushed to GitHub: {commit_msg}")
    except subprocess.CalledProcessError as e:
        print(f"⚠️  Git push failed: {e}")


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _day_of_week(date_str: str) -> str:
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").strftime("%A")
    except Exception:
        return ""


def _conf_color(conf: float) -> str:
    if conf >= 8.0: return "#10b981"
    if conf >= 7.5: return "#f59e0b"
    return "#fcd34d"


def _border_color(conf: float) -> str:
    return _conf_color(conf)


def _bet_badge(bet: str) -> str:
    styles = {
        "ML":   ("bg-blue",   "ML"),
        "RL":   ("bg-violet", "RL"),
        "TT U": ("bg-orange", "TT UNDER"),
    }
    cls, label = styles.get(bet, ("bg-gray", bet))
    return f'<span class="badge {cls}">{label}</span>'


def _odds_color(odds: str) -> str:
    """Green for positive odds, red-ish for heavy negative, default otherwise."""
    try:
        val = int(odds.replace("+", ""))
        if val > 0:   return "#10b981"
        if val < -150: return "#ef4444"
        return "#1a1a1a"
    except Exception:
        return "#1a1a1a"


# ─── Card builders ────────────────────────────────────────────────────────────

def _play_card(p: dict) -> str:
    conf      = p.get("conf", 7.0)
    pct       = int((conf / 10) * 100)
    bar_color = _conf_color(conf)
    odds_str  = p.get("odds", "")
    odds_col  = _odds_color(odds_str)
    pass_num  = p.get("pass_num", 1)
    pass_badge = f'<span class="badge bg-gray">Pass {pass_num}</span>' if pass_num > 1 else ""
    return f"""
    <div class="card play-card" style="border-left:4px solid {_border_color(conf)}">
      <div class="play-top">
        <div class="play-left">
          <div class="badge-row">{_bet_badge(p.get("bet","ML"))} {pass_badge}</div>
          <p class="play-pick">{p.get("pick","")} <span style="color:{odds_col}">{odds_str}</span> <span class="play-book">{p.get("book","DK")}</span></p>
          <p class="play-meta">{p.get("matchup","")} · {p.get("time","")} ET</p>
        </div>
        <div class="play-stake">
          <p class="stake-num">${p.get("stake",0)}</p>
          <p class="stake-lbl">stake</p>
        </div>
      </div>
      <div class="conf-row">
        <div class="conf-track"><div class="conf-fill" style="width:{pct}%;background:{bar_color}"></div></div>
        <span class="conf-score">{conf}/10</span>
      </div>
      <p class="play-proj">Proj: {p.get("proj","—")}</p>
    </div>"""


def _analysis_card(p: dict) -> str:
    rationale = p.get("rationale", [])
    blind_spots = p.get("blind_spots", [])
    if not rationale and not blind_spots:
        return ""
    conf = p.get("conf", 7.0)
    items = "".join(f"<li>{r}</li>" for r in rationale)
    chips = "".join(f'<span class="chip">{b}</span>' for b in blind_spots)
    chips_html = f'<div class="chips">{chips}</div>' if chips else ""
    return f"""
    <div class="analysis-block" style="border-left:3px solid {_border_color(conf)}">
      <p class="analysis-title">{p.get("pick","")} {p.get("odds","")}</p>
      <ul class="analysis-list">{items}</ul>
      {chips_html}
    </div>"""


def _parlay_card(par: dict) -> str:
    legs = " + ".join(
        f'<span class="leg">{l}</span>' for l in par.get("legs", [])
    )
    odds = par.get("odds", "")
    stake = par.get("stake", 0)
    return f"""
    <div class="card parlay-card">
      <div class="parlay-legs">{legs}</div>
      <div class="parlay-right">
        <p class="parlay-odds">{odds}</p>
        <p class="parlay-stake">${stake}</p>
      </div>
    </div>"""


def _spend_row(row: dict, cap: int) -> str:
    pct = int((row["amount"] / cap) * 100) if cap else 0
    return f"""
    <div class="spend-row">
      <div class="spend-inner">
        <p class="spend-lbl">{row["label"]}</p>
        <div class="spend-track"><div class="spend-fill" style="width:{pct}%"></div></div>
      </div>
      <span class="spend-amt">${row["amount"]}</span>
    </div>"""


def _slate_row(g: dict) -> str:
    s = g.get("status", "pass")
    if s == "play":
        status_html = f'<span class="s-play">{g.get("play","")}</span>'
        row_class = "tr-play"
    elif s == "near":
        status_html = '<span class="s-near">Near-miss</span>'
        row_class = "tr-near"
    else:
        status_html = f'<span class="s-pass">{g.get("reason","PASS")}</span>'
        row_class = ""
    return f"""
    <tr class="{row_class}">
      <td class="td-game">{g.get("matchup","")}</td>
      <td class="td-time">{g.get("time","")}</td>
      <td class="td-ml">{g.get("away_ml","")}</td>
      <td class="td-ml">{g.get("home_ml","")}</td>
      <td>{status_html}</td>
    </tr>"""


# ─── Main HTML builder ────────────────────────────────────────────────────────

def _build_html(data: dict) -> str:
    date_str   = data.get("date", datetime.now().strftime("%Y-%m-%d"))
    pass_count = data.get("pass_count", 0)
    status     = data.get("status", "complete")
    spend      = data.get("spend", 0)
    cap        = data.get("spend_cap", 200)
    spend_pct  = int((spend / cap) * 100) if cap else 0
    top_play   = data.get("top_play", "—")
    top_sub    = data.get("top_play_sub", "")
    scraped_at = data.get("scraped_at", "")
    next_pass  = data.get("next_pass", "")

    plays         = data.get("plays", [])
    parlays       = data.get("parlays", [])
    near_misses   = data.get("near_misses", [])
    spend_bdown   = data.get("spend_breakdown", [])
    slate         = data.get("slate", [])

    status_color = "#10b981" if status == "complete" else "#f59e0b"
    status_label = f"{pass_count} PASSES COMPLETE" if status == "complete" else "IN PROGRESS"
    play_count   = len(plays)

    plays_html      = "\n".join(_play_card(p)    for p in plays)
    parlays_html    = "\n".join(_parlay_card(p)  for p in parlays)
    slate_rows      = "\n".join(_slate_row(g)    for g in slate)
    spend_rows      = "\n".join(_spend_row(r, cap) for r in spend_bdown)
    analysis_blocks = "".join(_analysis_card(p)  for p in plays)

    # Near-misses
    nm_html = ""
    for nm in near_misses:
        nm_html += f"""
        <div class="nm-row">
          <div>
            <p class="nm-label">{nm.get("label","")}</p>
            <p class="nm-meta">{nm.get("matchup","")} · {nm.get("conf","")} conf</p>
          </div>
          <span class="nm-reason">{nm.get("reason","")}</span>
        </div>"""

    # Sections: only render if data exists
    parlays_section = f"""
  <section>
    <h2 class="sec-title">Parlays</h2>
    {parlays_html}
  </section>""" if parlays_html else ""

    spend_section = f"""
  <section>
    <h2 class="sec-title">Spend Breakdown</h2>
    <div class="card spend-card">
      {spend_rows}
      <div class="spend-total">
        <span>Total</span>
        <span>${spend} ✅</span>
      </div>
    </div>
  </section>""" if spend_rows else ""

    slate_section = f"""
  <div class="toggle-wrap">
    <button class="toggle-btn" onclick="tog(this)">
      <span class="tog-arrow">▶</span> Full Slate ({len(slate)} games)
    </button>
    <div class="toggle-body">
      <div class="slate-scroll">
        <table class="slate-tbl">
          <thead><tr><th>Game</th><th>Time</th><th class="td-ml">Away</th><th class="td-ml">Home</th><th>Result</th></tr></thead>
          <tbody>{slate_rows}</tbody>
        </table>
      </div>
    </div>
  </div>""" if slate_rows else ""

    analysis_section = f"""
  <div class="toggle-wrap">
    <button class="toggle-btn" onclick="tog(this)">
      <span class="tog-arrow">▶</span> Game-by-game analysis
    </button>
    <div class="toggle-body">
      {analysis_blocks}
    </div>
  </div>""" if analysis_blocks else ""

    nm_section = f"""
  <div class="toggle-wrap">
    <button class="toggle-btn" onclick="tog(this)">
      <span class="tog-arrow">▶</span> Near-misses ({len(near_misses)})
    </button>
    <div class="toggle-body">
      <div class="nm-list">{nm_html}</div>
    </div>
  </div>""" if nm_html else ""

    footer_bits = []
    if scraped_at: footer_bits.append(f"Scraped: {scraped_at}")
    if next_pass:  footer_bits.append(next_pass)
    footer_inner = " &nbsp;·&nbsp; ".join(footer_bits)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width,initial-scale=1.0"/>
  <title>MLB Picks — {date_str}</title>
  <style>
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}

    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: #f2f2f7;
      color: #1a1a1a;
      font-size: 15px;
      line-height: 1.5;
    }}

    /* ── Layout ── */
    .wrap {{ max-width: 640px; margin: 0 auto; padding: 0 0 60px; }}

    /* ── Hero ── */
    .hero {{
      background: #fff;
      padding: 20px 18px 18px;
      border-bottom: 1px solid #e5e5e5;
      margin-bottom: 12px;
    }}
    .hero-row {{
      display: flex; flex-wrap: wrap; align-items: center;
      gap: 8px; margin-bottom: 14px;
    }}
    .hero-date {{ font-weight: 700; font-size: 1.05rem; }}
    .hero-dow  {{ color: #999; font-size: 0.82rem; }}
    .pill {{
      font-size: 0.68rem; font-weight: 700; padding: 3px 9px;
      border-radius: 100px; color: #fff;
    }}
    .chip-sm {{
      font-size: 0.72rem; color: #666; background: #eee;
      padding: 3px 9px; border-radius: 100px;
    }}

    /* Spend bar */
    .spend-bar-block {{ margin-bottom: 14px; }}
    .spend-bar-head {{
      display: flex; justify-content: space-between;
      font-size: 0.72rem; color: #999; margin-bottom: 5px;
    }}
    .spend-bar-head b {{ color: #444; }}
    .spend-track-main {{
      height: 8px; background: #e5e5e5; border-radius: 99px; overflow: hidden;
    }}
    .spend-fill-main {{
      height: 100%; border-radius: 99px; background: #10b981;
    }}

    /* Top play */
    .top-play {{
      display: flex; gap: 10px; align-items: flex-start;
      background: #fffbeb; border: 1px solid #fde68a;
      border-radius: 10px; padding: 12px 14px;
    }}
    .top-play-emoji {{ font-size: 1.25rem; line-height: 1.3; }}
    .tp-kicker {{ font-size: 0.65rem; font-weight: 700; color: #d97706; text-transform: uppercase; letter-spacing: .06em; }}
    .tp-main   {{ font-size: 0.95rem; font-weight: 700; margin-top: 1px; }}
    .tp-sub    {{ font-size: 0.75rem; color: #888; margin-top: 2px; }}

    /* ── Sections ── */
    section {{ padding: 0 12px; margin-bottom: 4px; }}
    .sec-title {{
      font-size: 0.65rem; font-weight: 700; color: #aaa;
      text-transform: uppercase; letter-spacing: .1em;
      padding: 14px 6px 8px;
    }}

    /* ── Cards ── */
    .card {{
      background: #fff;
      border: 1px solid #e5e5e5;
      border-radius: 10px;
      margin-bottom: 8px;
    }}

    /* ── Play card ── */
    .play-card {{ padding: 14px 14px 12px; }}
    .play-top {{
      display: flex; justify-content: space-between;
      align-items: flex-start; gap: 8px; margin-bottom: 10px;
    }}
    .play-left {{ flex: 1; min-width: 0; }}
    .badge-row {{ display: flex; gap: 6px; margin-bottom: 6px; flex-wrap: wrap; }}
    .badge {{
      font-size: 0.67rem; font-weight: 700;
      padding: 2px 7px; border-radius: 5px; border: 1px solid;
      white-space: nowrap;
    }}
    .bg-blue   {{ background:#eff6ff; color:#1d4ed8; border-color:#bfdbfe; }}
    .bg-violet {{ background:#f5f3ff; color:#6d28d9; border-color:#ddd6fe; }}
    .bg-orange {{ background:#fff7ed; color:#c2410c; border-color:#fed7aa; }}
    .bg-gray   {{ background:#f5f5f5; color:#777;    border-color:#e5e5e5; }}
    .play-pick {{
      font-size: 1.05rem; font-weight: 700;
      white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    }}
    .play-book {{ font-size: 0.75rem; color: #aaa; font-weight: 400; }}
    .play-meta {{ font-size: 0.75rem; color: #888; margin-top: 2px; }}
    .play-stake {{ text-align: right; flex-shrink: 0; }}
    .stake-num {{ font-size: 1.1rem; font-weight: 700; line-height: 1; }}
    .stake-lbl {{ font-size: 0.68rem; color: #aaa; }}

    /* Conf bar */
    .conf-row {{
      display: flex; align-items: center; gap: 8px; margin-bottom: 7px;
    }}
    .conf-track {{
      flex: 1; height: 7px; background: #f0f0f0;
      border-radius: 99px; overflow: hidden;
    }}
    .conf-fill {{ height: 100%; border-radius: 99px; }}
    .conf-score {{
      font-size: 0.72rem; font-family: monospace;
      color: #888; width: 34px; text-align: right; flex-shrink: 0;
    }}
    .play-proj {{ font-size: 0.73rem; color: #bbb; }}

    /* ── Parlay card ── */
    .parlay-card {{
      display: flex; align-items: center;
      justify-content: space-between; gap: 12px;
      padding: 12px 14px;
    }}
    .parlay-legs {{
      display: flex; flex-wrap: wrap;
      align-items: center; gap: 6px; flex: 1;
    }}
    .leg {{
      font-size: 0.8rem; font-weight: 500;
      background: #f5f5f5; color: #333;
      padding: 3px 9px; border-radius: 5px;
    }}
    .parlay-legs span:not(.leg) {{ color: #ccc; font-size: 0.85rem; }}
    .parlay-right {{ text-align: right; flex-shrink: 0; }}
    .parlay-odds {{
      font-size: 1.3rem; font-weight: 700;
      color: #10b981; font-family: monospace; line-height: 1;
    }}
    .parlay-stake {{ font-size: 0.7rem; color: #aaa; }}

    /* ── Spend breakdown ── */
    .spend-card {{ padding: 2px 14px 4px; }}
    .spend-row {{
      display: flex; align-items: center; gap: 10px;
      padding: 10px 0; border-bottom: 1px solid #f5f5f5;
    }}
    .spend-row:last-of-type {{ border-bottom: none; }}
    .spend-inner {{ flex: 1; }}
    .spend-lbl {{ font-size: 0.82rem; color: #555; margin-bottom: 4px; }}
    .spend-track {{
      height: 4px; background: #f0f0f0; border-radius: 99px; overflow: hidden;
    }}
    .spend-fill {{ height: 100%; background: #60a5fa; border-radius: 99px; }}
    .spend-amt {{
      font-size: 0.82rem; font-family: monospace;
      font-weight: 600; color: #333;
      width: 38px; text-align: right; flex-shrink: 0;
    }}
    .spend-total {{
      display: flex; justify-content: space-between;
      font-weight: 700; font-size: 0.88rem;
      padding: 12px 0 8px; border-top: 1px solid #e5e5e5; margin-top: 4px;
    }}

    /* ── Toggle sections ── */
    .toggle-wrap {{ padding: 0 12px; margin-bottom: 2px; }}
    .toggle-btn {{
      display: flex; align-items: center; gap: 8px;
      width: 100%; text-align: left; background: none; border: none;
      font-size: 0.88rem; font-weight: 500; color: #555;
      cursor: pointer; padding: 10px 6px;
    }}
    .toggle-btn:hover {{ color: #1a1a1a; }}
    .tog-arrow {{ color: #aaa; font-size: 0.72rem; transition: transform .15s; }}
    .toggle-body {{ display: none; padding-bottom: 6px; }}
    .toggle-body.open {{ display: block; }}

    /* ── Slate table ── */
    .slate-scroll {{ overflow-x: auto; }}
    .slate-tbl {{
      width: 100%; font-size: 0.76rem; border-collapse: collapse;
      background: #fff; border-radius: 10px; overflow: hidden;
      border: 1px solid #e5e5e5;
    }}
    .slate-tbl th {{
      text-align: left; padding: 8px 10px;
      color: #aaa; font-weight: 500; border-bottom: 1px solid #eee;
    }}
    .slate-tbl td {{ padding: 7px 10px; border-bottom: 1px solid #f5f5f5; }}
    .slate-tbl tr:last-child td {{ border-bottom: none; }}
    .tr-play td {{ background: #f0fdf4; }}
    .tr-near td {{ background: #fffbeb; }}
    .td-game {{ font-weight: 500; color: #222; white-space: nowrap; }}
    .td-time {{ color: #aaa; white-space: nowrap; }}
    .td-ml   {{ font-family: monospace; color: #555; text-align: right; }}
    .s-play  {{ color: #15803d; font-weight: 700; }}
    .s-near  {{ color: #b45309; }}
    .s-pass  {{ color: #ccc; }}

    /* ── Game-by-game analysis ── */
    .analysis-block {{
      background: #fff; border: 1px solid #e5e5e5;
      border-radius: 10px; padding: 12px 14px;
      margin-bottom: 8px;
    }}
    .analysis-title {{ font-size: 0.85rem; font-weight: 700; margin-bottom: 6px; }}
    .analysis-list {{ margin: 0 0 6px 16px; }}
    .analysis-list li {{ font-size: 0.8rem; color: #555; margin-bottom: 4px; }}
    .chips {{ display: flex; flex-wrap: wrap; gap: 4px; margin-top: 4px; }}
    .chip {{
      font-size: 0.67rem; background: #f5f5f5;
      border: 1px solid #e5e5e5; color: #888;
      padding: 2px 8px; border-radius: 99px;
    }}

    /* ── Near-misses ── */
    .nm-list {{ background: #fff; border: 1px solid #e5e5e5; border-radius: 10px; overflow: hidden; }}
    .nm-row {{
      display: flex; justify-content: space-between;
      align-items: flex-start; gap: 8px;
      padding: 10px 14px; border-bottom: 1px solid #f5f5f5;
    }}
    .nm-row:last-child {{ border-bottom: none; }}
    .nm-label  {{ font-size: 0.84rem; font-weight: 500; color: #666; }}
    .nm-meta   {{ font-size: 0.73rem; color: #aaa; margin-top: 1px; }}
    .nm-reason {{ font-size: 0.73rem; color: #aaa; text-align: right; flex-shrink: 0; max-width: 160px; }}

    /* ── Footer ── */
    .footer {{
      padding: 18px 18px 0;
      font-size: 0.7rem; color: #ccc; text-align: center;
    }}
    .footer a {{ color: #aaa; }}

    @media (max-width: 480px) {{
      .hero {{ padding: 16px; }}
      section {{ padding: 0 8px; }}
      .toggle-wrap {{ padding: 0 8px; }}
      .td-ml {{ display: none; }}
      .play-pick {{ font-size: 0.95rem; }}
    }}
  </style>
</head>
<body>
<div class="wrap">

  <!-- Hero -->
  <div class="hero">
    <div class="hero-row">
      <span class="hero-date">{date_str}</span>
      <span class="hero-dow">{_day_of_week(date_str)}</span>
      <span class="pill" style="background:{status_color}">{status_label}</span>
      <span class="chip-sm">{play_count} plays · ${spend} spent</span>
    </div>

    <div class="spend-bar-block">
      <div class="spend-bar-head">
        <span>Daily spend</span>
        <span><b>${spend} / ${cap}</b> hard cap</span>
      </div>
      <div class="spend-track-main">
        <div class="spend-fill-main" style="width:{spend_pct}%"></div>
      </div>
    </div>

    <div class="top-play">
      <span class="top-play-emoji">🔥</span>
      <div>
        <p class="tp-kicker">Top Play</p>
        <p class="tp-main">{top_play}</p>
        {'<p class="tp-sub">' + top_sub + '</p>' if top_sub else ''}
      </div>
    </div>
  </div>

  <!-- Today's Plays -->
  <section>
    <h2 class="sec-title">Today's Plays</h2>
    {plays_html if plays_html else '<p style="color:#bbb;font-size:.85rem;padding:8px 6px">No plays yet.</p>'}
  </section>

  {parlays_section}
  {spend_section}
  {slate_section}
  {analysis_section}
  {nm_section}

  <!-- Footer -->
  <div class="footer">
    {('<p>' + footer_inner + '</p>') if footer_inner else ''}
    <p style="margin-top:6px"><a href="https://millersteele.com">millersteele.com</a></p>
  </div>

</div>
<script>
  function tog(btn) {{
    var body  = btn.nextElementSibling;
    var arrow = btn.querySelector('.tog-arrow');
    var open  = body.classList.toggle('open');
    arrow.textContent = open ? '▼' : '▶';
  }}
</script>
</body>
</html>"""


# ─── CLI ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "push":
        push_to_github()
        sys.exit(0)

    if len(sys.argv) > 1 and sys.argv[1] == "sample":
        sample = {
            "date": datetime.now().strftime("%Y-%m-%d"),
            "pass_count": 3,
            "status": "complete",
            "spend": 130,
            "spend_cap": 200,
            "top_play": "ATL ML -107 DK — 8.0/10",
            "top_play_sub": "ATL 36-18 priced at pick-em vs BOS 22-30",
            "scraped_at": datetime.now().strftime("%Y-%m-%dT%H:%M ET"),
            "next_pass": "Pass 3 complete — no new plays.",
            "plays": [
                {
                    "id": 1, "matchup": "ATL @ BOS", "time": "6:46 PM", "bet": "ML",
                    "pick": "ATL", "odds": "-107", "book": "DK",
                    "conf": 8.0, "stake": 20, "proj": "ATL 5 – BOS 3", "pass_num": 1,
                    "rationale": [
                        "ATL 36-18 vs BOS 22-30 — 14-game gap, priced at pick-em",
                        "Strider (elite, 2.31 ERA) vs Suarez (second-tier, 4.12 ERA)",
                        "All blind spots clear"
                    ],
                    "blind_spots": ["BS#11 ✅", "BS#9 ✅"]
                },
                {
                    "id": 2, "matchup": "STL @ MIL", "time": "7:41 PM", "bet": "RL",
                    "pick": "MIL -1.5", "odds": "+114", "book": "DK",
                    "conf": 7.5, "stake": 20, "proj": "MIL 5 – STL 2", "pass_num": 1,
                    "rationale": [
                        "MIL 31-20 at home, plus-money RL value",
                        "BS#1 bans STL ML; MIL -192 violates cap — RL is the play",
                        "BS#10: MIL likely 4+ RPG vs STL weak bullpen"
                    ],
                    "blind_spots": ["BS#1 applied", "BS#10 ✅"]
                },
                {
                    "id": 3, "matchup": "CIN @ NYM", "time": "7:11 PM", "bet": "RL",
                    "pick": "CIN -1.5", "odds": "+148", "book": "DK",
                    "conf": 7.5, "stake": 20, "proj": "CIN 4 – NYM 1", "pass_num": 2,
                    "rationale": [
                        "Burns (elite, 7 IP) vs Peterson (mediocre, 5.2 IP)",
                        "CIN RH-heavy lineup vs Peterson LHP — matchup edge",
                        "27¢ RL premium over ML is well-justified"
                    ],
                    "blind_spots": ["BS#9 ✅", "Walk-off risk mitigated"]
                },
            ],
            "parlays": [
                {"id": "A", "legs": ["ATL ML", "TOR TT U3.5"], "odds": "+306", "stake": 10},
                {"id": "B", "legs": ["ATL ML", "CHC TT U3.5"], "odds": "+278", "stake": 10},
                {"id": "C", "legs": ["ATL ML", "CIN RL -1.5"], "odds": "+373", "stake": 10},
            ],
            "near_misses": [
                {"label": "PHI ML -101 FD", "conf": 7.5, "reason": "Late game 9pm ET rule", "matchup": "PHI @ SD"},
            ],
            "spend_breakdown": [
                {"label": "Game lines (2 plays)",  "amount": 40},
                {"label": "Team totals (2 plays)", "amount": 40},
                {"label": "Run line Pass 2",       "amount": 20},
                {"label": "2-leg parlays (3×$10)", "amount": 30},
            ],
            "slate": [
                {"matchup": "ATL @ BOS", "time": "6:46", "away_ml": "-107", "home_ml": "-112", "status": "play",  "play": "ATL ML -107"},
                {"matchup": "STL @ MIL", "time": "7:41", "away_ml": "+157", "home_ml": "-192", "status": "play",  "play": "MIL -1.5 RL +114"},
                {"matchup": "CIN @ NYM", "time": "7:11", "away_ml": "-126", "home_ml": "+105", "status": "play",  "play": "CIN RL -1.5 +148"},
                {"matchup": "PHI @ SD",  "time": "9:41", "away_ml": "-104", "home_ml": "-115", "status": "near",  "reason": "7.5/10 below late-game threshold"},
                {"matchup": "NYY @ KC",  "time": "7:41", "away_ml": "-205", "home_ml": "+168", "status": "pass",  "reason": "NYY -205 violates -160 cap"},
                {"matchup": "COL @ LAD", "time": "10:11","away_ml": "+194", "home_ml": "-239", "status": "pass",  "reason": "LAD -239 violates cap"},
            ],
        }
        render_daily(sample)
        print("Open index.html in browser to preview.")
    else:
        print("Usage:  python3 generate.py sample   # generate sample page")
        print("        python3 generate.py push     # commit + push to GitHub")
