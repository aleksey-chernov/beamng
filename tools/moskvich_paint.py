"""Paints the designs in src/stunts/eralash/liveries.json onto the Moskvich, whose own texture layout is unusable.

Every outside panel gets new texture coordinates, projected flat from the left, right, top, front or back. A design
is then a list of shapes in metres: s runs from the nose to the tail, h up from the ground, x to the car's left."""

import json
import re
import struct
import zlib
from dataclasses import dataclass
from functools import cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

PIXELS = 4096
NOSE = -2.15  # the model's y at s = 0; its x points to the car's left
BODY = "moskvich2140_body"
EDGE = 0.55  # a panel whose normal points up by more than this counts as top
STAR_WAIST = 0.45


@dataclass
class View:
    """A flat picture of the car: `across` by `up` metres, starting at these corners, in a part of the texture."""

    left: float
    bottom: float
    across: float
    up: float
    place: tuple[float, float, float, float]  # left, top, width, height as shares of the texture


SIDE_WIDTH, SIDE_HEIGHT = 4.5, 1.45
VIEWS = {
    "left": View(0, 0, SIDE_WIDTH, SIDE_HEIGHT, (0, 0, 1, 0.25)),
    "right": View(0, 0, SIDE_WIDTH, SIDE_HEIGHT, (0, 0.25, 1, 0.25)),
    "top": View(0, -0.9, SIDE_WIDTH, 1.8, (0, 0.5, 1, 0.27)),
    "front": View(-0.9, 0, 1.8, SIDE_HEIGHT, (0, 0.77, 0.5, 0.23)),
    "back": View(-0.9, 0, 1.8, SIDE_HEIGHT, (0.5, 0.77, 0.5, 0.23)),
}

FONT = "C:/Windows/Fonts/impact.ttf"
FONT_SIZE = 300
LEAN = 0.12  # how far the letters slant, as a share of their height


def lay_out(model: bytes) -> bytes:
    """The model with new texture coordinates on everything that carries the body paint."""
    text = model.decode("utf-8")
    return re.sub(r"<geometry .*?</geometry>", _lay_out_mesh, text, flags=re.S).encode()


def _lay_out_mesh(found: re.Match) -> str:
    mesh = found[0]
    if f'material="{BODY}' not in mesh:
        return mesh
    corners_at = re.search(r'<vertices .*?semantic="POSITION" source="#([^"]+)"', mesh, re.S)[1]
    numbers = re.search(
        rf'<source id="{re.escape(corners_at)}".*?<float_array[^>]*>(.*?)</float_array>', mesh, re.S
    )[1]
    points = np.array(numbers.split(), dtype=float).reshape(-1, 3)
    name = re.search(r'id="([^"]+)"', mesh)[1] + "-paint"
    places = []

    def repaint(group: re.Match) -> str:
        block = group[0]
        inputs = re.findall(r"<input [^>]*/>", block)
        stride = max(int(re.search(r'offset="(\d+)"', one)[1]) for one in inputs) + 1
        order = np.array(re.search(r"<p>(.*?)</p>", block, re.S)[1].split(), dtype=int)
        order = order.reshape(-1, stride)
        start = sum(len(part) for part in places)
        places.append(_places(points[order[:, 0]].reshape(-1, 3, 3)))
        order = np.c_[order[:, :2], np.arange(start, start + len(order))]
        kept = [one for one in inputs if 'semantic="VERTEX"' in one or 'semantic="NORMAL"' in one]
        kept.append(f'<input semantic="TEXCOORD" source="#{name}" offset="2" set="0"/>')
        head = re.match(r"<triangles [^>]*>", block)[0]
        listed = " ".join(map(str, order.ravel()))
        return f"{head}{''.join(kept)}<p>{listed}</p></triangles>"

    mesh = re.sub(
        rf'<triangles (?=[^>]*material="{BODY})[^>]*>.*?</triangles>', repaint, mesh, flags=re.S
    )
    uv = np.concatenate(places)
    source = (
        f'<source id="{name}"><float_array id="{name}-array" count="{uv.size}">'
        f"{' '.join(f'{v:.5f}' for v in uv.ravel())}</float_array><technique_common>"
        f'<accessor source="#{name}-array" count="{len(uv)}" stride="2">'
        '<param name="S" type="float"/><param name="T" type="float"/></accessor>'
        "</technique_common></source>"
    )
    return mesh.replace("<vertices ", source + "<vertices ", 1)


