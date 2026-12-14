"""Independent V02 oracle. No access to the choice made by the generator."""
from PIL import ImageColor

COLORS = dict(red="#ff0000", green="#00ff00", blue="#0000ff", yellow="#ffff00",
              cyan="#00ffff", magenta="#ff00ff")
POSITIONS = ("TL", "TR", "BL", "BR")


def classify(before, after):
    """Reject non-uniform blocks, partial updates, extra changes or alpha changes."""
    w, h = before.size
    if (after.size != (w, h) or w % 2 or h % 2 or not w or not h
            or before.mode != "RGBA" or after.mode != "RGBA"):
        raise ValueError("Invalid frame geometry")
    palette = {ImageColor.getrgb(v) + (255,): k for k, v in COLORS.items()}
    changes = []
    for idx, name in enumerate(POSITIONS):
        x, y = idx % 2 * (w // 2), idx // 2 * (h // 2)
        box = (x, y, x + w // 2, y + h // 2)
        a, b = before.crop(box), after.crop(box)
        if a.tobytes() == b.tobytes():
            continue
        color = b.getpixel((0, 0))
        if (color not in palette or b.getcolors(1) is None or
                a.getcolors(1) is None or a.getpixel((0, 0)) == color):
            raise ValueError("Unexpected pixel change")
        changes.append((name, palette[color]))
    if len(changes) != 1:
        raise ValueError("Expected exactly one changed quadrant")
    return changes[0]
