"""
generate.py — MLB Daily HTML Generator
Converts structured model output (dict) into index.html for picks.millersteele.com.
Called at the end of each model run:

    from generate import render_daily
    render_daily(data)          # writes index.html
    push_to_github()            # commits + pushes to mlb-daily repo
"""

import json
import subprocess
from datetime import datetime
from pathlib import Path

REPO_DIR = Path(__file__).parent


# ─── Main entry point ────────────────────────────────────────────────────────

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
                "rationale": ["bullet 1", "bullet 2", "bullet 3"],
                "blind_spots": ["BS#11 ✅", "BS#9 ✅"]
            }
        ],
        "parlays": [
            {"id": "A", "legs": ["ATL ML", "TOR TT U3.5"], "odds": "+306", "stake": 10}
        ],
        "near_misses": [
            {"label": "PHI ML -101 FD", "conf": 7.5, "reason": "Late game 9pm ET rule", "matchup": "PHI @ SD"}
        ],
        "spend_breakdown": [
            {"label": "Game lines", "amount": 40},
            {"label": "Team totals", "amount": 40},
            {"label": "Run line", "amount": 20},
            {"label": "Parlays",   "amount": 30}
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


# ─── HTML builder ─────────────────────────────────────────────────────────────

def _conf_bar(conf: float) -> str:
    pct = int((conf / 10) * 100)
    color = "#10b981" if conf >= 8 else "#f59e0b" if conf >= 7.5 else "#fcd34d"
    return f"""
    <div class="conf-bar-wrap">
      <div class="conf-bar-track"><div class="conf-bar-fill" style="width:{pct}%;background:{color}"></div></div>
      <span class="conf-label">{conf}/10</span>
    </div>"""


def _conf_dots(conf: float) -> str:
    filled = round(conf)
    dots = "".join(
        f'<span class="dot {"filled" if i < filled else "empty"}"></span>'
        for i in range(10)
    )
    return f'<span class="dots">{dots}</span>'


def _bet_badge(bet: str) -> str:
    colors = {
        "ML":  ("bg-blue",   "ML"),
        "RL":  ("bg-violet", "RL"),
        "TT U":("bg-orange", "TT UNDER"),
    }
    cls, label = colors.get(bet, ("bg-gray", bet))
    return f'<span class="bet-badge {cls}">{label}</span>'


def _border_color(conf: float) -> str:
    if conf >= 8:   return "#10b981"
    if conf >= 7.5: return "#f59e0b"
    return "#fcd34d"


def _play_card(p: dict) -> str:
    rationale_html = "".join(f"<li>{r}</li>" for r in p.get("rationale", []))
    bs_html = "".join(f'<span class="chip">{b}</span>' for b in p.get("blind_spots", []))
    pass_badge = f'<span class="pass-badge">Pass {p["pass_num"]}</span>' if p.get("pass_num", 1) > 1 else ""
    return f"""
    <div class="play-card" style="border-left-color:{_border_color(p['conf'])}">
      <div class="play-card-top">
        <div>
          <div class="play-card-badges">{_bet_badge(p['bet'])} {pass_badge}</div>
          <p class="play-pick">{p['pick']} <span class="play-odds">{p['odds']}</span> <span class="play-book">{p.get('book','DK')}</span></p>
          <p class="play-meta">{p['matchup']} · {p['time']} ET</p>
        </div>
        <div class="play-stake">
          <p class="stake-amount">${p['stake']}</p>
          <p class="stake-label">stake</p>
        </div>
      </div>
      {_conf_bar(p['conf'])}
      <p class="play-proj">Proj: {p.get('proj','—')}</p>
      <details class="analysis-toggle">
        <summary>Analysis</summary>
        <ul class="rationale-list">{rationale_html}</ul>
        <div class="chips">{bs_html}</div>
      </details>
    </div>"""


def _parlay_card(par: dict) -> str:
    legs = " <span class='plus'>＋</span> ".join(
        f'<span class="leg">{l}</span>' for l in par["legs"]
    )
    return f"""
    <div class="parlay-card">
      <div class="parlay-legs">{legs}</div>
      <div class="parlay-right">
        <p class="parlay-odds">{par['odds']}</p>
        <p class="parlay-stake">${par['stake']}</p>
      </div>
    </div>"""


def _slate_row(g: dict) -> str:
    if g["status"] == "play":
        status_html = f'<span class="status-play">{g.get("play","")}</span>'
        row_class = "row-play"
    elif g["status"] == "near":
        status_html = '<span class="status-near">⚠ Near-miss</span>'
        row_class = "row-near"
    else:
        status_html = f'<span class="status-pass">{g.get("reason","PASS")}</span>'
        row_class = ""
    return f"""
    <tr class="{row_class}">
      <td class="td-matchup">{g['matchup']}</td>
      <td class="td-time">{g.get('time','')}</td>
      <td class="td-ml">{g.get('away_ml','')}</td>
      <td class="td-ml">{g.get('home_ml','')}</td>
      <td>{status_html}</td>
    </tr>"""


def _spend_row(row: dict, cap: int) -> str:
    pct = int((row["amount"] / cap) * 100) if cap else 0
    return f"""
    <div class="spend-row">
      <div class="spend-row-inner">
        <p class="spend-label">{row['label']}</p>
        <div class="spend-mini-track"><div class="spend-mini-fill" style="width:{pct}%"></div></div>
      </div>
      <span class="spend-amount">${row['amount']}</span>
    </div>"""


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

    plays_html       = "\n".join(_play_card(p)   for p in data.get("plays", []))
    parlays_html     = "\n".join(_parlay_card(p) for p in data.get("parlays", []))
    slate_rows_html  = "\n".join(_slate_row(g)   for g in data.get("slate", []))
    spend_rows_html  = "\n".join(_spend_row(r, cap) for r in data.get("spend_breakdown", []))

    near_misses_html = ""
    for nm in data.get("near_misses", []):
        near_misses_html += f"""
        <div class="near-miss-card">
          <div>
            <p class="nm-label">{nm.get('label','')}</p>
            <p class="nm-meta">{nm.get('matchup','')} · {nm.get('conf','')} conf</p>
          </div>
          <span class="nm-reason">{nm.get('reason','')}</span>
        </div>"""

    status_badge_color = "#10b981" if status == "complete" else "#f59e0b"
    status_label = f"{pass_count} PASSES COMPLETE" if status == "complete" else "IN PROGRESS"

    play_count = len(data.get("plays", []))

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
      background: #fff; color: #1a1a1a; font-size: 15px; line-height: 1.5;
    }}
    a {{ color: inherit; }}

    /* ── Layout ── */
    .page {{ max-width: 680px; margin: 0 auto; padding-bottom: 60px; }}

    /* ── Hero ── */
    .hero {{
      background: #f9f9f9; border-bottom: 1px solid #eee;
      padding: 20px 20px 18px;
    }}
    .hero-row1 {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 12px; }}
    .hero-date {{ font-weight: 700; font-size: 1rem; }}
    .hero-dow  {{ color: #999; font-size: 0.8rem; }}
    .status-pill {{
      font-size: 0.7rem; font-weight: 700; padding: 2px 8px; border-radius: 100px;
      color: #fff; background: {status_badge_color};
    }}
    .hero-meta {{ font-size: 0.75rem; color: #888; padding: 2px 8px; border-radius: 100px; background: #eee; }}
    .spend-bar-wrap {{ margin-bottom: 12px; }}
    .spend-bar-labels {{ display: flex; justify-content: space-between; font-size: 0.72rem; color: #888; margin-bottom: 4px; }}
    .spend-bar-labels b {{ color: #333; }}
    .spend-bar-track {{ height: 7px; background: #e5e5e5; border-radius: 99px; overflow: hidden; }}
    .spend-bar-fill  {{ height: 100%; border-radius: 99px; background: #10b981; }}
    .top-play-box {{
      display: flex; align-items: flex-start; gap: 10px;
      background: #fffbeb; border: 1px solid #fde68a; border-radius: 8px; padding: 10px 12px;
    }}
    .top-play-emoji {{ font-size: 1.2rem; line-height: 1.4; }}
    .top-play-kicker {{ font-size: 0.65rem; font-weight: 700; color: #d97706; text-transform: uppercase; letter-spacing: .05em; }}
    .top-play-main {{ font-size: 0.9rem; font-weight: 700; }}
    .top-play-sub  {{ font-size: 0.72rem; color: #888; margin-top: 1px; }}

    /* ── Sections ── */
    .section {{ padding: 20px 20px 0; }}
    .section-title {{
      font-size: 0.65rem; font-weight: 700; color: #aaa;
      text-transform: uppercase; letter-spacing: .1em; margin-bottom: 12px;
    }}

    /* ── Play cards ── */
    .play-card {{
      border: 1px solid #e8e8e8; border-left: 4px solid #10b981;
      border-radius: 8px; padding: 14px; margin-bottom: 10px; background: #fff;
    }}
    .play-card-top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; margin-bottom: 10px; }}
    .play-card-badges {{ display: flex; align-items: center; gap: 6px; margin-bottom: 6px; }}
    .bet-badge {{
      font-size: 0.67rem; font-weight: 700; padding: 2px 6px;
      border-radius: 4px; border: 1px solid;
    }}
    .bg-blue   {{ background:#eff6ff; color:#1d4ed8; border-color:#bfdbfe; }}
    .bg-violet {{ background:#f5f3ff; color:#6d28d9; border-color:#ddd6fe; }}
    .bg-orange {{ background:#fff7ed; color:#c2410c; border-color:#fed7aa; }}
    .bg-gray   {{ background:#f5f5f5; color:#555;    border-color:#e5e5e5; }}
    .pass-badge {{ font-size:0.67rem; color:#aaa; border:1px solid #e5e5e5; border-radius:4px; padding:2px 6px; }}
    .play-pick {{ font-size:1rem; font-weight:700; }}
    .play-odds {{ color:#10b981; }}
    .play-book {{ font-size:0.75rem; color:#aaa; font-weight:400; }}
    .play-meta {{ font-size:0.75rem; color:#888; margin-top:2px; }}
    .play-stake {{ text-align:right; flex-shrink:0; }}
    .stake-amount {{ font-size:1.1rem; font-weight:700; }}
    .stake-label  {{ font-size:0.7rem; color:#aaa; }}
    .conf-bar-wrap {{ display:flex; align-items:center; gap:8px; margin-bottom:6px; }}
    .conf-bar-track {{ flex:1; height:6px; background:#f0f0f0; border-radius:99px; overflow:hidden; }}
    .conf-bar-fill  {{ height:100%; border-radius:99px; }}
    .conf-label {{ font-size:0.7rem; font-family:monospace; color:#aaa; width:32px; flex-shrink:0; }}
    .play-proj {{ font-size:0.72rem; color:#bbb; }}

    /* Analysis toggle */
    details.analysis-toggle {{ margin-top:8px; }}
    details.analysis-toggle summary {{
      font-size:0.72rem; color:#aaa; cursor:pointer; list-style:none; user-select:none;
    }}
    details.analysis-toggle summary::before {{ content:"▶ "; }}
    details[open].analysis-toggle summary::before {{ content:"▼ "; }}
    .rationale-list {{ margin:8px 0 8px 16px; }}
    .rationale-list li {{ font-size:0.78rem; color:#555; margin-bottom:4px; }}
    .chips {{ display:flex; flex-wrap:wrap; gap:4px; }}
    .chip {{ font-size:0.67rem; background:#f5f5f5; border:1px solid #e5e5e5; color:#888; padding:2px 7px; border-radius:99px; }}

    /* ── Parlays ── */
    .parlay-card {{
      display:flex; align-items:center; justify-content:space-between; gap:12px;
      border:1px solid #e8e8e8; border-radius:8px; padding:12px 14px; margin-bottom:8px;
    }}
    .parlay-legs {{ display:flex; flex-wrap:wrap; align-items:center; gap:6px; }}
    .leg {{ font-size:0.78rem; background:#f5f5f5; color:#333; padding:3px 8px; border-radius:4px; font-weight:500; }}
    .plus {{ color:#ccc; font-size:0.85rem; }}
    .parlay-right {{ text-align:right; flex-shrink:0; }}
    .parlay-odds {{ font-size:1.25rem; font-weight:700; color:#10b981; font-family:monospace; line-height:1; }}
    .parlay-stake {{ font-size:0.72rem; color:#aaa; }}

    /* ── Spend breakdown ── */
    .spend-row {{ display:flex; align-items:center; gap:10px; padding:10px 0; border-bottom:1px solid #f5f5f5; }}
    .spend-row:last-child {{ border-bottom:none; }}
    .spend-row-inner {{ flex:1; }}
    .spend-label {{ font-size:0.82rem; color:#555; margin-bottom:4px; }}
    .spend-mini-track {{ height:4px; background:#f0f0f0; border-radius:99px; overflow:hidden; }}
    .spend-mini-fill  {{ height:100%; background:#60a5fa; border-radius:99px; }}
    .spend-amount {{ font-size:0.82rem; font-family:monospace; font-weight:600; color:#333; width:36px; text-align:right; flex-shrink:0; }}
    .spend-total {{ display:flex; justify-content:space-between; padding:10px 0 0; font-weight:700; font-size:0.85rem; }}

    /* ── Toggle sections ── */
    .toggle-section {{ padding: 0 20px; margin-top: 16px; }}
    .toggle-btn {{
      display:flex; align-items:center; gap:8px; width:100%; text-align:left;
      font-size:0.85rem; font-weight:500; color:#555; background:none; border:none;
      cursor:pointer; padding:8px 0;
    }}
    .toggle-btn:hover {{ color:#1a1a1a; }}
    .toggle-arrow {{ color:#aaa; font-size:0.7rem; transition:transform .15s; }}
    .toggle-content {{ display:none; margin-top:8px; }}
    .toggle-content.open {{ display:block; }}

    /* ── Slate table ── */
    .slate-table {{ width:100%; font-size:0.75rem; border-collapse:collapse; }}
    .slate-table th {{ text-align:left; padding:6px 8px; color:#aaa; font-weight:500; border-bottom:1px solid #eee; }}
    .slate-table td {{ padding:6px 8px; border-bottom:1px solid #f5f5f5; }}
    .slate-table tr:last-child td {{ border-bottom:none; }}
    .row-play td {{ background:#f0fdf4; }}
    .row-near td {{ background:#fffbeb; }}
    .td-matchup {{ font-weight:500; color:#222; white-space:nowrap; }}
    .td-time {{ color:#aaa; white-space:nowrap; }}
    .td-ml {{ font-family:monospace; color:#555; text-align:right; }}
    .status-play {{ color:#15803d; font-weight:700; }}
    .status-near {{ color:#b45309; }}
    .status-pass {{ color:#bbb; }}

    /* ── Near misses ── */
    .near-miss-card {{
      display:flex; justify-content:space-between; align-items:flex-start; gap:8px;
      padding:10px 0; border-bottom:1px solid #f5f5f5;
    }}
    .near-miss-card:last-child {{ border-bottom:none; }}
    .nm-label {{ font-size:0.82rem; font-weight:500; color:#777; }}
    .nm-meta  {{ font-size:0.72rem; color:#aaa; margin-top:2px; }}
    .nm-reason {{ font-size:0.72rem; color:#aaa; text-align:right; flex-shrink:0; max-width:160px; }}

    /* ── Footer ── */
    .page-footer {{ padding:24px 20px 0; font-size:0.7rem; color:#ccc; }}

    /* ── Dots ── */
    .dots {{ display:inline-flex; gap:3px; }}
    .dot {{ display:inline-block; width:7px; height:7px; border-radius:50%; }}
    .dot.filled {{ background:#10b981; }}
    .dot.empty  {{ background:#e5e5e5; }}

    @media (max-width:480px) {{
      .hero {{ padding:16px; }}
      .section, .toggle-section {{ padding-left:14px; padding-right:14px; }}
      .td-ml {{ display:none; }}
    }}
  </style>
</head>
<body>
<div class="page">

  <!-- Hero -->
  <div class="hero">
    <div class="hero-row1">
      <span class="hero-date">{date_str}</span>
      <span class="hero-dow">{_day_of_week(date_str)}</span>
      <span class="status-pill">{status_label}</span>
      <span class="hero-meta">{play_count} plays · ${spend} spent</span>
    </div>
    <div class="spend-bar-wrap">
      <div class="spend-bar-labels">
        <span>Daily spend</span>
        <span><b>${spend} / ${cap}</b> hard cap</span>
      </div>
      <div class="spend-bar-track">
        <div class="spend-bar-fill" style="width:{spend_pct}%"></div>
      </div>
    </div>
    <div class="top-play-box">
      <span class="top-play-emoji">🔥</span>
      <div>
        <p class="top-play-kicker">Top Play</p>
        <p class="top-play-main">{top_play}</p>
        <p class="top-play-sub">{top_sub}</p>
      </div>
    </div>
  </div>

  <!-- Today's Plays -->
  <div class="section">
    <h2 class="section-title">Today's Plays</h2>
    {plays_html if plays_html else '<p style="color:#bbb;font-size:.85rem">No plays yet.</p>'}
  </div>

  <!-- Parlays -->
  {'<div class="section"><h2 class="section-title">Parlays</h2>' + parlays_html + '</div>' if parlays_html else ''}

  <!-- Spend Breakdown -->
  {'<div class="section"><h2 class="section-title">Spend Breakdown</h2><div class="spend-box">' + spend_rows_html + '<div class="spend-total"><span>Total</span><span>$' + str(spend) + ' ✅</span></div></div></div>' if spend_rows_html else ''}

  <!-- Full Slate (toggle) -->
  {'<div class="toggle-section"><button class="toggle-btn" onclick="toggle(this)"><span class="toggle-arrow">▶</span> Full Slate (' + str(len(data.get("slate",[]))) + ' games)</button><div class="toggle-content"><div style="overflow-x:auto"><table class="slate-table"><thead><tr><th>Game</th><th>Time</th><th style="text-align:right">Away</th><th style="text-align:right">Home</th><th>Result</th></tr></thead><tbody>' + slate_rows_html + '</tbody></table></div></div></div>' if slate_rows_html else ''}

  <!-- Near Misses (toggle) -->
  {'<div class="toggle-section"><button class="toggle-btn" onclick="toggle(this)"><span class="toggle-arrow">▶</span> Near-Misses (' + str(len(data.get("near_misses",[]))) + ')</button><div class="toggle-content">' + near_misses_html + '</div></div>' if near_misses_html else ''}

  <!-- Footer -->
  <div class="page-footer">
    {'<p>Scraped: ' + scraped_at + '</p>' if scraped_at else ''}
    {'<p style="margin-top:4px">' + next_pass + '</p>' if next_pass else ''}
    <p style="margin-top:8px"><a href="https://millersteele.com">millersteele.com</a></p>
  </div>

</div>
<script>
  function toggle(btn) {{
    var content = btn.nextElementSibling;
    var arrow   = btn.querySelector('.toggle-arrow');
    var open    = content.classList.toggle('open');
    arrow.textContent = open ? '▼' : '▶';
  }}
</script>
</body>
</html>"""


def _day_of_week(date_str: str) -> str:
    try:
        d = datetime.strptime(date_str, "%Y-%m-%d")
        return d.strftime("%A")
    except Exception:
        return ""


# ─── CLI usage: python generate.py sample ────────────────────────────────────

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "sample":
        sample = {
            "date": datetime.now().strftime("%Y-%m-%d"),
            "pass_count": 3,
            "status": "complete",
            "spend": 130,
            "spend_cap": 200,
            "top_play": "ATL ML -107 DK — 8.0/10",
            "top_play_sub": "ATL 36-18 priced at pick-em vs BOS 22-30",
            "scraped_at": "2026-05-26T14:38 UTC",
            "next_pass": "Pass 3 complete — no new plays.",
            "plays": [
                {"id":1,"matchup":"ATL @ BOS","time":"6:46 PM","bet":"ML","pick":"ATL","odds":"-107","book":"DK",
                 "conf":8.0,"stake":20,"proj":"ATL 5 – BOS 3","pass_num":1,
                 "rationale":["ATL 36-18 vs BOS 22-30 — 14-game record gap at pick-em","Strider elite K-arm vs Suarez second tier","All blind spots clear"],"blind_spots":["BS#11 ✅","BS#9 ✅"]},
                {"id":2,"matchup":"STL @ MIL","time":"7:41 PM","bet":"RL","pick":"MIL -1.5","odds":"+114","book":"DK",
                 "conf":7.5,"stake":20,"proj":"MIL 5 – STL 2","pass_num":1,
                 "rationale":["MIL 31-20 at home, plus-money RL","BS#1 bans STL ML; MIL -192 violates cap","BS#10: MIL likely 4+ RPG"],"blind_spots":["BS#1 applied","BS#10 ✅"]},
                {"id":3,"matchup":"CIN @ NYM","time":"7:11 PM","bet":"RL","pick":"CIN -1.5","odds":"+148","book":"DK",
                 "conf":7.5,"stake":20,"proj":"CIN 4 – NYM 1","pass_num":2,
                 "rationale":["Burns (elite, 7 IP) vs Peterson (mediocre, 5.2 IP)","CIN RH-heavy lineup vs Peterson LHP","27¢ premium over ML justified"],"blind_spots":["BS#9 ✅","Walk-off mitigated"]},
            ],
            "parlays": [
                {"id":"A","legs":["ATL ML","TOR TT U3.5"],"odds":"+306","stake":10},
                {"id":"B","legs":["ATL ML","CHC TT U3.5"],"odds":"+278","stake":10},
                {"id":"C","legs":["ATL ML","CIN RL -1.5"],"odds":"+373","stake":10},
            ],
            "near_misses": [
                {"label":"PHI ML -101 FD","conf":7.5,"reason":"Late game 9pm ET rule","matchup":"PHI @ SD"},
            ],
            "spend_breakdown": [
                {"label":"Game lines (2 plays)", "amount":40},
                {"label":"Team totals (2 plays)","amount":40},
                {"label":"Run line Pass 2",      "amount":20},
                {"label":"2-leg parlays",        "amount":30},
            ],
            "slate": [
                {"matchup":"ATL @ BOS","time":"6:46","away_ml":"-107","home_ml":"-112","status":"play","play":"ATL ML -107"},
                {"matchup":"STL @ MIL","time":"7:41","away_ml":"+157","home_ml":"-192","status":"play","play":"MIL -1.5 RL +114"},
                {"matchup":"CIN @ NYM","time":"7:11","away_ml":"-126","home_ml":"+105","status":"play","play":"CIN RL -1.5 +148"},
                {"matchup":"PHI @ SD", "time":"9:41","away_ml":"-104","home_ml":"-115","status":"near","reason":"7.5/10 — below 8.0 late threshold"},
                {"matchup":"NYY @ KC", "time":"7:41","away_ml":"-205","home_ml":"+168","status":"pass","reason":"NYY -205 violates -160 cap"},
                {"matchup":"COL @ LAD","time":"10:11","away_ml":"+194","home_ml":"-239","status":"pass","reason":"LAD -239 violates cap"},
            ],
        }
        render_daily(sample)
        print("Sample index.html generated. Open in browser to preview.")