def _places(triangles: np.ndarray) -> np.ndarray:
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    normals /= np.linalg.norm(normals, axis=1)[:, None] + 1e-12
    x, y, z = triangles[..., 0], triangles[..., 1] - NOSE, triangles[..., 2]
    nx, ny, nz = normals.T
    facing = np.select(
        [nz > EDGE, (np.abs(nx) >= np.abs(ny)) & (nx > 0), np.abs(nx) >= np.abs(ny), ny < 0],
        ["top", "left", "right", "front"],
        "back",
    )
    flat = {"left": (y, z), "right": (y, z), "top": (y, x), "front": (x, z), "back": (x, z)}
    result = np.zeros((len(triangles), 3, 2))
    for side, view in VIEWS.items():
        here = facing == side
        across, up = flat[side]
        left, top, width, height = view.place
        u = left + np.clip((across[here] - view.left) / view.across, 0.002, 0.998) * width
        v = top + (1 - np.clip((up[here] - view.bottom) / view.up, 0.002, 0.998)) * height
        result[here] = np.stack([u, 1 - v], -1)
    return result.reshape(-1, 2)


def picture(design: dict) -> bytes:
    """The design as a PNG. A shape goes on the `on` views: a list out of side, top, front and back.
    Text on top is read from the car's left, or from its `readFrom`: front or back."""
    pixels = np.empty((PIXELS, PIXELS, 3), np.float32)
    pixels[:] = _color(design["base"])
    for side, view in VIEWS.items():
        left, top, width, height = (round(share * PIXELS) for share in view.place)
        part = pixels[top : top + height, left : left + width]
        names = {side, "side"} if side in ("left", "right") else {side}
        for shape in design["shapes"]:
            if not names & set(shape["on"]):
                continue
            if "text" in shape:
                _write(part, view, shape, side)
            else:
                for outline in _outlines(shape):
                    _fill(part, view, outline, _color(shape["color"]))
    return png(np.clip(pixels, 0, 255).round().astype(np.uint8))


def _color(code: str) -> np.ndarray:
    return np.array([int(code[i : i + 2], 16) for i in (1, 3, 5)], np.float32)


def _outlines(shape: dict) -> list[np.ndarray]:
    if "points" in shape:
        return [np.array(shape["points"], float)]
    if "star" in shape:
        x, y, size = shape["star"]
        turn = np.radians(90 + 36 * np.arange(10))
        reach = np.where(np.arange(10) % 2, size * STAR_WAIST, size)
        return [np.c_[x + reach * np.cos(turn), y + reach * np.sin(turn)]]
    if "burst" in shape:  # a ring of points around a middle
        x, y, outer, inner, count = shape["burst"]
        turn = np.pi / count * np.arange(count * 2)
        reach = np.where(np.arange(count * 2) % 2, inner, outer)
        return [np.c_[x + reach * np.cos(turn), y + reach * np.sin(turn)]]
    if "oval" in shape:
        x, y, across, up = shape["oval"]
        turn = np.linspace(0, 2 * np.pi, 48, endpoint=False)
        return [np.c_[x + across * np.cos(turn), y + up * np.sin(turn)]]
    if "arch" in shape:  # a band around a wheel arch
        x, y, inner, outer, start, end = shape["arch"]
        turn = np.radians(np.linspace(start, end, 40))
        ring = np.c_[np.cos(turn), np.sin(turn)]
        return [np.vstack([[x, y] + ring * outer, ([x, y] + ring * inner)[::-1]])]
    raise ValueError(f"Unknown shape {shape}")


