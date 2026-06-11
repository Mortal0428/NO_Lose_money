"""Generate premium black & white icon with NoLoseMoney cursive text."""
from PIL import Image, ImageDraw, ImageFont
import math
import os


def find_cursive_font(size: int):
    """Try to find a cursive/script font on the system."""
    candidates = [
        "C:\\Windows\\Fonts\\ItaliCad.ttf",      # Monotype Corsiva
        "C:\\Windows\\Fonts\\playi.ttf",          # Playfair Display
        "C:\\Windows\\Fonts\\MISTRAL.TTF",        # Mistral (handwriting)
        "C:\\Windows\\Fonts\\SCRIPTBL.TTF",       # Script Bl
        "C:\\Windows\\Fonts\\Brush Script Std.ttf",
        "C:\\Windows\\Fonts\\PALASCRIPT.ttf",     # Palace Script
        "C:\\Windows\\Fonts\\PARCHM__.TTF",       # Parchment
        "C:\\Windows\\Fonts\\SnellRoundhand.ttf",
        "C:\\Windows\\Fonts\\Edwardian.TTF",      # Edwardian Script
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return None


def create_icon(output_path: str = "assets/NoLoseMoney.ico") -> None:
    sizes = [256, 128, 64, 48, 32, 16]
    images = []

    for size in sizes:
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        cx, cy = size // 2, size // 2

        # ── Black circle background ──
        r = int(size * 0.48)
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill="#111111")

        # ── Thin white border ring ──
        r_ring = int(size * 0.46)
        draw.ellipse((cx - r_ring, cy - r_ring, cx + r_ring, cy + r_ring),
                      outline="#ffffff", width=max(1, size // 80))

        # ── Inner decorative ring ──
        r_inner = int(size * 0.38)
        draw.ellipse((cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner),
                      outline="#555555", width=max(1, size // 120))

        # ── "$" symbol top center ──
        dollar_size = int(size * 0.28)
        dollar_font = ImageFont.truetype("arialbd.ttf", dollar_size) if os.path.exists("C:\\Windows\\Fonts\\arialbd.ttf") else ImageFont.load_default()
        dollar_bbox = draw.textbbox((0, 0), "$", font=dollar_font)
        dw = dollar_bbox[2] - dollar_bbox[0]
        dx = (size - dw) / 2 - dollar_bbox[0]
        dy = size * 0.12
        draw.text((dx, dy), "$", fill="#ffffff", font=dollar_font)

        # ── "NoLoseMoney" cursive text ──
        text = "NoLoseMoney"
        text_size = int(size * 0.13)
        cursive_font = find_cursive_font(text_size)
        if cursive_font is None:
            cursive_font = ImageFont.truetype("C:\\Windows\\Fonts\\arial.ttf", text_size) if os.path.exists("C:\\Windows\\Fonts\\arial.ttf") else ImageFont.load_default()

        bbox = draw.textbbox((0, 0), text, font=cursive_font)
        tw = bbox[2] - bbox[0]
        tx = (size - tw) / 2 - bbox[0]
        ty = size * 0.55
        draw.text((tx, ty), text, fill="#ffffff", font=cursive_font)

        # ── Small decorative line under text ──
        line_y = int(size * 0.76)
        line_hw = int(size * 0.18)
        draw.line([(cx - line_hw, line_y), (cx + line_hw, line_y)],
                  fill="#888888", width=max(1, size // 100))

        images.append(img)

    images[0].save(
        output_path,
        format="ICO",
        sizes=[(s, s) for s in sizes],
        append_images=images[1:],
    )
    print(f"Icon saved: {output_path} ({os.path.getsize(output_path) // 1024} KB)")


if __name__ == "__main__":
    os.makedirs("assets", exist_ok=True)
    create_icon("assets/NoLoseMoney.ico")