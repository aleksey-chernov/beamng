"""The sound of the flip, synthesised: engine, piston, groaning metal, crash and slide."""

from collections.abc import Callable

import numpy as np

from stunts.studio.sound import ENGINE_HARMONICS, SAMPLE_RATE, low_pass

SEED = 2
STEEPNESS = 2
Noise = Callable[[float], np.ndarray]


def score(seconds: float, lift: float, crash: float) -> np.ndarray:
    clock = np.arange(int(seconds * SAMPLE_RATE)) / SAMPLE_RATE
    random = np.random.default_rng(SEED)

    def noise(hz: float) -> np.ndarray:
        rumble = low_pass(random.normal(size=len(clock)), hz, STEEPNESS)
        return rumble / np.abs(rumble).max()

    # every noise() draws the next random numbers, so the order of the layers is part of the sound
    mix = engine(clock, lift, crash)
    mix += impact(clock, lift, noise, seconds=1.4, pitch=38, loudness=0.6, crunch=0.5)
    mix += steam(clock, lift, noise)
    mix += groan(clock, lift, crash, noise)
    roof = impact(clock, crash, noise, seconds=2.4, pitch=30, loudness=1.0, crunch=1.3)
    bounce = impact(clock, crash + 0.22, noise, seconds=1.2, pitch=44, loudness=0.4, crunch=0.9)
    mix += roof + bounce
    mix += slide(clock, crash, noise)

    fade_in = np.minimum(1, clock / 0.05)
    fade_out = np.minimum(1, (seconds - clock) / 0.4)
    return np.tanh(mix * 1.4) * fade_in * fade_out


def since(clock: np.ndarray, start: float) -> np.ndarray:
    return np.clip(clock - start, 0, None)


def phase(hz: np.ndarray) -> np.ndarray:
    return 2 * np.pi * np.cumsum(hz) / SAMPLE_RATE


def engine(clock: np.ndarray, lift: float, crash: float) -> np.ndarray:
    """Revs up as the wheels leave the road, and dies in the crash."""
    turning = phase(48 + 6 * np.clip(clock - lift, 0, 1.5))
    harmonics = sum(np.sin(turning * k + k) / k for k in ENGINE_HARMONICS)
    throb = 1 + 0.3 * np.sin(turning / 2)
    dying = np.exp(-since(clock, crash) * 4)
    return 0.12 * low_pass(harmonics * throb, 700, STEEPNESS) * dying


def impact(
    clock: np.ndarray,
    start: float,
    noise: Noise,
    seconds: float,
    pitch: float,
    loudness: float,
    crunch: float,
) -> np.ndarray:
    """A boom that drops in pitch, with crunching metal over it."""
    elapsed = since(clock, start)
    sweep = pitch * elapsed + 4 * (1 - np.exp(-elapsed * 9))
    boom = np.sin(2 * np.pi * sweep) * np.exp(-elapsed / seconds * 3)
    metal = crunch * noise(2200) * np.exp(-elapsed * 3.5)
    return (clock >= start) * loudness * (boom + metal)


def steam(clock: np.ndarray, lift: float, noise: Noise) -> np.ndarray:
    return 0.25 * (clock > lift) * noise(5000) * np.exp(-since(clock, lift) * 1.6)


def groan(clock: np.ndarray, lift: float, crash: float, noise: Noise) -> np.ndarray:
    """Bending metal while the rig is in the air."""
    airborne = np.clip((clock - lift) / 0.8, 0, 1) * (clock < crash)
    wavering = phase(90 + 25 * np.sin(2 * np.pi * 0.6 * clock) + 8 * noise(8))
    return 0.10 * airborne * np.sin(wavering) * (0.6 + 0.4 * noise(12))


def slide(clock: np.ndarray, crash: float, noise: Noise) -> np.ndarray:
    scraping = noise(1500) * np.exp(-since(clock, crash) * 0.9)
    return 0.30 * (clock > crash) * scraping * (0.6 + 0.4 * noise(25))
