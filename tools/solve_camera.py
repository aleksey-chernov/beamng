"""Work out where a film camera stood, from points measured in a frame.

Coordinates in metres: X right of the truck's travel, Y along its travel, Z up; origin on the road
under the truck's nose. Pixels are measured in the 1000-wide frames made from the clip, whose picture
has a thin border: 972 x 547 starting at 17, 10.
"""

import numpy as np

W, H, X0, Y0 = 972.0, 547.0, 17.0, 10.0


def axes(yaw, pitch, roll):
    """Yaw 0 looks along +Y, positive turns right. Roll positive turns the camera clockwise."""
    f = np.array([np.sin(yaw) * np.cos(pitch), np.cos(yaw) * np.cos(pitch), np.sin(pitch)])
    r = np.array([np.cos(yaw), -np.sin(yaw), 0.0])
    u = np.cross(r, f)
    return f, r * np.cos(roll) - u * np.sin(roll), u * np.cos(roll) + r * np.sin(roll)


def project(cam, pts):
    x, y, z, yaw, pitch, roll, foc = cam
    f, r, u = axes(yaw, pitch, roll)
    d = np.asarray(pts, float) - np.array([x, y, z])
    depth = np.maximum(d @ f, 0.05)
    return np.stack([X0 + W / 2 + foc * (d @ r) / depth, Y0 + H / 2 - foc * (d @ u) / depth], 1)


def solve(pts, px, guess, prior=None):
    """Least squares. prior: {index: (value, sigma)} for parameters known from elsewhere."""
    px, p = np.asarray(px, float), np.array(guess, float)
    prior = prior or {}

    def res(q):
        e = (project(q, pts) - px).ravel() / 6
        return np.concatenate([e, [(q[i] - v) / s for i, (v, s) in prior.items()]])

    lam, r = 1e-2, res(p)
    step = np.array([1e-4, 1e-4, 1e-4, 1e-6, 1e-6, 1e-6, 1e-2])
    for _ in range(400):
        J = np.stack([(res(p + step * (np.arange(7) == i)) - r) / step[i] for i in range(7)], 1)
        A = J.T @ J
        d = np.linalg.solve(A + lam * np.diag(np.diag(A) + 1e-9), -J.T @ r)
        r2 = res(p + d)
        if r2 @ r2 < r @ r:
            p, r, lam = p + d, r2, lam * 0.4
        else:
            lam *= 3
        if lam > 1e12:
            break
    return p, np.abs(project(p, pts) - px).max(1)


def show(name, cam, err):
    x, y, z, yaw, pitch, roll, foc = cam
    print(
        f"{name}: x {x:.2f} y {y:.2f} z {z:.2f} yaw {np.degrees(yaw):.1f} pitch {np.degrees(pitch):.1f} roll {np.degrees(roll):.1f}"
        f" hfov {np.degrees(2 * np.arctan(W / 2 / foc)):.1f}  worst point errors px {np.round(err).astype(int).tolist()}"
    )


if __name__ == "__main__":
    rad = np.radians
    TF, TR = -6.9, -19.1  # the film's 40 ft trailer, behind the nose
    # shot 1 starts, truck level. The truck comes towards the camera, its driver side to the right.
    pts = [
        (1.25, 0, 0.75),
        (-1.25, 0, 0.75),
        (-1.15, -1.4, 0),
        (1.15, -1.4, 0),
        (-1.3, TF, 4.1),
        (-1.3, TF, 1.2),
        (-1.3, TR, 4.1),
        (-1.3, TR, 1.2),
    ]
    px = [
        (447, 445),
        (637, 445),
        (668, 512),
        (487, 503),
        (768, 230),
        (778, 398),
        (895, 325),
        (903, 410),
    ]
    best = None
    for y in (4, 7, 11):
        for x in (-2, -4, -7):
            c, e = solve(
                pts,
                px,
                [x, y, 0.8, np.arctan2(-x, -y), rad(8), 0, 1000],
                {6: (1000, 150), 2: (0.8, 0.5)},
            )
            if best is None or (e @ e) < (best[1] @ best[1]):
                best = c, e
    a0 = best
    show("shot 1 start", *a0)
    f = a0[0][6]
    # shot 1 end, rig vertical on its nose: height is distance behind the nose, roof faces forward
    pts = [
        (1.3, 3.4, 6.9),
        (-1.3, 3.4, 6.9),
        (-1.3, 0.5, 6.9),
        (0, 0.3, 0.1),
        (1.0, 2.3, 2.9),
        (-1.0, 2.3, 2.9),
    ]
    px = [(607, 318), (728, 296), (765, 315), (725, 545), (662, 425), (737, 425)]
    best = None
    for y in (6, 10, 15, 20):
        for x in (-2, -5, -8):
            c, e = solve(
                pts,
                px,
                [x, y, 0.8, np.arctan2(-x, -y), rad(12), 0, f],
                {6: (f, 20), 2: (0.8, 0.4), 5: (0, 0.1)},
            )
            if best is None or (e @ e) < (best[1] @ best[1]):
                best = c, e
    show("shot 1 end", *best)
    # shot 2: head-on; the street's vanishing point and the trailer's width give yaw, pitch and distance
    for t, vp, half, mid in (
        (35.7, (497, 418), 25, 479),
        (36.7, (500, 418), 38, 485),
        (37.5, (505, 412), 54, 485),
        (40.0, (497, 412), 140, 447),
    ):
        foc = 950.0
        dist = 2.6 * foc / half
        print(
            f"shot 2 at {t}: distance {dist:.0f} m, truck {(mid - vp[0]) / foc * dist:+.1f} m from the camera's line, pitch {np.degrees(np.arctan((vp[1] - 283.5) / foc)):.1f}, yaw {np.degrees(np.arctan((503 - vp[0]) / foc)):+.1f}"
        )
