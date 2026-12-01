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
        name, ability = node.get("name"), node.get("ability")
        if isinstance(name, str) and isinstance(ability, str):
            found.append((name.strip(), ability.strip()))
        else:
            for value in node.values():
                if isinstance(value, (dict, list)):
                    collect_entries(value, found, depth + 1)
    return found


def build_sections(upgrades, state):
    # Show only the currently active Peace or War branch; never include core perks.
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


def fit_font(draw, text, max_width, start_size, bold=True, min_size=14):
    # Keep shrinking until the complete single-line string fits the available width.
    for size in range(start_size, min_size - 1, -1):
        f = font(size, bold)
        if draw.textbbox((0, 0), text, font=f)[2] <= max_width:
            return f
    return font(min_size, bold)


def wrap_text(draw, text, fnt, max_width):
    words = text.split()
    lines, current = [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and draw.textbbox((0, 0), candidate, font=fnt)[2] > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def draw_image(sections, state, details):
    # Transparent dashboard: fixed width, readable type, clean outlined panels.
    width = 1800
    margin = 105
    gap = 110
    two_col_w = (width - 2 * margin - gap) // 2
    # Keep effects at a uniform 50px. Use full-width panels when needed;
    # wrap long effects and grow each row so no text escapes its container.
    measure = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    effect_font = font(50, True)

    def clean_effect(ability):
        effect = ability or "Effect details unavailable"
        effect = " ".join(effect.replace("\r", " ").replace("\n", " ").split())
        return effect.removeprefix("Faction:").strip()

    needs_full_width = any(
        measure.textbbox((0, 0), clean_effect(ability), font=effect_font)[2] > two_col_w - 56
        for _, entries in sections for _, ability in entries
    )
    columns = [sections, []] if needs_full_width else split_columns(sections)
    col_count = 1 if needs_full_width else 2
    col_gap = 0 if col_count == 1 else gap
    col_w = (width - 2 * margin - col_gap) // col_count
    heading_h = 126
    section_gap = 42
    panel_pad = 24
    row_min_h = 132
    line_step = 62
    text_width = col_w - 56

    # Precompute wrapped lines and row heights for both sizing and drawing.
    laid_out_columns = []
    for column in columns:
        laid_out = []
        for title, entries in column:
            rows = []
            for _, ability in entries:
                lines = wrap_text(measure, clean_effect(ability), effect_font, text_width)
                row_height = max(row_min_h, len(lines) * line_step + 30)
                rows.append((lines, row_height))
            laid_out.append((title, entries, rows))
        laid_out_columns.append(laid_out)

    col_heights = [
        sum(heading_h + sum(row_height for _, row_height in rows)
            + section_gap + panel_pad * 2
            for _, _, rows in col)
        for col in laid_out_columns
    ]
    header_h = 480
    footer_h = 150
    height = header_h + max(col_heights, default=0) + footer_h + 30

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Header identity and status.
    d.rounded_rectangle((margin, 48, margin + 125, 62), radius=7, fill=GOLD)
    d.rounded_rectangle((width - margin - 125, 48, width - margin, 62),
                        radius=7, fill=PURPLE)
    d.text((width // 2, 55), "KUSHINDO", font=font(126, True),
           fill=GOLD, anchor="ma")
    d.text((width // 2, 205), "EMPTY HEART  •  CLEAR MIND  •  BOUNDLESS SPIRIT",
           font=font(29, True), fill=PURPLE, anchor="ma")

    mode_text = f"{state.upper()} MODE"
    mode_font = font(45, True)
    mode_box = d.textbbox((0, 0), mode_text, font=mode_font)
    mode_w = mode_box[2] - mode_box[0] + 72
    mode_color = GOLD if state == "war" else PURPLE
    mode_y = 270
    d.rounded_rectangle((width // 2 - mode_w // 2, mode_y,
                         width // 2 + mode_w // 2, mode_y + 70),
                        radius=24, outline=mode_color, width=3)
    d.ellipse((width // 2 - mode_w // 2 + 22, mode_y + 27,
               width // 2 - mode_w // 2 + 38, mode_y + 43),
              fill=mode_color)
    d.text((width // 2 + 12, mode_y + 35), mode_text,
           font=mode_font, fill=WHITE, anchor="mm")

    info = [details[k] for k in ("respect", "rank") if details.get(k)]
    if info:
        d.text((width // 2, 385), "   •   ".join(info), font=font(35, True),
               fill=GOLD, anchor="ma")
    d.line((margin, header_h - 12, width - margin, header_h - 12),
           fill=LINE, width=3)
    d.line((margin + 190, header_h - 4, width - margin - 190, header_h - 4),
           fill=(215, 180, 90, 105), width=2)

    for col_index, column in enumerate(laid_out_columns):
        x = margin if col_count == 1 or col_index == 0 else margin + col_w + gap
        y = header_h + 22
        for title, entries, rows in column:
            panel_top = y
            panel_height = panel_pad * 2 + heading_h + sum(row_height for _, row_height in rows)
            d.rounded_rectangle(
                (x, panel_top, x + col_w, panel_top + panel_height),
                radius=22, outline=(181, 139, 209, 175), width=2
            )
            d.rounded_rectangle((x + 22, y + 22, x + 32, y + 73),
                                radius=5, fill=GOLD)
            title_font = fit_font(d, title, col_w - 92, 54, True, 36)
            d.text((x + 52, y + 18), title, font=title_font, fill=PURPLE)
            d.line((x + 24, y + 98, x + col_w - 24, y + 98),
                   fill=LINE, width=2)
            y += heading_h

            for lines, row_height in rows:
                # Center each line in the row; the row expands for wrapped effects.
                text_block_height = len(lines) * line_step
                first_line_y = y + (row_height - text_block_height) // 2 + line_step // 2
                for line_index, line in enumerate(lines):
                    d.text(
                        (x + col_w // 2, first_line_y + line_index * line_step),
                        line,
                        font=effect_font,
                        fill=WHITE,
                        anchor="mm",
                    )

                d.line((x + 28, y + row_height - 5, x + col_w - 28,
                        y + row_height - 5), fill=(181, 139, 209, 105), width=2)
                y += row_height

            y = panel_top + panel_height + section_gap

    footer_y = height - 92
    d.line((margin, footer_y - 28, width - margin, footer_y - 28),
           fill=LINE, width=2)
    d.text((margin, footer_y), "KUSHINDO  /  LIVE FACTION UPGRADES",
           font=font(25, True), fill=MUTED)
    stamp = datetime.now(timezone.utc).strftime("UPDATED  %Y-%m-%d  %H:%M UTC")
    d.text((width - margin, footer_y), stamp, font=font(25, True),
           fill=GOLD, anchor="ra")

    # Write atomically and verify transparency before replacing the last good image.
    temp_output = OUTPUT + ".tmp.png"
    img.save(temp_output, "PNG", optimize=True)
    with Image.open(temp_output) as check:
        check.load()
        if check.mode != "RGBA" or check.getchannel("A").getextrema()[0] != 0:
            raise RuntimeError("Generated image failed transparent PNG validation.")
        if check.width != width or check.height != height:
            raise RuntimeError("Generated image dimensions failed validation.")
    os.replace(temp_output, OUTPUT)
    print(f"Created {OUTPUT}: {width}x{height}, transparent RGBA; numeric perk effects; core excluded.")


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
