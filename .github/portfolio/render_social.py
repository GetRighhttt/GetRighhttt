"""Render the illustrated profile graphic with live repository counts."""

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

import render


ROOT = Path(__file__).resolve().parents[2]
PORTRAIT = ROOT / "assets/stefan-coding-portrait.jpg"
NAVY = "#081929"
MINT = "#69e4cc"
CORAL = "#ff9168"
WHITE = "#f6f7ef"
LIGHT = "#bdd1de"


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    local = Path("/System/Library/Fonts/Supplemental") / ("Arial Bold.ttf" if bold else "Arial.ttf")
    return ImageFont.truetype(str(local) if local.exists() else name, size)


def draw_right(draw, x, y, value, fill, typeface):
    bounds = draw.textbbox((0, 0), str(value), font=typeface)
    draw.text((x - bounds[2], y), str(value), fill=fill, font=typeface)


def render_graphic(repo_counts, platform_counts, output):
    canvas = Image.new("RGB", (1080, 1350), NAVY)
    portrait = ImageOps.fit(Image.open(PORTRAIT).convert("RGB"), (1080, 540))
    canvas.paste(portrait, (0, 0))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 540, 1080, 545), fill=CORAL)
    draw.text((62, 585), "STEFAN BAYNE   /   MOBILE ENGINEER", font=font(25, True), fill=MINT)
    draw_right(draw, 1018, 585, "GITHUB PORTFOLIO", LIGHT, font(23))
    draw.text((58, 674), f"{sum(repo_counts.values())} public repositories", font=font(67, True), fill=WHITE)

    rows = [
        ("apps", "Apps and games"),
        ("coursework_and_demos", "Courses and demos"),
        ("language_practice", "Language practice"),
        ("forks", "Forks"),
        ("profile_and_config", "Profile and config"),
    ]
    if repo_counts["pending"]:
        rows.append(("pending", "Awaiting classification"))
    largest = max(1, *(repo_counts[key] for key, _ in rows))
    for index, (key, label) in enumerate(rows):
        y = (765 + index * 50) if repo_counts["pending"] else (777 + index * 60)
        draw.text((64, y), label, font=font(29), fill=WHITE)
        draw.rectangle((395, y + 8, 928, y + 25), fill="#20394c")
        draw.rectangle((395, y + 8, 395 + round(533 * repo_counts[key] / largest), y + 25),
                       fill=CORAL if index == 0 else MINT)
        draw_right(draw, 1016, y - 3, repo_counts[key], WHITE, font(34, True))

    draw.rectangle((64, 1062, 1016, 1064), fill="#345166")
    draw.text((64, 1100), "APP AND GAME REPOS BY PLATFORM", font=font(25, True), fill=CORAL)
    for index, platform in enumerate(render.DEFAULT_PLATFORMS):
        x = 64 + index * 326
        draw.text((x, 1181), str(platform_counts[platform]), font=font(60, True), fill=MINT)
        draw.text((x + 83, 1204), platform, font=font(29), fill=WHITE)
    draw.text((64, 1265), "Each project counts once per platform.", font=font(24), fill=LIGHT)
    draw.text((64, 1315), "github.com/GetRighhttt", font=font(27, True), fill=WHITE)
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output, optimize=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inventory", type=Path, help="Use a saved GitHub API response")
    parser.add_argument("--output", type=Path, default=ROOT / "assets/github-portfolio.png")
    args = parser.parse_args()
    manifest = json.loads((render.PORTFOLIO / "repositories.json").read_text())
    repositories = json.loads(args.inventory.read_text()) if args.inventory else render.fetch_repositories("GetRighhttt")
    counts = render.count_repositories(repositories, manifest, None if args.inventory else render.fetch_readme)
    render_graphic(*counts, args.output)


if __name__ == "__main__":
    main()
