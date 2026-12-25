"""Synthesised score: a drone and a pulse, engine and wind, hits on cuts and landings."""

from pathlib import Path

import numpy as np

from stunts.ramp_jump.landing import CLEAR_OF_LIP, HIT_DAMAGE
from stunts.ramp_jump.takes import frame_at, is_title
from stunts.studio.sound import ENGINE_HARMONICS, SAMPLE_RATE, low_pass, write_wav

BEATS_PER_MINUTE = 112
DRONE = ((55, 0.10), (55.4, 0.10), (82.5, 0.06), (110.3, 0.035))  # Hz, gain
MID_AIR = 10  # metres past the lip; damage before this is not the landing


def write(path: Path, clips: list[tuple[float, dict, dict]], seconds: float, fps: int) -> None:
    """Each clip is its start in the video, its take and its recording."""
    rng = np.random.default_rng(1)
    clock = np.arange(int(seconds * SAMPLE_RATE)) / SAMPLE_RATE
    kick, boom, crash = _kick(), _boom(), _crash(rng)
    mix = _drone(clock)
    _add_pulse(mix, kick, seconds)
    air = rng.normal(size=len(mix))

    for start, take, recording in clips:
        for cut in recording["cuts"][1:]:
            _add(mix, start + cut["frame"] / fps, kick, 0.35)
        if is_title(take):
            _add(mix, 0.7, boom, 0.6)
            continue
        lift_off, landing = (
            start + frame_at(take, recording, moment, fps) / fps
            for moment in _jump_moments(recording)
        )
        _add(mix, start, _engine(recording, start, lift_off, fps, rng), 0.13)
        _add_wind(mix, air, lift_off, landing)
        _add(mix, lift_off, boom, 0.35)
        _add(mix, landing, boom, 0.75)
        _add(mix, landing, crash, 0.45)
        _add(mix, landing + 0.18, crash, 0.2)

    fade_in = np.minimum(1, clock / 0.5)
    fade_out = np.minimum(1, (seconds - clock) / 1.2).clip(0)
    write_wav(path, np.tanh(mix * 1.3) * (fade_in * fade_out))


def _add(mix: np.ndarray, at: float, sound: np.ndarray, gain: float) -> None:
    first = int(at * SAMPLE_RATE)
    if 0 <= first < len(mix):
        length = min(len(sound), len(mix) - first)
        mix[first : first + length] += gain * sound[:length]


def _decay(seconds: float, rate: float) -> tuple[np.ndarray, np.ndarray]:
    clock = np.arange(int(seconds * SAMPLE_RATE)) / SAMPLE_RATE
    return clock, np.exp(-clock * rate)


def _kick() -> np.ndarray:
    clock, volume = _decay(0.35, 14)
    return np.sin(2 * np.pi * (45 * clock + 5 * (1 - np.exp(-clock * 30)))) * volume


def _boom() -> np.ndarray:
    clock, volume = _decay(2.8, 1.8)
    return np.sin(2 * np.pi * (34 * clock + 4 * (1 - np.exp(-clock * 9)))) * volume


def _crash(rng: np.random.Generator) -> np.ndarray:
    clock, volume = _decay(1.3, 5)
    crash = low_pass(rng.normal(size=len(clock)), 1800) * volume
    return crash / np.abs(crash).max()


def _drone(clock: np.ndarray) -> np.ndarray:
    swell = 0.75 + 0.25 * np.sin(2 * np.pi * 0.11 * clock)
    drone = np.zeros(len(clock))
    for hz, gain in DRONE:
        drone += gain * np.sin(2 * np.pi * hz * clock) * swell
    return drone


def _add_pulse(mix: np.ndarray, kick: np.ndarray, seconds: float) -> None:
    beat = 60 / BEATS_PER_MINUTE
    for count in range(int(seconds / beat)):
        _add(mix, count * beat, kick, 0.30 if count % 4 == 0 else 0.16)


def _jump_moments(recording: dict) -> tuple[float, float]:
    """When the car leaves the ramp and when it hits the ground, in simulated time."""
    samples, lip = recording["samples"], recording["lip"]["y"]
    lift_off = next(s["t"] for s in samples if s["y"] > lip)
    damage = next(s["damage"] for s in samples if s["y"] > lip + CLEAR_OF_LIP)
    in_flight = (s for s in samples if s["y"] > lip + MID_AIR)
    landing = next(s["t"] for s in in_flight if s["damage"] > damage + HIT_DAMAGE)
    return lift_off, landing


def _engine(
    recording: dict, start: float, lift_off: float, fps: int, rng: np.random.Generator
) -> np.ndarray:
    """The note follows the car's speed, until the wheels leave the ramp."""
    length = max(int(lift_off * SAMPLE_RATE) - int(start * SAMPLE_RATE), 1)
    clock = np.arange(length) / SAMPLE_RATE
    samples = recording["samples"]
    frame_speeds = np.interp(
        recording["frameTimes"], [s["t"] for s in samples], [s["vy"] for s in samples]
    )
    hz = 42 + 1.6 * np.interp(clock, np.arange(len(frame_speeds)) / fps, frame_speeds)
    phase = 2 * np.pi * np.cumsum(hz) / SAMPLE_RATE
    note = sum(np.sin(phase * harmonic + harmonic) / harmonic for harmonic in ENGINE_HARMONICS)
    note = note * (1 + 0.25 * np.sin(phase / 2))
    fade_in = np.minimum(1, clock / 0.15)
    fade_out = np.minimum(1, (length / SAMPLE_RATE - clock) / 0.08)
    return low_pass(note + 0.5 * rng.normal(size=length), 900) * fade_in * fade_out


def _add_wind(mix: np.ndarray, air: np.ndarray, lift_off: float, landing: float) -> None:
    gust = air[int(lift_off * SAMPLE_RATE) : int(landing * SAMPLE_RATE)]
    if len(gust) == 0:
        return
    wind = low_pass(gust, 700)
    wind /= np.abs(wind).max() + 1e-9
    _add(mix, lift_off, wind * np.sin(np.linspace(0, np.pi, len(wind))) ** 0.7, 0.22)