def _write(part: np.ndarray, view: View, shape: dict, side: str) -> None:
    """Text that fills the box `at`: start, bottom, end, top."""
    start, bottom, end, top = shape["at"]
    height, width = part.shape[:2]
    rows, columns = np.mgrid[0:height, 0:width]
    across = ((columns + 0.5) / width * view.across + view.left - start) / (end - start)
    up = ((1 - (rows + 0.5) / height) * view.up + view.bottom - bottom) / (top - bottom)
    here = (across >= 0) & (across < 1) & (up >= 0) & (up < 1)
    across, up = across[here], up[here]
    reader = shape.get("readFrom")
    if reader == "front":
        across, up = up, across
    elif reader == "back":
        across, up = 1 - up, 1 - across
    elif side == "top":  # its up is the car's left, where the reader stands
        up = 1 - up
    elif side == "right":
        across = 1 - across
    letters = _letters(shape["text"])
    high, wide = letters.shape
    ink = letters[((1 - up) * high).astype(int), (across * wide).astype(int)][:, None]
    part[here] += (_color(shape["color"]) - part[here]) * ink


@cache
def _letters(text: str) -> np.ndarray:
    """How much ink each point of the slanted word has, cropped to the word."""
    font = ImageFont.truetype(FONT, FONT_SIZE)
    left, top, right, bottom = font.getbbox(text)
    word = Image.new("L", (right - left + FONT_SIZE, bottom - top))
    ImageDraw.Draw(word).text((-left, -top), text, font=font, fill=255)
    lean = Image.Transform.AFFINE
    word = word.transform(word.size, lean, (1, LEAN, -LEAN * word.height, 0, 1, 0), Image.BICUBIC)
    return np.asarray(word.crop(word.getbbox()), np.float32) / 255


def _fill(part: np.ndarray, view: View, outline: np.ndarray, color: np.ndarray) -> None:
    """Fills a polygon, its edge smoothed over a pixel."""
    height, width = part.shape[:2]
    corners = np.c_[
        (outline[:, 0] - view.left) / view.across * width,
        (1 - (outline[:, 1] - view.bottom) / view.up) * height,
    ]
    x0, y0 = np.maximum(np.floor(corners.min(0)).astype(int) - 2, 0)
    x1, y1 = np.minimum(np.ceil(corners.max(0)).astype(int) + 2, [width, height])
    if x0 >= x1 or y0 >= y1:
        return
    y, x = np.mgrid[y0:y1, x0:x1].astype(np.float32) + 0.5
    nearest, inside = np.full(x.shape, np.inf, np.float32), np.zeros(x.shape, bool)
    for (ax, ay), (bx, by) in zip(corners, np.roll(corners, -1, 0), strict=True):
        dx, dy = bx - ax, by - ay
        share = np.clip(((x - ax) * dx + (y - ay) * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
        nearest = np.minimum(nearest, np.hypot(x - ax - share * dx, y - ay - share * dy))
        crosses = (ay > y) != (by > y)
        if dy:
            inside ^= crosses & (x < (y - ay) / dy * dx + ax)
    cover = np.clip(np.where(inside, nearest, -nearest) + 0.5, 0, 1)[..., None]
    window = part[y0:y1, x0:x1]
    window += (color - window) * cover


def png(pixels: np.ndarray) -> bytes:
    height, width = pixels.shape[:2]
    rows = np.concatenate([np.zeros((height, 1), np.uint8), pixels.reshape(height, -1)], 1)

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        )

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    body = zlib.compress(rows.tobytes(), 3)
    return (
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", body) + chunk(b"IEND", b"")
    )


def material(name: str, texture: str, paint: dict) -> dict:
    """The game puts this on the body of a car whose paint design has this name."""
    stage = {**paint, "instanceDiffuse": False, "baseColorMap": texture}
    return {
        "name": f"{BODY}.skin.{name}",
        "mapTo": f"{BODY}.skin.{name}",
        "class": "Material",
        "version": 1.5,
        "activeLayers": 1,
        "Stages": [stage, {}, {}, {}],
        "dynamicCubemap": True,
        "materialTag0": "beamng",
        "materialTag1": "vehicle",
    }


def part(name: str) -> dict:
    return {
        "information": {"authors": "movie stunts", "name": f"Eralash {name}"},
        "slotType": "paint_design",
        "globalSkin": name,
    }


def load(path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
