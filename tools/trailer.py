"""Shoot and edit the multi-camera trailer described in stunts/corkscrew/trailer.json.
Set the environment variable STUNT to another folder in stunts/ (e.g. bus) to film that one, into out/bus.mp4.
Usage: trailer.py shoot [take ...]   film takes (all by default); every cut in a take is one continuous jump
       trailer.py edit               grade, title, score and join the takes into out/trailer.mp4
       trailer.py edit take ...      only these takes, into out/test.mp4
       trailer.py restore            undo the graphics changes of an interrupted shoot"""

import json
import subprocess
import sys
import time
import wave
from concurrent.futures import ThreadPoolExecutor

from bng import call, lua
from run_stunt import NAME, ROOT, WORK, describe, load_stunt, prepare, run_car, verdict

T = json.loads((ROOT / "stunts" / NAME / "trailer.json").read_text(encoding="utf-8"))
FPS, FRAMES, OUT = T["fps"], WORK / "frames", ROOT / "out"
BUILD = OUT / ("trailer" if NAME == "corkscrew" else NAME)
W, H = 1920, 804
FONT = "C\\:/Windows/Fonts/bahnschrift.ttf"

QUALITY = {
    "GraphicOverallQuality": "Ultra",
    "GraphicMeshQuality": "Ultra",
    "GraphicTextureQuality": "Normal",
    "GraphicShadowsQuality": "Ultra",
    "GraphicLightingQuality": "Ultra",
    "GraphicCloudsQuality": "High",
    "GraphicClusteredQuality": "Ultra",
    "GraphicTerrainQuality": "High",
    "GraphicDynReflectionQuality": "High",
    "GraphicDynMirrorsQuality": "Ultra",
    "GraphicAnisotropic": 16,
    "GraphicAntialiasType": "smaa",
    "GraphicGrassDensity": 1,
    "PostFXSSAOGeneralQuality": "High",
    "PostFXSSREnabled": True,
    "PostFXSSRQuality": "High",
}
TRIES = 3  # a take that misses its landing is filmed again
SAVED = OUT / "graphics_before_filming.json"


def read_graphics():  # getValues() can be stale, so each value is read live
    return json.loads(
        lua(
            "local r = {} for k, v in pairs(settings.impl.getValues()) do "
            'if k:find("^Graphic") or k:find("^PostFX") then '
            "local live = settings.getValue(k) if live == nil then live = v end r[k] = live end end return jsonEncode(r)"
        )
    )


def set_graphics(values):
    (WORK / "graphics.json").write_text(json.dumps(values))
    lua('settings.setState(jsonReadFile("moviestunts/graphics.json")) return 1')
    for _ in range(
        12
    ):  # the first switch to a new quality rebuilds textures, which can block the game for a minute
        time.sleep(3)
        try:
            return lua("return 1")
        except OSError:
            pass
    raise TimeoutError("the game did not come back after changing graphics settings")


def film_quality(on):
    """Raise graphics to Ultra while filming. The player's own settings are kept on disk until
    they are restored, so an interrupted shoot can be undone with: trailer.py restore"""
    if on:
        if not SAVED.exists():
            SAVED.write_text(json.dumps(read_graphics(), indent=1))
        set_graphics(
            {"GraphicOverallQuality": "Ultra"}
        )  # the preset overwrites the rest, so it goes first
        set_graphics(QUALITY)
    elif SAVED.exists():
        before = json.loads(SAVED.read_text())
        set_graphics(before)
        for _ in range(10):  # the game applies them over a few seconds
            now = read_graphics()
            wrong = [k for k in QUALITY if now.get(k) != before.get(k)]
            if not wrong:
                break
            time.sleep(1.5)
        if wrong:
            print("not restored:", wrong, "- originals kept in", SAVED)
        else:
            SAVED.unlink()


def shoot(names):
    FRAMES.mkdir(parents=True, exist_ok=True)
    BUILD.mkdir(parents=True, exist_ok=True)
    stunt = load_stunt()
    stunt["time"] = max(12, stunt["time"] + 3)
    prepare()
    film_quality(True)
    call("toggle_ui", show=False)
    try:
        for take in T["takes"]:
            name = take["name"]
            if names and name not in names:
                continue
            shots = [
                {"skip": True, **o} if cam == "skip" else {"cam": T["cameras"][cam], "slow": 1, **o}
                for cam, o in take["cuts"]
            ]
            extra = {k: take[k] for k in ("offsetX",) if k in take}
            for attempt in range(TRIES):
                for f in FRAMES.glob(f"{name}_*.jpg"):
                    f.unlink()
                res = run_car(
                    take["car"],
                    stunt,
                    take.get("speed"),
                    timeout=250,
                    **extra,
                    capture={
                        "name": name,
                        "fps": FPS,
                        "rate": T["rate"],
                        "shots": shots,
                        "superSampling": T.get("superSampling", 1),
                    },
                )
                (BUILD / f"{name}.json").write_text(json.dumps(res))
                time.sleep(1.5)  # the last frames are still being written
                lost = res["frames"] - len(list(FRAMES.glob(f"{name}_*.jpg")))
                if lost > 1:
                    print(
                        f"warning: {name} lost {lost} frames; lower superSampling or rate in trailer.json"
                    )
                print(
                    f"{name}: {res['frames']} frames",
                    describe(res) if take.get("speed") != 0 else "",
                    flush=True,
                )
                if (
                    take.get("speed") == 0
                    or take.get("crash")
                    or verdict(res["samples"]) == ("LANDED", take.get("turns", 1))
                ):
                    break
    finally:
        call("toggle_ui", show=True)
        film_quality(False)


