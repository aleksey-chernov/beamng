import pytest

from stunts.studio.errors import StuntError
from stunts.studio.takes import choose

TAKES = [{"name": "intro"}, {"name": "jump"}, {"name": "crash"}]


def test_chosen_takes_keep_their_filmed_order():
    assert choose(TAKES, ["crash", "intro"]) == [TAKES[0], TAKES[2]]
    assert choose(TAKES, []) == TAKES


def test_an_unknown_take_is_named():
    with pytest.raises(StuntError, match="jmup"):
        choose(TAKES, ["jmup"])
