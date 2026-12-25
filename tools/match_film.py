"""Match the truck flip's cameras to the film: py -3.12 tools/flip.py fly; py -3.12 tools/match_film.py

Marks were measured by eye in frames of the reference clip (see solve_camera.py for the pixel frame).
For each one, find the moment the game's rig is at the film's angle, then the camera that puts the
game's rig on the film's marks. Writes stunts/truckflip/shots.json.
"""

import json
import pathlib

import numpy as np
from solve_camera import solve

ROOT = pathlib.Path(__file__).resolve().parent.parent
FPS = 30
rad, deg = np.radians, np.degrees


def load(name):
    """Test flight of one shot, recorded at that shot's own spot on the street."""
    global S, T, ANG, ROAD, BEHIND
    d = json.load(open(ROOT / f"out/flight_{name}.json"))
    S, ROAD = d["samples"], np.array(d["road"])
    T = np.array([p["t"] for p in S])
    ANG = angle("trailer")
    BEHIND = (road(-2, 0) - road(-2, -60)) / 60  # slope of the street behind the truck


def angle(part):
    return np.array(
        [(deg(np.arctan2(-p[part]["f"][2], p[part]["u"][2])) + 380) % 360 - 20 for p in S]
    )


def when(d):  # first moment the trailer reaches d degrees
    return float(T[np.argmax((d <= ANG) & (T > 1.45))])


# the rig's own points: metres right of its centreline, behind its reference node, above it
CX = {"truck": 0.4255, "trailer": 1.29}
P = {
    "bumperR": ("truck", 1.2, -3.4, 0.0),
    "bumperL": ("truck", -1.2, -3.4, 0.0),
    "wheelL": ("truck", -1.2, -2.2, -0.76),
    "wheelR": ("truck", 1.2, -2.2, -0.76),
    "nose": ("truck", 0, -3.3, -0.3),
    "FTL": ("trailer", -1.3, -8.4, 2.9),
    "FTR": ("trailer", 1.3, -8.4, 2.9),
    "FBL": ("trailer", -1.3, -8.4, 0.0),
    "FBR": ("trailer", 1.3, -8.4, 0.0),
    "RTL": ("trailer", -1.3, 6.1, 2.9),
    "RTR": ("trailer", 1.3, 6.1, 2.9),
    "RBL": ("trailer", -1.3, 6.1, 0.0),
    "RBR": ("trailer", 1.3, 6.1, 0.0),
}


def road(x, y):
    return float(np.interp(y, ROAD[:, 0], ROAD[:, 2] if x < -4 else ROAD[:, 3]))


def point(name, t):
    if name == "VP":  # the far end of the street, behind the truck
        return np.array([0, -1e5, -1e5 * BEHIND])
    part, x, y, z = P[name]

    def at(k):
        return np.array([np.interp(t, T, [p[part][k][i] for p in S]) for i in range(3)])

    f, u = at("f"), at("u")
    f /= np.linalg.norm(f)
    u /= np.linalg.norm(u)
    return at("p") + np.cross(f, u) * (x - CX[part]) - f * y + u * z


# film time, trailer angle there, marks
SHOT1 = [
    (
        33.833,
        None,
        {
            "bumperR": (447, 445),
            "bumperL": (637, 445),
            "wheelL": (668, 512),
            "wheelR": (487, 503),
            "FTL": (768, 230),
            "FBL": (778, 398),
            "VP": (1024, 425),
        },
    ),
    (
        34.333,
        25,
        {
            "bumperL": (668, 430),
            "bumperR": (478, 425),
            "wheelL": (690, 505),
            "FTL": (736, 150),
            "FBL": (780, 308),
            "FTR": (600, 188),
            "RTL": (858, 152),
            "VP": (1045, 435),
        },
    ),
    (
        34.833,
        63,
        {
            "FTR": (608, 148),
            "FTL": (730, 117),
            "FBL": (787, 242),
            "bumperR": (622, 440),
            "bumperL": (775, 475),
            "VP": (1060, 455),
        },
    ),
    (
        35.5,
        92,
        {
            "FTR": (607, 318),
            "FTL": (728, 296),
            "FBL": (765, 315),
            "nose": (725, 545),
            "VP": (1030, 530),
        },
    ),
]
SHOT2 = [
    (
        35.7,
        88,
        {
            "RTR": (468, 270),
            "RTL": (491, 270),
            "FTR": (468, 376),
            "FTL": (491, 376),
            "VP": (497, 418),
        },
    ),
    (
        36.7,
        98,
        {
            "RTR": (466, 222),
            "RTL": (505, 222),
            "FTR": (466, 373),
            "FTL": (505, 373),
            "VP": (500, 418),
        },
    ),
    (
        40.0,
        None,
        {
            "RBR": (372, 307),
            "RBL": (508, 307),
            "RTR": (369, 432),
            "RTL": (512, 437),
            "VP": (497, 412),
        },
    ),
]


