"""Cut the filmed truck flip: out/truckflip.mp4, and out/truckflip_compare.mp4 with the film clip above it.
The comparison holds film footage, so it stays in out/, which is not in git."""

import json
import subprocess
import wave

import numpy as np
from flip import ROOT, USER

OUT, FPS, SR = ROOT / "out", 30, 44100
SHOTS = json.loads((ROOT / "stunts/truckflip/shots.json").read_text())
GRADE = (
    "crop='min(iw,ih*16/9)':ih,scale=1920:1080:flags=lanczos,eq=gamma=1.65:contrast=1.1:saturation=1.1,"
    "colorbalance=rs=0.03:gs=-0.03:bs=0.05:rm=0.03:bm=0.01:rh=0.05:gh=-0.01:bh=-0.04,vignette=PI/9,noise=alls=5:allf=t,unsharp=5:5:0.4,setsar=1,format=yuv420p"
)


def low(x, hz):
    f = np.fft.rfft(x)
    return np.fft.irfft(f / (1 + (np.fft.rfftfreq(len(x), 1 / SR) / hz) ** 2), len(x))


def score(path, total, lift, land):
    """Synthesised: engine until the piston fires, a groan of metal in the air, the crash and the slide."""
    rng, n = np.random.default_rng(2), int(total * SR)
    t, mix = np.arange(n) / SR, np.zeros(n)

    def noise(hz):
        x = low(rng.normal(size=n), hz)
        return x / np.abs(x).max()

    hz = 48 + 6 * np.clip(t - lift, 0, 1.5)
    ph = 2 * np.pi * np.cumsum(hz) / SR
    eng = sum(np.sin(ph * k + k) / k for k in (1, 1.5, 2, 3, 4.5)) * (1 + 0.3 * np.sin(ph / 2))
    mix += 0.12 * low(eng, 700) * np.where(t < land, 1, np.exp(-(t - land) * 4))

    def hit(at, dur, f0, gain, crunch):
        u = np.clip(t - at, 0, None)
        on = t >= at
        return (
            on
            * gain
            * (
                np.sin(2 * np.pi * (f0 * u + 4 * (1 - np.exp(-u * 9)))) * np.exp(-u / dur * 3)
                + crunch * noise(2200) * np.exp(-u * 3.5)
            )
        )

    mix += hit(lift, 1.4, 38, 0.6, 0.5)
    mix += 0.25 * (t > lift) * noise(5000) * np.exp(-np.clip(t - lift, 0, None) * 1.6)  # steam
    air = np.clip((t - lift) / 0.8, 0, 1) * (t < land)
    mix += (
        0.10
        * air
        * np.sin(2 * np.pi * np.cumsum(90 + 25 * np.sin(2 * np.pi * 0.6 * t) + 8 * noise(8)) / SR)
        * (0.6 + 0.4 * noise(12))
    )
    mix += hit(land, 2.4, 30, 1.0, 1.3) + hit(land + 0.22, 1.2, 44, 0.4, 0.9)
    mix += (
        0.30
        * (t > land)
        * noise(1500)
        * np.exp(-np.clip(t - land, 0, None) * 0.9)
        * (0.6 + 0.4 * noise(25))
    )  # slide
    mix = np.tanh(mix * 1.4) * np.minimum(1, t / 0.05) * np.minimum(1, (total - t) / 0.4)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes((mix / np.abs(mix).max() * 0.85 * 32767).astype("<i2").tobytes())


def ff(*a):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, a)], check=True)


if __name__ == "__main__":
    start, counts = SHOTS[0]["film"][0], [len(s["frames"]) for s in SHOTS]
    for s, n in zip(SHOTS, counts):
        have = len(list((USER / "frames").glob(f"{s['name']}_*.jpg")))
        if have < n:
            raise SystemExit(f"{s['name']}: only {have} of {n} pictures")
    total = sum(counts) / FPS
    wav = OUT / "truckflip.wav"
    score(wav, total, 34.05 - start, 37.68 - start)
    pat = [USER / "frames" / f"{s['name']}_%04d.jpg" for s in SHOTS]
    ff(
        "-framerate",
        FPS,
        "-i",
        pat[0],
        "-framerate",
        FPS,
        "-i",
        pat[1],
        "-i",
        wav,
        "-filter_complex",
        f"[0]{GRADE}[a];[1]{GRADE}[b];[a][b]concat=n=2[v]",
        "-map",
        "[v]",
        "-map",
        "2:a",
        "-c:v",
        "libx264",
        "-crf",
        20,
        "-preset",
        "medium",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        OUT / "truckflip.mp4",
    )
    clip = next((OUT / "ref").glob("*.mp4"))
    ff(
        "-ss",
        start,
        "-t",
        total,
        "-i",
        clip,
        "-i",
        OUT / "truckflip.mp4",
        "-filter_complex",
        "[0]crop=1600:900:28:16,scale=1280:720,setsar=1,fps=30[f];[1]scale=1280:720,setsar=1[g];[f][g]vstack=shortest=1[v]",
        "-map",
        "[v]",
        "-map",
        "1:a",
        "-c:v",
        "libx264",
        "-crf",
        19,
        "-c:a",
        "copy",
        "-movflags",
        "+faststart",
        OUT / "truckflip_compare.mp4",
    )
    print(f"{OUT / 'truckflip.mp4'}  {total:.1f} s, and truckflip_compare.mp4")
