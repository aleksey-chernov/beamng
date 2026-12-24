"""Sculpt the driver's gloved hands and sleeves into mod/art/moviestunts/hands.json (needs numpy).

Coordinates, in metres, relative to the steering wheel rim where the hand grips it:
t along the rim (towards the top of the wheel), r outward from the hub, n towards the driver."""
import json, pathlib
import numpy as np

def capsule(p, a, b, ra, rb):
    a, b = np.array(a, float), np.array(b, float)
    h = np.clip(((p - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)[..., None]
    return np.linalg.norm(p - a - h * (b - a), axis=-1) - (ra + (rb - ra) * h[..., 0])

def blend(d1, d2, k):
    h = np.clip(0.5 + 0.5 * (d2 - d1) / k, 0, 1)
    return d2 + (d1 - d2) * h - k * h * (1 - h)

def around(angle, dist, t):  # a point around the rim tube; 0 = outward, 90 = towards the driver
    a = np.radians(angle)
    return (t, dist * np.cos(a), dist * np.sin(a))

WRIST = (-6.0, 2.2, 9.0)

def glove(p):  # signed distance in centimetres
    fingers, palm = None, None
    for i, t in enumerate((3.3, 1.15, -1.0, -3.0)):
        r = (0.98, 1.02, 0.98, 0.86)[i]
        path = [around(48, 4.6, t), around(10, 4.0, t * 1.02), around(-38, 3.0, t), around(-88, 2.6, t * .98), around(-140, 2.45, t * .96), around(-182, 2.35, t * .95)]
        f = None
        for k in range(len(path) - 1):
            s = capsule(p, path[k], path[k + 1], r * (1.12 - 0.05 * k), r * (1.07 - 0.05 * k))
            f = s if f is None else blend(f, s, 0.35)
        f = blend(f, np.linalg.norm(p - np.array(path[0]), axis=-1) - 1.25, 0.6)   # knuckle
        fingers = f if fingers is None else blend(fingers, f, 0.22)
        m = capsule(p, path[0], (t * 0.55 + WRIST[0] * 0.45, 3.4, 7.6), 1.25, 1.5)
        palm = m if palm is None else blend(palm, m, 1.0)
    d = blend(fingers, palm, 0.7)
    thumb = blend(capsule(p, (-2.0, 1.6, 6.6), (1.6, -0.3, 4.0), 1.6, 1.25), capsule(p, (1.6, -0.3, 4.0), (4.6, -1.5, 2.55), 1.2, 0.98), 0.5)
    d = blend(d, thumb, 0.9)
    d = blend(d, capsule(p, (-2.2, 3.2, 7.2), WRIST, 2.2, 2.5), 1.2)
    cuff = capsule(p, WRIST, (-8.9, 0.2, 10.7), 2.7, 3.1)
    seam = 0.10 * np.exp(-(((p - np.array(WRIST)) @ np.array((-0.72, -0.5, 0.42)) - 0.6) / 0.25) ** 2)
    return blend(d, cuff, 0.35) - seam

def surface_nets(fn, lo, hi, step):
    axes = [np.arange(l, h, step) for l, h in zip(lo, hi)]
    P = np.stack(np.meshgrid(*axes, indexing="ij"), -1)
    D = fn(P)
    n = np.array(D.shape) - 1
    acc, cnt = np.zeros((*n, 3)), np.zeros(tuple(n))
    corners = [np.array(c) for c in np.ndindex(2, 2, 2)]
    val = lambda c: D[c[0]:c[0] + n[0], c[1]:c[1] + n[1], c[2]:c[2] + n[2]]
    for a in corners:
        for ax in range(3):
            if a[ax]: continue
            b = a.copy(); b[ax] = 1
            da, db = val(a), val(b)
            m = (da < 0) != (db < 0)
            f = np.where(m, da / np.where(m, da - db, 1), 0)
            acc += np.where(m[..., None], a + f[..., None] * (b - a), 0); cnt += m
    on = cnt > 0
    idx = -np.ones(tuple(n), int); idx[on] = np.arange(on.sum())
    V = (np.argwhere(on) + acc[on] / cnt[on][:, None]) * step + np.array(lo)
    F = []
    for ax in range(3):
        u, v = (ax + 1) % 3, (ax + 2) % 3
        s0 = [slice(1, -1)] * 3; s0[ax] = slice(0, -1); s1 = list(s0); s1[ax] = slice(1, None)
        A, B = D[tuple(s0)] < 0, D[tuple(s1)] < 0
        for c in np.argwhere(A != B):
            base = c + 1; base[ax] = c[ax]
            q = []
            for du, dv in ((1, 1), (0, 1), (0, 0), (1, 0)):
                e = base.copy(); e[u] -= du; e[v] -= dv; q.append(idx[tuple(e)])
            if min(q) >= 0: F += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
    e = 0.05
    N = np.stack([fn(V + np.eye(3)[k] * e) - fn(V - np.eye(3)[k] * e) for k in range(3)], -1)
    return V, N / np.linalg.norm(N, axis=1, keepdims=True), np.array(F)

def sleeve():
    a, b = np.array((-8.4, 0.5, 10.4)), np.array((-28.0, -15.0, 21.0))
    d = (b - a) / np.linalg.norm(b - a)
    x = np.cross(d, (1, 0, 0)); x /= np.linalg.norm(x); y = np.cross(d, x)
    nu, nv = 60, 36
    s, th = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 2 * np.pi, nv, endpoint=False), indexing="ij")
    rad = 3.5 + 1.7 * s ** 0.8 + 0.24 * np.sin(s * 40 + 1.9 * np.sin(th) + 1.2 * np.sin(2 * th + s * 9)) * (0.4 + 0.6 * np.sin(th * 1.0 + 1) ** 2) + 0.35 * np.exp(-(s / 0.03) ** 2)
    V = a + s[..., None] * (b - a) + rad[..., None] * (np.cos(th)[..., None] * x + np.sin(th)[..., None] * y)
    du, dv = np.gradient(V, axis=0), np.roll(V, -1, 1) - np.roll(V, 1, 1)
    N = np.cross(dv, du); N /= np.linalg.norm(N, axis=-1, keepdims=True)
    out = np.cos(th)[..., None] * x + np.sin(th)[..., None] * y
    N *= np.sign((N * out).sum(-1, keepdims=True))
    F = []
    for i in range(nu - 1):
        for j in range(nv):
            p, q, r, t = i * nv + j, i * nv + (j + 1) % nv, (i + 1) * nv + (j + 1) % nv, (i + 1) * nv + j
            F += [(p, q, r), (p, r, t)]
    return V.reshape(-1, 3), N.reshape(-1, 3), np.array(F)

def pack(V, N, F):
    return {"verts": np.round(V / 100, 5).flatten().tolist(), "normals": np.round(N, 3).flatten().tolist(), "faces": F.flatten().tolist()}

if __name__ == "__main__":
    g = surface_nets(glove, (-14, -7, -5), (9, 10, 16), 0.32)
    s = sleeve()
    out = pathlib.Path(__file__).parent.parent / "mod/art/moviestunts/hands.json"
    out.write_text(json.dumps({"glove": pack(*g), "sleeve": pack(*s)}, separators=(",", ":")))
    print("glove", len(g[0]), "verts", len(g[2]), "tris; sleeve", len(s[2]), "tris;", out.stat().st_size // 1024, "KB")
