"""Judges how a car came down."""

RAMP_FOOT = -3  # metres, just before the ramp starts
CLEAR_OF_LIP = 1.6  # metres past the lip where the whole car has left the ramp
SCRAPING_TIME = 0.2  # seconds after that in which damage still comes from the ramp
HIT_DAMAGE = 50
UPRIGHT = 15  # degrees


def rolls(samples: list[dict]) -> int:
    return round(samples[-1]["roll"] / 360)


def landed(recording: dict) -> bool:
    """On its wheels after exactly one roll."""
    end = recording["samples"][-1]
    return abs(end["roll"] - 360) < UPRIGHT and abs(end["pitch"]) < UPRIGHT


def describe(recording: dict) -> str:
    samples = recording["samples"]
    end = samples[-1]
    clear_of_ramp = recording["lip"]["y"] + CLEAR_OF_LIP

    foot = next((s for s in samples if s["y"] > RAMP_FOOT), end)
    off = next((s for s in samples if s["y"] > clear_of_ramp), end)
    after = [s for s in samples if s["t"] > off["t"] + SCRAPING_TIME]
    hit = next((s for s in after if s["damage"] > off["damage"] + HIT_DAMAGE), end)
    return (
        f"{'LANDED' if landed(recording) else 'failed'} x{rolls(samples)}"
        f" RAMP v={foot['vy']:.1f} x={foot['x']:.2f}"
        f" OFF v={off['vy']:.1f} vz={off['vz']:.1f} roll={off['roll']:.0f} dmg={off['damage']:.0f}"
        f" | HIT y={hit['y']:.1f} x={hit['x']:.1f} z={hit['z']:.2f}"
        f" roll={hit['roll']:.0f} pitch={hit['pitch']:.0f}"
        f" | END y={end['y']:.0f} x={end['x']:.1f} roll={end['roll']:.0f}"
        f" pitch={end['pitch']:.0f} v={end['vy']:.1f} dmg={end['damage']:.0f}"
    )
