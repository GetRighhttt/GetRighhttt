import argparse
import json
import os
import re
from urllib.error import HTTPError
from collections import Counter
from html import escape
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

PORTFOLIO = Path(__file__).resolve().parent
DEFAULT_PLATFORMS = ("Android", "iOS", "Desktop")
REPO_GROUPS = {
    "apps": "App and game repos",
    "coursework_and_demos": "Courses and demos",
    "language_practice": "Language practice",
    "forks": "Forks",
    "profile_and_config": "Profile and config",
    "pending": "Awaiting classification",
}


def fetch_repositories(owner):
    headers = {"Accept": "application/vnd.github+json"}
    if token := os.environ.get("GH_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"

    repositories = {}
    page = 1
    while True:
        url = (
            f"https://api.github.com/users/{quote(owner, safe='')}/repos"
            f"?type=owner&sort=full_name&direction=asc&per_page=100&page={page}"
        )
        with urlopen(Request(url, headers=headers), timeout=20) as response:
            rows = json.load(response)
        repositories.update((repo["id"], repo) for repo in rows)
        if len(rows) < 100:
            return list(repositories.values())
        page += 1


def fetch_readme(repo):
    name = quote(repo["full_name"], safe="/")
    url = f"https://api.github.com/repos/{name}/readme"
    headers = {"Accept": "application/vnd.github.raw+json"}
    if token := os.environ.get("GH_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    try:
        with urlopen(Request(url, headers=headers), timeout=12) as response:
            return response.read(65536).decode("utf-8", errors="replace")
    except HTTPError as error:
        if error.code == 404:
            return ""
        raise


PLATFORM_PATTERNS = {
    "Android": r"\bandroid\b(?! studio)",
    "iOS": r"\b(ios|iphone|ipad|ipados)\b",
    "Desktop": r"\b(desktop|macos|mac|windows|linux)\b",
}


def readme_platforms(markdown, known_app):
    """Use explicit platform labels first, then look for app descriptions."""
    text = re.sub(r"```.*?```|<!--.*?-->", "", markdown, flags=re.S)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"<[^>]+>|https?://\S+|[*_`#]", "", text).lower()
    found = set()
    for line in re.split(r"\n|(?<=[.!?])\s+", text):
        if re.search(r"\b(planned|soon|future|roadmap|unsupported|not|coming|"
                     r"requires|install|tutorial|course|practice|tests?|xcode|"
                     r"android studio|simulator|previously|formerly)\b", line):
            continue
        label = re.match(r"^\s*[-+]?\s*(?:supported )?platforms?\s*:", line)
        describes_app = re.search(r"\b(app|application|game)\b", line)
        support = re.search(r"\b(runs on|available on|built for|supports)\b", line)
        if not (label or describes_app or (known_app and support)):
            continue
        matches = {p for p, pattern in PLATFORM_PATTERNS.items()
                   if re.search(pattern, line)}
        if label and matches:
            return matches
        found.update(matches)
    return found


def count_repositories(repositories, manifest, load_readme=None):
    classifications = {}
    for group in ("apps", "coursework_and_demos", "language_practice", "profile_and_config"):
        entries = manifest[group]
        for name, entry in entries.items():
            repo_id = entry["id"] if group == "apps" else entry
            platforms = entry["platforms"] if group == "apps" else []
            if group == "apps" and (
                not platforms or len(set(platforms)) != len(platforms)
                or any(not isinstance(platform, str) or not platform.strip() for platform in platforms)
            ):
                raise ValueError(f"{name} has an invalid platform list")
            if repo_id in classifications:
                raise ValueError(f"{name} appears in more than one classification")
            classifications[repo_id] = group, platforms

    repo_counts = Counter()
    platform_counts = Counter()
    pending = []
    for repo in repositories:
        if repo.get("private", False) or repo.get("visibility", "public") != "public":
            continue
        if repo["fork"]:
            repo_counts["forks"] += 1
            continue
        group, platforms = classifications.get(repo["id"], ("pending", []))
        if group in ("apps", "pending"):
            markdown = load_readme(repo) if load_readme else repo.get("readme", "")
            detected = readme_platforms(markdown, group == "apps")
            if detected:
                group, platforms = "apps", detected
            print(repo["name"], sorted(platforms), "README" if detected else "fallback")
        repo_counts[group] += 1
        platform_counts.update(platforms)
        if group == "pending":
            pending.append(f'{repo["name"]} (ID {repo["id"]})')
    if pending:
        print("Awaiting classification:", ", ".join(sorted(pending, key=str.casefold)))
    return repo_counts, platform_counts


def bars(rows, start_y, max_value):
    lines = []
    for index, (label, value, style) in enumerate(rows):
        y = start_y + 35 * index
        width = value / max_value * 287
        lines.append(f'<text class="label" x="24" y="{y + 15}">{escape(label)}</text>')
        lines.append(f'<rect class="track" x="244" y="{y}" width="287" height="17" rx="4"/>')
        if value:
            lines.append(f'<rect class="{style}" x="244" y="{y}" width="{width:.2f}" height="17" rx="4"/>')
        lines.append(f'<text class="value" x="574" y="{y + 15}" text-anchor="end">{value}</text>')
    return "\n".join(lines)


def render_svg(repo_counts, platform_counts):
    repo_rows = [
        (label, repo_counts[group], "apps" if group == "apps" else "repos")
        for group, label in REPO_GROUPS.items()
        if group != "pending" or repo_counts[group]
    ]
    extra_platforms = sorted(platform_counts.keys() - set(DEFAULT_PLATFORMS), key=str.casefold)
    platforms = (*DEFAULT_PLATFORMS, *extra_platforms)
    platform_rows = [(platform, platform_counts[platform], "apps") for platform in platforms]
    repo_total = sum(repo_counts.values())
    platform_total = sum(platform_counts.values())
    separator = 139 + 35 * len(repo_rows)
    height = separator + 81 + 35 * len(platform_rows)
    description = ", ".join(f"{label}: {count}" for label, count, _ in repo_rows + platform_rows)
    repo_bars = bars(repo_rows, 134, max(1, *repo_counts.values()))
    platform_bars = bars(platform_rows, separator + 68, max(1, *platform_counts.values()))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="600" height="{height}" viewBox="0 0 600 {height}" role="img" aria-labelledby="title description">
  <title id="title">GitHub portfolio breakdown</title>
  <desc id="description">{escape(description)}. Each app edition counts once per supported platform.</desc>
  <style>
    text {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #1f2328; }}
    .surface {{ fill: #fff; stroke: #d1d9e0; }}
    .rule {{ stroke: #d1d9e0; }}
    .title {{ font-size: 27px; font-weight: 650; }}
    .heading {{ font-size: 19px; font-weight: 650; }}
    .label, .value {{ font-size: 16px; }}
    .value {{ font-weight: 650; font-variant-numeric: tabular-nums; }}
    .muted {{ font-size: 15px; fill: #52606d; }}
    .track {{ fill: #eaeef2; }}
    .repos {{ fill: #728096; }}
    .apps {{ fill: #0969da; }}
    @media (prefers-color-scheme: dark) {{
      text {{ fill: #e6edf3; }}
      .surface {{ fill: #0d1117; stroke: #30363d; }}
      .rule {{ stroke: #30363d; }}
      .muted {{ fill: #9ca8b6; }}
      .track {{ fill: #21262d; }}
      .repos {{ fill: #8a99ad; }}
      .apps {{ fill: #58a6ff; }}
    }}
  </style>
  <rect class="surface" x="0.5" y="0.5" width="599" height="{height - 1}" rx="12"/>
  <text class="title" x="24" y="46">GitHub portfolio</text>
  <text class="muted" x="24" y="72">{repo_total} public repositories · {platform_total} app and game platform entries</text>
  <text class="heading" x="24" y="112">Repository breakdown</text>
  {repo_bars}
  <path class="rule" d="M24 {separator} H576"/>
  <text class="heading" x="24" y="{separator + 34}">Apps and games by platform</text>
  <text class="muted" x="24" y="{separator + 55}">Each edition counts once per supported platform.</text>
  {platform_bars}
</svg>
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--owner", default=os.environ.get("GITHUB_REPOSITORY_OWNER", "GetRighhttt"))
    parser.add_argument("--inventory", type=Path, help="Use a saved GitHub API response")
    parser.add_argument("--output", type=Path, default=PORTFOLIO.parent.parent / "assets/github-breakdown.svg")
    args = parser.parse_args()

    manifest = json.loads((PORTFOLIO / "repositories.json").read_text())
    if args.inventory:
        repositories = json.loads(args.inventory.read_text())
    else:
        repositories = fetch_repositories(args.owner)
    repo_counts, platform_counts = count_repositories(
        repositories, manifest, None if args.inventory else fetch_readme
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(render_svg(repo_counts, platform_counts), encoding="utf-8")


if __name__ == "__main__":
    main()
