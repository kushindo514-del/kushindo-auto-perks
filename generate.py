import os
import sys
from datetime import datetime, timezone
from urllib.parse import urlencode

import requests
from PIL import Image, ImageDraw, ImageFont

API_KEY = os.getenv("TORN_API_KEY")
OUTPUT = "perks.png"

GOLD = (215, 180, 90, 255)
PURPLE = (181, 139, 209, 255)
WHITE = (250, 247, 251, 255)
MUTED = (220, 207, 226, 240)
LINE = (181, 139, 209, 150)


def font(size, bold=False):
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for path in paths:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def api_get(endpoint):
    url = f"https://api.torn.com/v2/faction/{endpoint}?{urlencode({'key': API_KEY})}"
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    data = response.json()
    if data.get("error"):
        err = data["error"]
        raise RuntimeError(f"Torn API error {err.get('code')}: {err.get('error')}")
    return data


def get_api_data():
    if not API_KEY:
        raise RuntimeError("Missing TORN_API_KEY secret.")
    data = api_get("upgrades")
    upgrades, state = data.get("upgrades"), data.get("state")
    if not isinstance(upgrades, dict) or state not in ("peace", "war"):
        raise RuntimeError("Unexpected Torn faction upgrades response.")
    return upgrades, state


def get_faction_details():
    try:
        data = api_get("basic")
        faction = data.get("basic", data.get("faction", data))
        if not isinstance(faction, dict):
            return {}
        details = {}
        respect = faction.get("respect")
        if respect is not None:
            try:
                details["respect"] = f"{int(respect):,} RESPECT"
            except (ValueError, TypeError):
                pass
        rank = faction.get("rank")
        if isinstance(rank, dict):
            rank = rank.get("name") or rank.get("title")
        if isinstance(rank, str) and rank.strip():
            details["rank"] = rank.upper()
        elif isinstance(faction.get("rank_name"), str):
            details["rank"] = faction["rank_name"].upper()
        return details
    except Exception as exc:
        print(f"Faction details unavailable (optional): {exc}")
        return {}


def collect_entries(node, found=None, depth=0):
    if found is None:
        found = []
    if depth > 12:
        return found
    if isinstance(node, list):
        for item in node:
            collect_entries(item, found, depth + 1)
    elif isinstance(node, dict):
        name, level = node.get("name"), node.get("level")
        if isinstance(name, str) and isinstance(level, (int, float, str)):
            found.append((name.strip(), str(level)))
        else:
            for value in node.values():
                if isinstance(value, (dict, list)):
                    collect_entries(value, found, depth + 1)
    return found


def build_sections(upgrades, state):
    # Deliberately exclude core upgrades: show only the active Peace or War branch.
    branches = upgrades.get(state, [])
    if not isinstance(branches, list):
        raise RuntimeError(f"Unexpected {state} upgrade branch format.")
    sections = []
    for branch in branches:
        if not isinstance(branch, dict):
            continue
        title = str(branch.get("name", f"{state.title()} upgrades")).upper()
        entries = list(dict.fromkeys(collect_entries(branch.get("upgrades", []))))
        if entries:
            sections.append((title, entries))
    if not sections:
        raise RuntimeError(f"No {state} branch upgrades found; refusing to publish an empty image.")
    return sections


def split_columns(sections):
    columns, heights = [[], []], [0, 0]
    for title, entries in sections:
        target = 0 if heights[0] <= heights[1] else 1
        columns[target].append((title, entries))
        heights[target] += 1 + len(entries)
    return columns


def draw_image(sections, state, details):
    width = 1800
    margin = 105
    gap = 110
    col_w = (width - 2 * margin - gap) // 2
    row_h = 88
    heading_h = 86
    section_gap = 42
    columns = split_columns(sections)
    col_heights = [
        sum(heading_h + len(entries) * row_h + section_gap for _, entries in col)
        for col in columns
    ]
    header_h = 440
    footer_h = 125
    height = header_h + max(col_heights, default=0) + footer_h + 35

    # Fully transparent RGBA canvas. No background, panels, or hidden matte.
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    d.rounded_rectangle((margin, 44, margin + 118, 55), radius=5, fill=GOLD)
    d.text((width // 2, 62), "KUSHINDO", font=font(112, True), fill=GOLD, anchor="ma")
    d.text((width // 2, 195), "EMPTY HEART  •  CLEAR MIND  •  BOUNDLESS SPIRIT",
           font=font(27, True), fill=PURPLE, anchor="ma")
    d.text((width // 2, 260), f"{state.upper()} MODE", font=font(43, True),
           fill=WHITE, anchor="ma")

    info = [details[k] for k in ("respect", "rank") if details.get(k)]
    if info:
        d.text((width // 2, 330), "   •   ".join(info), font=font(31, True),
               fill=GOLD, anchor="ma")
    d.line((margin, header_h - 10, width - margin, header_h - 10), fill=LINE, width=3)

    for col_index, column in enumerate(columns):
        x = margin if col_index == 0 else margin + col_w + gap
        y = header_h + 24
        for title, entries in column:
            d.rounded_rectangle((x, y + 8, x + 9, y + 47), radius=4, fill=GOLD)
            d.text((x + 28, y), title, font=font(37, True), fill=PURPLE)
            y += heading_h
            for name, level in entries:
                d.text((x + 28, y + 12), name, font=font(32, True), fill=WHITE)
                d.text((x + col_w - 10, y + 12), f"LVL {level}",
                       font=font(29, True), fill=GOLD, anchor="ra")
                d.line((x + 28, y + row_h - 4, x + col_w - 10, y + row_h - 4),
                       fill=LINE, width=2)
                y += row_h
            y += section_gap

    footer_y = height - 86
    d.line((margin, footer_y - 26, width - margin, footer_y - 26), fill=LINE, width=2)
    d.text((margin, footer_y), "KUSHINDO  /  ACTIVE FACTION PERKS",
           font=font(20, True), fill=MUTED)
    stamp = datetime.now(timezone.utc).strftime("UPDATED  %Y-%m-%d  %H:%M UTC")
    d.text((width - margin, footer_y), stamp, font=font(20, True),
           fill=GOLD, anchor="ra")

    img.save(OUTPUT, "PNG", optimize=True)
    print(f"Created {OUTPUT}: {width}x{height}, RGBA transparent; core perks excluded.")


def main():
    upgrades, state = get_api_data()
    details = get_faction_details()
    sections = build_sections(upgrades, state)
    draw_image(sections, state, details)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
