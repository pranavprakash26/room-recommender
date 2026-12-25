"""Photo analysis.

The first working version extracts dominant colors locally and returns
the same structured shape a vision-model integration will return later.
That keeps the Streamlit app usable without a paid API key while the
vision provider is chosen.

Planned vision-model output (JSON):
{
  "existing_furniture": ["sofa", "rug"],
  "windows": 2,
  "doors": 1,
  "colors": ["#d8cfc0", "#6b7c6f"],
  "style_guess": "scandinavian",
  "source": "vision-api"
}
"""

from collections import Counter
from io import BytesIO


def _dominant_colors(photo: bytes, count: int = 3) -> list[str]:
    """Extract a few representative colors from one photo."""
    try:
        from PIL import Image
    except ImportError:
        return []

    try:
        image = Image.open(BytesIO(photo)).convert("RGB")
    except Exception:
        return []

    image.thumbnail((80, 80))
    # Quantize to a small palette, then report the most common colors.
    quantized = image.quantize(colors=8)
    palette = quantized.getpalette() or []
    color_counts = Counter(quantized.getdata())

    colors: list[str] = []
    for palette_index, _ in color_counts.most_common(count):
        offset = palette_index * 3
        red, green, blue = palette[offset : offset + 3]
        colors.append(f"#{red:02x}{green:02x}{blue:02x}")
    return colors


def analyze_photos(photos: list[bytes], preferred_style: str) -> dict:
    """Return structured room analysis for the recommender.

    Existing furniture, windows, and doors are intentionally left empty
    in local-demo mode instead of being guessed. A vision API can fill
    those fields in a later milestone without changing the app contract.
    """
    colors: list[str] = []
    for photo in photos:
        for color in _dominant_colors(photo):
            if color not in colors:
                colors.append(color)

    return {
        "existing_furniture": [],
        "windows": None,
        "doors": None,
        "colors": colors[:6],
        "style_guess": preferred_style,
        "source": "local-demo",
        "notes": (
            "Dominant colors were extracted locally. Connect a vision "
            "model to detect existing furniture, windows, and doors."
        ),
    }
