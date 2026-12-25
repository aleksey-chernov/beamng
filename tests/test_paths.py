import pytest

from stunts.studio import paths, reference
from stunts.studio.errors import StuntError


def test_a_new_video_archives_the_previous_one():
    for content in ("first", "second"):
        joined = paths.work_dir("bus") / "joined.mp4"
        joined.write_text(content)
        current = paths.publish(joined, "bus")

    assert current == paths.OUT / "bus/bus.mp4"
    assert current.read_text() == "second"
    archived = list((paths.OUT / "archive/bus").iterdir())
    assert [video.read_text() for video in archived] == ["first"]


def test_a_missing_clip_is_asked_for_by_name(monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "REFS", tmp_path)
    with pytest.raises(StuntError, match="truckflip.mp4"):
        reference.clip("truckflip")