def smooth_map(x, xs, ys):
    """Monotone cubic through the points: film time to simulated time without jumps in speed."""
    xs, ys = np.array(xs, float), np.array(ys, float)
    h, d = np.diff(xs), np.diff(ys) / np.diff(xs)
    m = np.concatenate(
        [[d[0]], [2 / (1 / d[i] + 1 / d[i + 1]) for i in range(len(d) - 1)], [d[-1]]]
    )
    i = np.clip(np.searchsorted(xs, x) - 1, 0, len(h) - 1)
    u = (x - xs[i]) / h[i]
    return (
        (2 * u**3 - 3 * u**2 + 1) * ys[i]
        + (u**3 - 2 * u**2 + u) * h[i] * m[i]
        + (-2 * u**3 + 3 * u**2) * ys[i + 1]
        + (u**3 - u**2) * h[i] * m[i + 1]
    )


def shot(name, marks, start, end, anchors, foc, dist, height):
    frames = np.arange(start, end - 1e-6, 1 / FPS)
    sim = smooth_map(frames, *zip(*anchors))
    keys, prev = [], None
    for t, _, px in marks:
        ts = float(smooth_map(np.array([t]), *zip(*anchors))[0])
        names = list(px)
        pts = [point(n, ts) for n in names]
        aim = np.mean([p for n, p in zip(names, pts) if n != "VP"], 0)
        best = None
        for d in dist:
            for side in (-3, -6, -10) if name == "shot1" else (0, 2):
                c = np.array([aim[0] + side, aim[1] + d, 0, 0, rad(8), 0, foc])
                for _ in range(
                    4
                ):  # the height above the road is known; repeat as the position settles
                    c[2] = road(c[0], c[1]) + height
                    v = aim - c[:3]
                    if not c[3]:
                        c[3] = np.arctan2(v[0], v[1])
                    c, e = solve(
                        pts,
                        [px[n] for n in names],
                        c,
                        {6: (foc, 1), 2: (c[2], 0.05), 5: (0, 0.005)},
                    )
                if np.isfinite(e).all() and (best is None or e @ e < best[1] @ best[1]):
                    best = c, e
        c, e = best
        yaw = deg(c[3]) % 360
        if name == "shot2" and yaw < 90:
            yaw += 360
        H = 547.0
        fov = deg(2 * np.arctan(H / 2 / c[6]))
        keys.append(
            [
                (t - start) * FPS,
                *map(float, c[:3]),
                float(yaw),
                float(deg(c[4])),
                float(deg(c[5])),
                float(fov),
            ]
        )
        print(
            f"{name} film {t:.2f} = sim {ts:.2f} rig {np.interp(ts, T, ANG):.0f} deg | eye {c[0]:.1f} {c[1]:.1f} {c[2] - road(c[0], c[1]):.2f} yaw {yaw:.1f} pitch {deg(c[4]):.1f} roll {deg(c[5]):.1f} vfov {fov:.1f} | errors",
            dict(zip(names, np.round(e).astype(int).tolist())),
        )
    return {"name": name, "cam": keys, "frames": [float(x) for x in sim], "film": [start, end]}


if __name__ == "__main__":
    lift = json.load(open(ROOT / "stunts/truckflip/stunt.json"))["flipAt"]
    load("shot1")
    s1 = shot(
        "shot1",
        SHOT1,
        33.7667,
        35.6,
        [
            (33.7667, lift - 0.27),
            (34.05, lift + 0.02),
            (34.333, when(25)),
            (34.833, when(63)),
            (35.6, when(93)),
        ],
        1105,
        (8, 14, 22),
        0.77,
    )
    load("shot2")
    land = when(172)
    s2 = shot(
        "shot2",
        SHOT2,
        35.6,
        40.2,
        [
            (35.6, when(87)),
            (36.75, when(98)),
            (37.0, when(110)),
            (37.5, when(148)),
            (37.7, land),
            (38.1, land + 0.4),
            (40.2, land + 2.5),
        ],
        950,
        (20, 50, 90),
        0.9,
    )
    (ROOT / "stunts/truckflip/shots.json").write_text(json.dumps([s1, s2]))
