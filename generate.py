import os
import sys
from datetime import datetime, timezone
from urllib.parse import urlencode

import requests
from PIL import Image, ImageDraw, ImageFont

FACTION_ID = os.getenv("TORN_FACTION_ID", "16247")
API_KEY = os.getenv("TORN_API_KEY")
OUTPUT = "perks.png"

# Kushindo palette. The canvas itself stays completely transparent.
GOLD = "#d7b45a"
PURPLE = "#b58bd1"
WHITE = "#f5f0f7"
MUTED = "#b9aebe"
RULE = (181, 139, 209, 105)
GOLD_RGBA = (215, 180, 90, 210)
PURPLE_RGBA = (181, 139, 209, 190)


def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def get_api_data():
    if not API_KEY:
        raise RuntimeError("Missing TORN_API_KEY secret.")
    url = f"https://api.torn.com/v2/faction/upgrades?{urlencode({'key': API_KEY})}"
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    data = response.json()
    if data.get("error"):
        err = data["error"]
        raise RuntimeError(f"Torn API error {err.get('code')}: {err.get('error')}")
    upgrades = data.get("upgrades")
    if not isinstance(upgrades, dict):
        raise RuntimeError("Unexpected Torn API response: 'upgrades' object is missing.")
    state = data.get("state")
    if state not in ("peace", "war"):
        raise RuntimeError(f"Unexpected faction upgrade state: {state!r}")
    return upgrades, state


def collect_entries(node, found=None, depth=0):
    if found is None:
        found = []
    if depth > 12:
        return found
    if isinstance(node, list):
        for item in node:
            collect_entries(item, found, depth + 1)
    elif isinstance(node, dict):
        name = node.get("name")
        level = node.get("level")
        if isinstance(name, str) and isinstance(level, (int, float, str)):
            found.append((name.strip(), str(level)))
        else:
            for value in node.values():
                if isinstance(value, (dict, list)):
                    collect_entries(value, found, depth + 1)
    return found


def build_sections(upgrades, state):
    sections = []

    core = upgrades.get("core", {})
    core_entries = collect_entries(core.get("upgrades", []) if isinstance(core, dict) else core)
    core_entries = list(dict.fromkeys(core_entries))
    if core_entries:
        sections.append(("CORE UPGRADES", core_entries))

    active_branches = upgrades.get(state, [])
    if not isinstance(active_branches, list):
        raise RuntimeError(f"Unexpected '{state}' branch format in Torn API response.")

    for branch in active_branches:
        if not isinstance(branch, dict):
            continue
        branch_name = branch.get("name", f"{state.title()} branch")
        entries = list(dict.fromkeys(collect_entries(branch.get("upgrades", []))))
        if entries:
            sections.append((f"{str(branch_name).upper()}  /  {state.upper()} ACTIVE", entries))

    if not sections:
        raise RuntimeError("No active upgrade levels found in Torn API response; refusing to publish an empty image.")
    return sections


def draw_image(sections, state):
    width = 1200
    margin = 76
    row_h = 50
    section_header_h = 58
    section_gap = 30
    total_rows = sum(len(entries) for _, entries in sections)
    height = max(430, 300 + len(sections) * (section_header_h + section_gap) + total_rows * row_h)
    height = min(height, 2600)

    # RGBA + zero alpha means no page-sized rectangle behind the content.
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Minimal gold accent and typography, with generous spacing.
    d.rounded_rectangle((margin, 35, margin + 72, 43), radius=4, fill=GOLD)
    d.text((margin, 65), "KUSHINDO", font=font(54, True), fill=GOLD)
    d.text((margin + 3, 130), "FACTION PERKS", font=font(23, True), fill=PURPLE)
    d.text((width - margin, 91), f"{state.upper()} LOADOUT", font=font(19, True),
           fill=MUTED, anchor="ra")
    d.text((width - margin, 122), "LIVE FACTION UPGRADES", font=font(15, True),
           fill=PURPLE, anchor="ra")

    d.line((margin, 174, width - margin, 174), fill=RULE, width=2)

    y = 198
    for section_name, entries in sections:
        # Section heading: no filled panel, just a slim gold marker.
        d.rounded_rectangle((margin, y + 5, margin + 6, y + 31), radius=3, fill=GOLD)
        title = section_name
        title_font = font(19, True)
        while d.textbbox((0, 0), title, font=title_font)[2] > width - 2 * margin - 30:
            title = title[:-4] + "..."
        d.text((margin + 22, y), title, font=title_font, fill=PURPLE)
        y += section_header_h

        for index, (name, level) in enumerate(entries):
            # Fine separators keep long lists readable without adding a background.
            if index:
                d.line((margin + 20, y, width - margin - 20, y),
                       fill=(181, 139, 209, 58), width=1)

            d.text((margin + 22, y + 10), name, font=font(20), fill=WHITE)

            badge_text = f"LEVEL {level}"
            badge_font = font(16, True)
            badge_box = d.textbbox((0, 0), badge_text, font=badge_font)
            badge_w = badge_box[2] - badge_box[0] + 30
            bx = width - margin - badge_w
            d.rounded_rectangle((bx, y + 6, bx + badge_w, y + 39),
                                radius=13, outline=PURPLE_RGBA, width=2)
            d.text((bx + 15, y + 13), badge_text, font=badge_font, fill=GOLD)
            y += row_h

        y += section_gap

    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d  %H:%M UTC")
    footer_y = height - 66
    d.line((margin, footer_y - 15, width - margin, footer_y - 15), fill=RULE, width=1)
    d.text((margin, footer_y), "KUSHINDO  /  CURRENT FACTION UPGRADES",
           font=font(14, True), fill=MUTED)
    d.text((width - margin, footer_y), f"UPDATED  {updated}",
           font=font(14, True), fill=GOLD, anchor="ra")

    img.save(OUTPUT, "PNG", optimize=True)
    print(f"Generated transparent {OUTPUT} ({width}x{height}) with {total_rows} active perk entries.")


def main():
    upgrades, state = get_api_data()
    sections = build_sections(upgrades, state)
    draw_image(sections, state)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
