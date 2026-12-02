"""Generate the 31-day contribution graph for `$ uptime` (static SVG).

Reads the contribution calendar from the GitHub GraphQL API with the token in
GITHUB_TOKEN and writes the SVG to the path given as the only argument. The
file is written only on success, so a failed run keeps the last good graph.
"""
import datetime as dt
import json
import os
import sys
import urllib.request

USER = "jhonatsz"
DAYS = 31

W, H = 1200, 360
PAD_L, PAD_R, PAD_T, PAD_B = 60, 30, 60, 50

BG = "#0d0208"
FG = "#00ff41"
DIM = "#008f11"
GRID = "#003b00"
POINT = "#d8ffe0"

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def fetch(token):
    today = dt.datetime.now(dt.timezone.utc).date()
    start = today - dt.timedelta(days=DAYS - 1)
    body = json.dumps({
        "query": QUERY,
        "variables": {
            "login": USER,
            "from": f"{start}T00:00:00Z",
            "to": f"{today}T23:59:59Z",
        },
    }).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {token}", "User-Agent": USER},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("errors"):
        raise RuntimeError(data["errors"])
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    counts = {d["date"]: d["contributionCount"] for w in weeks for d in w["contributionDays"]}
    days = [start + dt.timedelta(days=i) for i in range(DAYS)]
    return [(d, counts.get(d.isoformat(), 0)) for d in days]


def render(series):
    peak = max(c for _, c in series)
    top = max(4, -(-peak // 4) * 4)  # round up to a multiple of 4 for even gridlines
    pw, ph = W - PAD_L - PAD_R, H - PAD_T - PAD_B
    step = pw / (len(series) - 1)

    def xy(i, c):
        return PAD_L + i * step, PAD_T + ph - ph * c / top

    pts = [xy(i, c) for i, (_, c) in enumerate(series)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = f"{PAD_L},{PAD_T + ph} {line} {PAD_L + pw},{PAD_T + ph}"
    total = sum(c for _, c in series)

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t">',
        f'<title id="t">{USER}: {total} contributions in the last {DAYS} days</title>',
        "<style>text{font:13px 'Segoe UI',Ubuntu,monospace;fill:" + DIM + "}"
        ".h{font-size:18px;font-weight:600;fill:" + FG + "}</style>",
        f'<rect width="{W}" height="{H}" fill="{BG}"/>',
        f'<text class="h" x="{W / 2}" y="34" text-anchor="middle">contribution activity · {total} in {DAYS} days</text>',
    ]
    for k in range(5):
        v = top * k // 4
        y = PAD_T + ph - ph * k / 4
        out.append(f'<line x1="{PAD_L}" y1="{y:.1f}" x2="{PAD_L + pw}" y2="{y:.1f}" stroke="{GRID}" stroke-dasharray="3 4"/>')
        out.append(f'<text x="{PAD_L - 10}" y="{y + 4:.1f}" text-anchor="end">{v}</text>')
    for i, (d, _) in enumerate(series):
        if i % 2 == 0:
            x, _ = xy(i, 0)
            out.append(f'<text x="{x:.1f}" y="{PAD_T + ph + 24}" text-anchor="middle">{d.day}</text>')
    out.append(f'<polygon points="{area}" fill="{FG}" fill-opacity="0.15"/>')
    out.append(f'<polyline points="{line}" fill="none" stroke="{FG}" stroke-width="2" stroke-linejoin="round"/>')
    for x, y in pts:
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{POINT}"/>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: gen_activity_graph.py <out.svg>")
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN is not set")
    svg = render(fetch(token))
    with open(sys.argv[1], "w") as f:
        f.write(svg)


if __name__ == "__main__":
    main()
