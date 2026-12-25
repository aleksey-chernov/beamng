import pytest

from stunts.studio.window import resized


@pytest.mark.parametrize(
    ("placement", "size", "expected"),
    [
        ("0 1 -1 -1 -1 -1 1779 212 1151 3235", [1440, 900], "0 1 -1 -1 -1 -1 1779 212 947 3284"),
        ("2 3 -1 -1 -1 -1 -8 -8 1400 3448", [3440, 1369], "2 1 -1 -1 -1 -1 -8 -8 727 1497"),
    ],
    ids=["normal", "maximized"],
)
def test_only_the_far_corner_moves(placement, size, expected):
    assert resized(placement, size, [1489, 696]) == expected
