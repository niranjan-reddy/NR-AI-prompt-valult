"""Generate ContextVault icons for Windows and Linux packaging."""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw


ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)


def _draw_icon() -> Image.Image:
    image = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    draw.rounded_rectangle((12, 12, 244, 244), radius=54, fill="#171b24", outline="#465166", width=8)
    draw.rounded_rectangle((40, 42, 216, 214), radius=30, fill="#202938", outline="#354256", width=4)

    # A prompt mark and a small vault dial stay legible at the common ICO sizes.
    draw.line(((78, 91), (111, 117), (78, 143)), fill="#67d5c2", width=13, joint="curve")
    draw.line(((123, 145), (166, 145)), fill="#e6edf7", width=12)
    draw.ellipse((139, 158, 194, 213), fill="#526b8b", outline="#9bb5d6", width=5)
    draw.ellipse((157, 176, 176, 195), fill="#171b24")
    draw.line(((166, 162), (166, 176)), fill="#e6edf7", width=5)

    return image


def create_icon(output_path: Path) -> Path:
    """Draw and save a clean multi-resolution ICO file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    image = _draw_icon()
    image.save(output_path, format="ICO", sizes=[(size, size) for size in ICON_SIZES])
    return output_path


def create_png(output_path: Path) -> Path:
    """Draw and save a 256-pixel PNG icon for Linux desktops."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    image = _draw_icon()
    image.save(output_path, format="PNG")
    return output_path


def main() -> None:
    """Parse the output path and generate the icon."""
    default_path = Path(__file__).resolve().with_name("ContextVault.ico")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=default_path, help="Destination .ico or .png file")
    arguments = parser.parse_args()
    if arguments.output.suffix.lower() == ".png":
        output_path = create_png(arguments.output)
    elif arguments.output.suffix.lower() == ".ico":
        output_path = create_icon(arguments.output)
    else:
        parser.error("The output filename must end with .ico or .png")
    print(f"Created {output_path}")


if __name__ == "__main__":
    main()