def frame_at(res, take, t):
    """Video frame for a moment in simulated time, allowing for slow motion."""
    i = max(k for k, c in enumerate(res["cuts"]) if c["t"] <= t + 1e-6)
    return res["cuts"][i]["frame"] + (t - res["cuts"][i]["t"]) * FPS / take["cuts"][i][1].get(
        "slow", 1
    )


def text(s, size, y, start, end, x="(w-text_w)/2", color="white"):
    s = s.replace(":", "\\:").replace("'", "")
    a = f"clip(min((t-{start})/0.35\\,({end}-t)/0.35)\\,0\\,1)"
    return f"drawtext=fontfile='{FONT}':text='{s}':fontsize={size}:fontcolor={color}:x={x}:y={y}:alpha='{a}':shadowx=2:shadowy=2:shadowcolor=black@0.5"


GRADE = (
    f"crop=iw:trunc(iw*{H}/{W}/2)*2,scale={W}:{H}:flags=lanczos,eq=contrast=1.10:saturation=1.10:brightness=-0.015,"
    "colorbalance=rs=-0.05:bs=0.07:rh=0.06:bh=-0.07,vignette=PI/5,noise=alls=4:allf=t,unsharp=5:5:0.5,format=yuv420p"
)


def speedometer(name, res):
    """Commands that update the speed shown in the picture, three frames at a time."""
    import numpy as np

    t = [p["t"] for p in res["samples"]]
    v = np.interp(
        res["frameTimes"],
        t,
        [(p["vx"] ** 2 + p["vy"] ** 2 + p["vz"] ** 2) ** 0.5 * 3.6 for p in res["samples"]],
    )
    (BUILD / f"{name}.speed").write_text(
        "".join(
            f"{i / FPS:.3f} drawtext@speed reinit 'text={v[i]:.0f} KM/H';\n"
            for i in range(0, len(v), 3)
        )
    )
    return (
        f"sendcmd=f={name}.speed,drawtext@speed=fontfile='{FONT}':text='0 KM/H':fontsize=40:fontcolor=0xFFB347:x=w-text_w-90:y=h-95"
        ":shadowx=2:shadowy=2:shadowcolor=black@0.5"
    )


def grade(take, res):
    vf, n = GRADE, res["frames"]
    if take.get("speed") == 0:  # the title shot
        vf += (
            ","
            + text(T["title"][0], 150, "h*0.34", 0.7, n / FPS - 0.2)
            + ","
            + text(T["title"][1], 38, "h*0.56", 1.3, n / FPS - 0.2)
        )
        vf += ",fade=t=in:d=0.6"
    else:
        kmh = round(max(s["vy"] for s in res["samples"] if s["y"] < 0) * 3.6)
        if T.get("speedometer"):
            vf += (
                ","
                + text(take["label"], 46, "h-100", 0.25, 2.8, x="90")
                + ","
                + speedometer(take["name"], res)
            )
        else:
            vf += (
                ","
                + text(take["label"], 46, "h-125", 0.25, 2.6, x="90")
                + ","
                + text(f"{kmh} KM/H", 28, "h-70", 0.45, 2.6, x="92", color="0xFFB347")
            )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-framerate",
            str(FPS),
            "-i",
            str(FRAMES / f"{take['name']}_%04d.jpg"),
            "-vf",
            vf,
            "-frames:v",
            str(n),
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-threads",
            "4",
            "-crf",
            "21",
            str(BUILD / f"{take['name']}.mp4"),
        ],
        check=True,
        cwd=BUILD,
    )


