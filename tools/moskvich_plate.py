"""The Soviet number plate of 1980: white, four large digits and three smaller letters, as "12-34MHA"."""

import json

import moskvich_paint
import numpy as np

SIZE = (1024, 196)
BORDER, INSET = 5, 9  # pixels
WHITE, BLACK = 232, 25
DIGITS = 5  # characters before the letters, the dash included


def picture() -> bytes:
    width, height = SIZE
    pixels = np.full((height, width, 3), WHITE, np.uint8)
    pixels[INSET : height - INSET, INSET : width - INSET] = BLACK
    inside = INSET + BORDER
    pixels[inside : height - inside, inside : width - inside] = WHITE
    return moskvich_paint.png(pixels)


def design(background: str) -> bytes:
    def text(name: str, size: int, left: int, top: int, width: int, height: int) -> dict:
        box = {"position": "absolute", "left": left, "top": top, "width": width, "height": height}
        return {
            "name": name,
            "text": f"{{{name}}}",
            "font": "plateFE",
            "fontSize": size,
            "fit": "shrink",
            "color": "#141414",
            "style": box,
        }

    lines = [text("line1", 186, 50, 32, 560, 136), text("line2", 138, 640, 62, 340, 104)]
    plate = {
        "background": background,
        "emboss": 1,
        "limit": DIGITS,
        "size": SIZE,
        "root": {"name": "root", "children": lines},
    }
    return json.dumps(
        {
            "name": "USSR",
            "type": "licenseplate",
            "version": 3,
            "vars": {"plate": {"type": "string", "maxLength": 8, "default": "{d}{d}-{d}{d}MHA"}},
            "format": {"52-11": plate},
        },
        indent=1,
    ).encode()
