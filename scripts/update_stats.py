"""Refresh profile SVGs from public GitHub data; never invent missing values."""
import base64
import json
import os
import re
from collections import Counter
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape

USER = "suyash-pratuyash"
API = "https://api.github.com"
ROOT = Path(__file__).resolve().parents[1] / "assets" / "stats"
COLORS = {"Java": "#b07219", "JavaScript": "#f1e05a", "Python": "#3572A5", "TypeScript": "#3178c6", "HTML": "#e34c26", "CSS": "#563d7c"}

def get(path):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-stats"}
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    try:
        with urlopen(Request(API + path, headers=headers), timeout=30) as response:
            return json.load(response)
    except HTTPError as exc:
        if not token or exc.code not in (403, 404):
            raise
        headers.pop("Authorization", None)
        with urlopen(Request(API + path, headers=headers), timeout=30) as response:
            return json.load(response)

def public_repos():
    result = []
    for page in range(1, 101):
        batch = get(f"/users/{USER}/repos?type=owner&per_page=100&page={page}")
        if not isinstance(batch, list):
            raise ValueError("Unexpected repository response")
        result.extend(r for r in batch if not r["private"])
        if len(batch) < 100:
            return result
    raise ValueError("Repository pagination limit reached")

def leetcode_counts():
    payload = get(f"/repos/{USER}/Leetcode-spr/readme")
    readme = base64.b64decode(payload["content"]).decode("utf-8")
    block = readme.split("<!-- LC-SYNC:START -->", 1)[1].split("<!-- LC-SYNC:END -->", 1)[0]
    counts = {}
    for name in ("Solved", "Easy", "Medium", "Hard"):
        match = re.search(r"/badge/" + name + r"-(\d+)-", block)
        if not match:
            raise ValueError("Missing " + name + " badge")
        counts[name] = int(match.group(1))
    if counts["Solved"] != sum(counts[k] for k in ("Easy", "Medium", "Hard")):
        raise ValueError("Inconsistent solution counts")
    return counts

def start(title):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="440" height="220" viewBox="0 0 440 220" role="img"><title>{title}</title><rect x="1" y="1" width="438" height="218" rx="12" fill="#0d1715" stroke="#28513b"/><g font-family="ui-monospace,Consolas,monospace"><text x="22" y="33" font-size="15" fill="#7ee787" font-weight="700">{title}</text>'

END = "</g></svg>\n"

def github_card(repos):
    owned = [r for r in repos if not r["fork"]]
    values = [len(repos), sum(r["stargazers_count"] for r in owned), sum(r["forks_count"] for r in owned)]
    langs = Counter(r["language"] for r in owned if r.get("language"))
    ranked = sorted(langs.items(), key=lambda pair: (-pair[1], pair[0]))
    top = ranked[:3]
    other = sum(v for _, v in ranked[3:])
    groups = top + ([("Other", other)] if other else [])
    s = start("PUBLIC GITHUB PORTFOLIO")
    for x, label, value in zip((22, 160, 300), ("Public repos", "Stars earned", "Forks received"), values):
        s += f'<text x="{x}" y="79" fill="#e6edf3" font-size="28" font-weight="700">{value}</text><text x="{x}" y="99" fill="#aabbb3" font-size="11">{label}</text>'
    s += '<text x="22" y="130" font-size="11" fill="#aabbb3">Primary languages · non-fork repos</text><rect x="22" y="143" width="396" height="8" rx="4" fill="#26372e"/>'
    total = sum(langs.values())
    offset = 0
    for name, count in groups:
        width = 396 * count / total
        s += f'<rect x="{22 + offset:.2f}" y="143" width="{width:.2f}" height="8" fill="{COLORS.get(name, "#8b949e")}"/>'
        offset += width
    label = " · ".join(f"{name} {count}" for name, count in groups) or "No language data"
    if len(label) > 51:
        label = label[:48] + "..."
    s += f'<text x="22" y="174" font-size="12" fill="#e6edf3">{escape(label)}</text><text x="22" y="201" font-size="10" fill="#aabbb3">Source: GitHub public repository metadata</text>'
    return s + END

def leetcode_card(c):
    total = c["Solved"]
    s = start("LEETCODE SOLUTION ARCHIVE")
    s += f'<text x="22" y="106" font-size="57" fill="#e6edf3" font-weight="700">{total}</text><text x="24" y="127" font-size="12" fill="#aabbb3">Problems indexed</text>'
    for i, (name, color) in enumerate((("Easy", "#3fb950"), ("Medium", "#d29922"), ("Hard", "#f85149"))):
        y = 66 + 37*i
        width = round(216*c[name]/total) if total else 0
        s += f'<text x="174" y="{y}" font-size="13" fill="#e6edf3">{name}</text><text x="390" y="{y}" font-size="13" fill="#e6edf3" text-anchor="end">{c[name]}</text><rect x="174" y="{y+8}" width="216" height="6" rx="3" fill="#26372e"/><rect x="174" y="{y+8}" width="{width}" height="6" rx="3" fill="{color}"/>'
    s += '<text x="22" y="183" font-size="12" fill="#e6edf3">Java · SQL · DSA practice</text><text x="22" y="201" font-size="10" fill="#aabbb3">Source: Leetcode-spr README (repository-reported)</text>'
    return s + END

def main():
    # Fetch and validate both sources before replacing any card.
    repos = public_repos()
    counts = leetcode_counts()
    cards = {"github.svg": github_card(repos), "leetcode.svg": leetcode_card(counts)}
    ROOT.mkdir(parents=True, exist_ok=True)
    for name, contents in cards.items():
        (ROOT / name).write_text(contents, encoding="utf-8")

if __name__ == "__main__":
    main()
