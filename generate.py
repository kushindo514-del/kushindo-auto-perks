import os
import sys
from datetime import datetime, timezone
from urllib.parse import urlencode

import requests
from PIL import Image, ImageDraw, ImageFont

FACTION_ID = os.getenv("TORN_FACTION_ID", "16247")
API_KEY = os.getenv("TORN_API_KEY")
OUTPUT = "perks.png"

BG = "#0d0b10"
PANEL = "#19131f"
PANEL_ALT = "#21182b"
GOLD = "#d7b45a"
PURPLE = "#b58bd1"
WHITE = "#f5f0f7"
MUTED = "#aa9eaf"
GREEN = "#9dcc9d"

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
    return upgrades

def label_for(obj):
    for key in ("name", "title", "branch", "upgrade"):
        value = obj.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None

def level_for(obj):
    for key in ("level", "current_level", "rank"):
        value = obj.get(key)
        if isinstance(value, (int, float, str)) and str(value).strip():
            return str(value)
    return None

def collect_entries(node, found=None, depth=0):
    if found is None:
        found = []
    if depth > 12:
        return found
    if isinstance(node, list):
        for item in node:
            collect_entries(item, found, depth + 1)
    elif isinstance(node, dict):
        name = label_for(node)
        level = level_for(node)
        if name and level is not None:
            found.append((name, level))
        else:
            for value in node.values():
                if isinstance(value, (dict, list)):
                    collect_entries(value, found, depth + 1)
    return found

def nice_category(key):
    return {
        "core": "CORE UPGRADES",
        "peace": "PEACE TREE",
        "war": "WAR TREE",
    }.get(key.lower(), key.replace("_", " ").upper())

def build_sections(upgrades):
    sections = []
    for key in ("core", "peace", "war"):
        value = upgrades.get(key, [] if key != "core" else {})
        entries = collect_entries(value)
        # Remove duplicate name/level pairs while preserving API order.
        entries = list(dict.fromkeys(entries))
        if entries:
            sections.append((nice_category(key), entries))
    if not sections:
        raise RuntimeError("No named upgrade levels found in Torn API response; refusing to publish an empty image.")
    return sections

def draw_image(sections):
    width = 1200
    margin = 64
    section_gap = 22
    row_h = 43
    header_h = 78
    footer_h = 76
    total_rows = sum(len(entries) for _, entries in sections)
    height = max(700, 250 + len(sections) * (header_h + 22) + total_rows * row_h + footer_h)
    height = min(height, 2200)

    img = Image.new("RGB", (width, height), BG)
    d = ImageDraw.Draw(img)

    # restrained gold and violet accents
    d.rectangle((0, 0, width, 12), fill=GOLD)
    d.text((margin, 48), "KUSHINDO", font=font(54, True), fill=GOLD)
    d.text((margin + 4, 112), "FACTION PERKS", font=font(25, True), fill=PURPLE)
    d.text((width - margin, 70), "EMPTY HEART. CLEAR MIND. BOUNDLESS SPIRIT.",
           font=font(15, True), fill=MUTED, anchor="ra")
    d.line((margin, 166, width - margin, 166), fill="#493654", width=2)

    y = 194
    for section_name, entries in sections:
        block_h = 62 + len(entries) * row_h
        d.rounded_rectangle((margin, y, width - margin, y + block_h),
                            radius=18, fill=PANEL, outline="#3c2d48", width=2)
        d.rounded_rectangle((margin, y, width - margin, y + 58),
                            radius=18, fill=PANEL_ALT)
        d.rectangle((margin, y + 38, width - margin, y + 58), fill=PANEL_ALT)
        d.rectangle((margin, y, margin + 8, y + 58), fill=GOLD)
        d.text((margin + 28, y + 15), section_name, font=font(22, True), fill=PURPLE)

        row_y = y + 67
        for index, (name, level) in enumerate(entries):
            if index:
                d.line((margin + 26, row_y, width - margin - 26, row_y),
                       fill="#33283b", width=1)
            d.text((margin + 30, row_y + 9), name, font=font(19), fill=WHITE)
            badge_text = f"LEVEL {level}"
            badge_box = d.textbbox((0, 0), badge_text, font=font(16, True))
            badge_w = badge_box[2] - badge_box[0] + 28
            bx = width - margin - 28 - badge_w
            d.rounded_rectangle((bx, row_y + 5, bx + badge_w, row_y + 36),
                                radius=12, fill="#33243e", outline=PURPLE, width=1)
            d.text((bx + 14, row_y + 10), badge_text, font=font(16, True), fill=GOLD)
            row_y += row_h
        y += block_h + section_gap

    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    d.line((margin, height - 76, width - margin, height - 76), fill="#493654", width=2)
    d.text((margin, height - 55), "KUSHINDO  |  ACTIVE FACTION UPGRADES",
           font=font(15, True), fill=MUTED)
    d.text((width - margin, height - 55), f"UPDATED {updated}",
           font=font(15, True), fill=GOLD, anchor="ra")

    img.save(OUTPUT, "PNG", optimize=True)
    print(f"Generated {OUTPUT} ({width}x{height}) with {sum(len(x[1]) for x in sections)} perk entries.")

def main():
    upgrades = get_api_data()
    sections = build_sections(upgrades)
    draw_image(sections)

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
