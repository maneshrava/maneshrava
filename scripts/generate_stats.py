#!/usr/bin/env python3
"""Generate assets/activity-graph.svg and assets/trophies.svg from GitHub data.
No third-party packages. Needs env GITHUB_TOKEN (provided by GitHub Actions)."""
import json, os, sys, urllib.request
from datetime import date, timedelta
from html import escape

USER = os.environ.get("USERNAME", "maneshrava")
OUT = os.environ.get("OUT_DIR", "assets")

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    pullRequests { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, first: 100, privacy: PUBLIC) {
      totalCount
      nodes { stargazerCount }
    }
    contributionsCollection {
      totalCommitContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""

def fetch(token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-stats-generator"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data or not data.get("data", {}).get("user"):
        raise RuntimeError(f"GitHub API error: {data.get('errors') or data}")
    u = data["data"]["user"]
    cc = u["contributionsCollection"]
    days = {d["date"]: d["contributionCount"]
            for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]}
    return {
        "days": days,
        "year_total": cc["contributionCalendar"]["totalContributions"],
        "commits": cc["totalCommitContributions"],
        "prs": u["pullRequests"]["totalCount"],
        "followers": u["followers"]["totalCount"],
        "repos": u["repositories"]["totalCount"],
        "stars": sum(n["stargazerCount"] for n in u["repositories"]["nodes"]),
    }

# ---------- activity graph (last 30 days) ----------
def activity_svg(stats):
    W, H = 495, 195
    if stats:
        end = max(date.fromisoformat(d) for d in stats["days"])
        series = [(end - timedelta(days=29 - i)) for i in range(30)]
        counts = [stats["days"].get(d.isoformat(), 0) for d in series]
        subtitle = f"last 30 days: {sum(counts)} contributions"
    else:
        series = [date.today() - timedelta(days=29 - i) for i in range(30)]
        counts = [0] * 30
        subtitle = "run the workflow once to load your data"
    x0, x1, yb, ytop = 30, 465, 158, 72
    mx = max(max(counts), 1)
    pts = [(x0 + i * (x1 - x0) / 29, yb - (c / mx) * (yb - ytop)) for i, c in enumerate(counts)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = f"{x0},{yb} {line} {x1},{yb}"
    dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.4" fill="#E0F2FE"/>' for (x, y), c in zip(pts, counts) if c > 0)
    def lab(i, anchor):
        d = series[i]
        return f'<text x="{pts[i][0]:.1f}" y="178" text-anchor="{anchor}" font-size="11" fill="#64748B">{d.strftime("%b")} {d.day}</text>'
    return f'''<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none" xmlns="http://www.w3.org/2000/svg" font-family="'Segoe UI', Ubuntu, Verdana, sans-serif" role="img" aria-label="Contribution activity, last 30 days">
  <rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="4.5" fill="#020617"/>
  <text x="25" y="35" font-size="18" font-weight="600" fill="#7DD3FC">Contribution Activity</text>
  <text x="25" y="55" font-size="12" fill="#94A3B8">{escape(subtitle)}</text>
  <line x1="{x0}" y1="{yb}" x2="{x1}" y2="{yb}" stroke="#1E3A8A" stroke-width="1"/>
  <polygon points="{area}" fill="#1E3A8A" opacity="0.45"/>
  <polyline points="{line}" stroke="#3B82F6" stroke-width="2" stroke-linejoin="round" fill="none"/>
  {dots}
  {lab(0, "start")}{lab(15, "middle")}{lab(29, "end")}
</svg>
'''

# ---------- trophies ----------
TIERS = [(500, "Diamond", "#38BDF8"), (100, "Gold", "#FACC15"), (25, "Silver", "#CBD5E1"),
         (5, "Bronze", "#CD7F32"), (1, "Starter", "#64748B")]

def tier(v):
    for lim, name, col in TIERS:
        if v >= lim:
            return name, col
    return "Not yet", "#334155"

CUP = ("M7 4h10v5a5 5 0 0 1-10 0V4z M7 6H4v2a3 3 0 0 0 3 3 M17 6h3v2a3 3 0 0 1-3 3 "
       "M12 14v3 M9 20h6 M10 17h4v3h-4z")

def trophies_svg(stats):
    items = [("Commits", "commits"), ("Pull Requests", "prs"), ("Stars", "stars"),
             ("Followers", "followers"), ("Repositories", "repos"), ("Contributions", "year_total")]
    tw, gap, pad = 130, 12, 10
    W, H = pad * 2 + tw * 6 + gap * 5, 150
    tiles = []
    for i, (label, key) in enumerate(items):
        x = pad + i * (tw + gap)
        v = stats[key] if stats else None
        name, col = tier(v) if v is not None else ("Pending", "#334155")
        val = "-" if v is None else str(v)
        tiles.append(f'''<g transform="translate({x},10)">
    <rect width="{tw}" height="130" rx="10" fill="#0F172A" stroke="#1E3A8A"/>
    <rect y="0" width="{tw}" height="4" rx="2" fill="{col}"/>
    <g transform="translate({tw/2-19},16) scale(1.6)" stroke="{col}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" fill="none"><path d="{CUP}"/></g>
    <text x="{tw/2}" y="72" text-anchor="middle" font-size="22" font-weight="700" fill="#E0F2FE">{val}</text>
    <text x="{tw/2}" y="92" text-anchor="middle" font-size="12" fill="#94A3B8">{label}</text>
    <text x="{tw/2}" y="116" text-anchor="middle" font-size="12" font-weight="600" fill="{col}">{name}</text>
  </g>''')
    return f'''<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none" xmlns="http://www.w3.org/2000/svg" font-family="'Segoe UI', Ubuntu, Verdana, sans-serif" role="img" aria-label="GitHub trophies">
  {chr(10).join(tiles)}
</svg>
'''

def main():
    token = os.environ.get("GITHUB_TOKEN")
    placeholder = "--placeholder" in sys.argv
    stats = None
    if not placeholder:
        if not token:
            sys.exit("GITHUB_TOKEN is not set")
        stats = fetch(token)  # raises on failure, so old files are never overwritten with bad data
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "activity-graph.svg"), "w", encoding="utf-8").write(activity_svg(stats))
    open(os.path.join(OUT, "trophies.svg"), "w", encoding="utf-8").write(trophies_svg(stats))
    print("wrote", OUT + "/activity-graph.svg and trophies.svg")

if __name__ == "__main__":
    main()
