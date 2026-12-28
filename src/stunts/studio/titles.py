"""Words on the picture, as ffmpeg filters."""

from stunts.studio import video

END_CARD_SECONDS = 3.0
SHADOW = "shadowx=2:shadowy=2:shadowcolor=black@0.5"


def caption(
    text: str,
    size: int,
    y: str,
    start: float,
    end: float,
    x: str = "(w-text_w)/2",
    color: str = "white",
) -> str:
    text = text.replace(":", "\\:").replace("'", "")
    alpha = f"clip(min((t-{start})/0.35\\,({end}-t)/0.35)\\,0\\,1)"
    return (
        f"drawtext=fontfile='{video.FONT}':text='{text}':fontsize={size}:fontcolor={color}"
        f":x={x}:y={y}:alpha='{alpha}':{SHADOW}"
    )


def end_card(text: str, width: int, height: int, fps: int) -> str:
    """A source, not a filter: it makes its own black picture."""
    words = caption(text, round(height * 0.055), "(h-text_h)/2", 0.3, END_CARD_SECONDS - 0.3)
    return f"color=black:s={width}x{height}:r={fps}:d={END_CARD_SECONDS},{words}"
