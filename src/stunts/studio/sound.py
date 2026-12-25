import wave
from pathlib import Path

import numpy as np

SAMPLE_RATE = 44100
PEAK = 0.85
ENGINE_HARMONICS = (1, 1.5, 2, 3, 4.5)


def low_pass(signal: np.ndarray, hz: float, steepness: int = 4) -> np.ndarray:
    frequency = np.fft.rfftfreq(len(signal), 1 / SAMPLE_RATE)
    return np.fft.irfft(np.fft.rfft(signal) / (1 + (frequency / hz) ** steepness), len(signal))


def write_wav(path: Path, mix: np.ndarray) -> None:
    samples = mix / np.abs(mix).max() * PEAK * 32767
    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(SAMPLE_RATE)
        file.writeframes(samples.astype("<i2").tobytes())