def score(takes, total):
    """Synthesised soundtrack: drone and pulse, engine and wind, hits on cuts and landings."""
    import numpy as np

    sr, rng = 44100, np.random.default_rng(1)
    N = int(total * sr)
    t = np.arange(N) / sr
    mix = np.zeros(N)

    def low(x, hz):  # FFT low-pass
        X = np.fft.rfft(x)
        f = np.fft.rfftfreq(len(x), 1 / sr)
        return np.fft.irfft(X / (1 + (f / hz) ** 4), len(x))

    def add(at, x, g):
        i = int(at * sr)
        if 0 <= i < N:
            m = min(len(x), N - i)
            mix[i : i + m] += g * x[:m]

    def env(d, decay):
        u = np.arange(int(d * sr)) / sr
        return u, np.exp(-u * decay)

    u, e = env(0.35, 14)
    kick = np.sin(2 * np.pi * (45 * u + 5 * (1 - np.exp(-u * 30)))) * e
    u, e = env(2.8, 1.8)
    boom = np.sin(2 * np.pi * (34 * u + 4 * (1 - np.exp(-u * 9)))) * e
    u, e = env(1.3, 5)
    crash = low(rng.normal(size=len(u)), 1800) * e
    crash /= np.abs(crash).max()
    for f, g in ((55, 0.10), (55.4, 0.10), (82.5, 0.06), (110.3, 0.035)):
        mix += g * np.sin(2 * np.pi * f * t) * (0.75 + 0.25 * np.sin(2 * np.pi * 0.11 * t))
    beat = 60 / 112
    for k in range(int(total / beat)):
        add(k * beat, kick, 0.30 if k % 4 == 0 else 0.16)
    wind_src = rng.normal(size=N)
    for off, take, res in takes:
        cuts = [c["frame"] / FPS for c in res["cuts"]]
        for c in cuts[1:]:
            add(off + c, kick, 0.35)
        if take.get("speed") == 0:  # the title shot
            add(0.7, boom, 0.6)
            continue
        s, d = res["samples"], res["frames"] / FPS
        lift = off + frame_at(res, take, next(p["t"] for p in s if p["y"] > res["lip"]["y"])) / FPS
        off_dmg = next(p["damage"] for p in s if p["y"] > res["lip"]["y"] + 1.6)
        land = (
            off
            + frame_at(
                res,
                take,
                next(
                    p["t"]
                    for p in s
                    if p["y"] > res["lip"]["y"] + 10 and p["damage"] > off_dmg + 50
                ),
            )
            / FPS
        )
        a, b = int(off * sr), int(lift * sr)
        n = max(b - a, 1)
        u = np.arange(n) / sr
        hz = np.linspace(62, 96, n)
        if "frameTimes" in res:  # the engine note follows the speed
            v = np.interp(res["frameTimes"], [p["t"] for p in s], [p["vy"] for p in s])
            hz = 42 + 1.6 * np.interp(u, np.arange(len(v)) / FPS, v)
        phase = 2 * np.pi * np.cumsum(hz) / sr
        eng = sum(np.sin(phase * h + h) / h for h in (1, 1.5, 2, 3, 4.5)) * (
            1 + 0.25 * np.sin(phase / 2)
        )
        eng = (
            low(eng + 0.5 * rng.normal(size=n), 900)
            * np.minimum(1, u / 0.15)
            * np.minimum(1, (n / sr - u) / 0.08)
        )
        add(off, eng, 0.13)
        c, dd = int(lift * sr), min(int(land * sr), N)
        if dd > c:
            w = low(wind_src[c:dd], 700)
            w /= np.abs(w).max() + 1e-9
            add(lift, w * np.sin(np.linspace(0, np.pi, len(w))) ** 0.7, 0.22)
        add(lift, boom, 0.35)
        add(land, boom, 0.75)
        add(land, crash, 0.45)
        add(land + 0.18, crash, 0.2)
    mix = np.tanh(mix * 1.3)
    mix *= (
        np.minimum(1, t / 0.5) * np.minimum(1, (total - t) / 1.2).clip(0) * 0.85 / np.abs(mix).max()
    )
    with wave.open(str(BUILD / "score.wav"), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes((mix * 32767).astype("<i2").tobytes())


def edit(names):
    takes, off = [], 0.0
    target = OUT / (
        "test.mp4" if names else "trailer.mp4" if NAME == "corkscrew" else f"{NAME}.mp4"
    )
    for take in T["takes"]:
        if names and take["name"] not in names:
            continue
        res = json.loads((BUILD / f"{take['name']}.json").read_text())
        takes.append((off, take, res))
        off += res["frames"] / FPS
    end = 3.0
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda x: grade(x[1], x[2]), takes))
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"color=black:s={W}x{H}:r={FPS}:d={end}",
            "-vf",
            text(T["end"], 44, "(h-text_h)/2", 0.3, end - 0.3) + ",format=yuv420p",
            "-c:v",
            "libx264",
            "-crf",
            "17",
            str(BUILD / "end.mp4"),
        ],
        check=True,
    )
    score(takes, off + end)
    (BUILD / "list.txt").write_text(
        "".join(f"file '{t['name']}.mp4'\n" for _, t, _ in takes) + "file 'end.mp4'\n"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "concat",
            "-i",
            str(BUILD / "list.txt"),
            "-i",
            str(BUILD / "score.wav"),
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(target),
        ],
        check=True,
    )
    for _, t, r in takes:
        if (
            t.get("speed") != 0
            and not t.get("crash")
            and verdict(r["samples"]) != ("LANDED", t.get("turns", 1))
        ):
            print("warning:", t["name"], "did not land the planned number of rolls")
    print(f"{target}  {off + end:.1f} s")


if __name__ == "__main__":
    if sys.argv[1:2] == ["shoot"]:
        shoot(sys.argv[2:])
    elif sys.argv[1:2] == ["edit"]:
        edit(sys.argv[2:])
    elif sys.argv[1:] == ["restore"]:
        film_quality(False)
    else:
        sys.exit(__doc__)
