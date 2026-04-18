"""Generate README screenshot of the migration scanner in action."""

from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

OUT = Path(__file__).parent / "screenshot.png"
W, H = 1400, 880


def font(size, bold=False):
    paths = [
        "C:/Windows/Fonts/consolab.ttf" if bold else "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/lucon.ttf",
    ]
    for p in paths:
        try:
            return ImageFont.truetype(p, size)
        except (OSError, IOError):
            continue
    return ImageFont.load_default()


img = Image.new("RGB", (W, H), color=(18, 22, 30))
d = ImageDraw.Draw(img)

# Terminal chrome
d.rectangle([0, 0, W, 42], fill=(34, 38, 48))
d.ellipse([15, 14, 34, 32], fill=(255, 95, 86))
d.ellipse([45, 14, 64, 32], fill=(255, 189, 46))
d.ellipse([75, 14, 94, 32], fill=(39, 201, 63))
d.text((W // 2 - 190, 13), "polymarket-v2-check — python main.py scan .", font=font(16, True), fill=(170, 170, 170))

# Header panel
y = 70
d.rectangle([20, y, W - 20, y + 120], outline=(80, 200, 240), width=2)
d.text((40, y + 12), "Polymarket V1 → V2 Migration Audit", font=font(22, True), fill=(80, 200, 240))
d.text((40, y + 48), "Project: /Users/dev/polymarket-arb", font=font(15), fill=(200, 200, 200))
d.text((40, y + 70), "Python files scanned: 15  |  Issues: 4 (4 critical, 0 high)", font=font(15), fill=(200, 200, 200))
d.text((40, y + 92), "2026-04-18 17:12 UTC", font=font(14), fill=(130, 130, 130))

# Summary table
y += 145
d.text((40, y), "Issue Summary by Category", font=font(17, True), fill=(80, 200, 240))
y += 32

d.rectangle([20, y, 480, y + 110], outline=(80, 90, 110), width=1)
ty = y + 15
d.text((40, ty), "Severity", font=font(15, True), fill=(80, 200, 240))
d.text((200, ty), "Category", font=font(15, True), fill=(80, 200, 240))
d.text((380, ty), "Count", font=font(15, True), fill=(80, 200, 240))
d.line([(30, ty + 24), (470, ty + 24)], fill=(60, 70, 90), width=1)
ty += 30

rows = [
    ("CRITICAL", "import",  "3"),
    ("CRITICAL", "package", "1"),
]
for sev, cat, cnt in rows:
    d.text((40, ty), sev, font=font(15, True), fill=(240, 120, 120))
    d.text((200, ty), cat, font=font(15), fill=(240, 240, 240))
    d.text((380, ty), cnt, font=font(15, True), fill=(255, 200, 100))
    ty += 26

# Issues section
y += 165
d.text((40, y), "IMPORT (3 issues)", font=font(18, True), fill=(80, 200, 240))
d.line([(20, y + 28), (W - 20, y + 28)], fill=(50, 60, 80), width=1)
y += 45

issue_rows = [
    ("CRITICAL", "src/poly_trader.py:8",  "imports legacy `py_clob_client.client`"),
    ("CRITICAL", "src/poly_trader.py:9",  "imports legacy `py_clob_client.clob_types`"),
    ("CRITICAL", "src/poly_trader.py:10", "imports legacy `py_clob_client.constants`"),
]
for sev, loc, msg in issue_rows:
    d.text((40, y), sev, font=font(14, True), fill=(240, 120, 120))
    d.text((180, y), loc, font=font(14), fill=(150, 200, 250))
    d.text((480, y), msg, font=font(14), fill=(230, 230, 230))
    y += 25

# Suggestion box
y += 15
d.text((60, y), "→ src/poly_trader.py:8  `from py_clob_client.client import ClobClient`",
       font=font(14), fill=(170, 170, 170))
y += 22
d.text((80, y), "SUGGESTION: from py_clob_client_v2.client import ClobClient",
       font=font(14, True), fill=(120, 220, 140))

# Deadline panel
y += 60
d.rectangle([20, y, W - 20, y + 180], outline=(240, 60, 60), width=2, fill=(45, 30, 30))
d.text((40, y + 15), "⏰  Migration deadline: April 22, 2026 ~11:00 UTC",
       font=font(20, True), fill=(255, 180, 180))
d.text((40, y + 55), "After cutover, legacy py-clob-client ceases functioning.",
       font=font(15), fill=(230, 200, 200))
d.text((40, y + 78), "Test against https://clob-v2.polymarket.com staging before then.",
       font=font(15), fill=(230, 200, 200))

d.text((40, y + 108), "Next steps:", font=font(15, True), fill=(255, 200, 200))
d.text((60, y + 132), "1. pip install py-clob-client-v2", font=font(14), fill=(200, 230, 200))
d.text((60, y + 152), "2. Update imports  →  3. Fix critical issues  →  4. Wrap USDC.e → pUSD",
       font=font(14), fill=(200, 230, 200))

img.save(OUT, "PNG", optimize=True)
print(f"Saved: {OUT}")
