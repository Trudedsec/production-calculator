import pytest

from Core.Data import INFINITE, SUPPLY, source_rate
from Core.errors import ConfigError, InvalidInput, NoUsableOption
from Core.Logic.Selector import Selector
from Core.Logic.SupEng import SupEng


def engine(mode, **how):
    return SupEng({"switch": Selector(mode, **how)})


def test_a_source_has_to_do_it_alone():
    best = engine("infinite").Best("iron_ore", 100)
    assert (best.kind, best.level, best.count, best.rate, best.spare) == ("source", 5, 1, 128, 28)
    assert best.cost == {"bricks": 30 + 120 + 600 + 1200 + 2400}
    with pytest.raises(NoUsableOption, match="stops at 32"):
        engine("infinite", tiers={"supply": 3}).Best("iron_ore", 33)


def test_a_source_level_and_its_rank_in_a_save_give_the_same():
    levels = SUPPLY[INFINITE]["copper_ore"]
    assert [level.rate for level in levels] == [
        source_rate("copperOre:wake"), *(source_rate(f"copperOre:scale-{rank}") for rank in range(1, len(levels)))
    ]


def test_hubs_can_share_the_work():
    best = engine("empire", tiers={"supply": 10}).Best("coal", 300)
    assert (best.kind, best.level, best.count, best.rate) == ("hub", 10, 3, 384)
    assert best.cost["gen1_chip"] == 3 * 6000
    assert engine("empire").Best("coal", 300).count == 1


def test_fewest_first_then_the_lowest_level():
    options = engine("empire").Setups("coal", 250)
    assert options[0].count == 250 and options[-1].count == 1
    assert engine("empire").Best("coal", 250).level == 12


def test_the_last_source_ranks_need_research():
    assert engine("infinite").Most("stone") == 4 * 2 ** 17
    assert engine("infinite", research=["Steel Making"]).Most("stone") == 4 * 2 ** 16
    assert engine("empire").Most("stone") == float("inf")


def test_bad_input_says_why():
    with pytest.raises(ConfigError, match="SupEng is missing"):
        SupEng({})
    with pytest.raises(InvalidInput, match="'gears' isn't a raw material"):
        engine("empire").Best("gears", 1)
    with pytest.raises(InvalidInput, match="goes up to level 19"):
        engine("empire").Setup("coal", 20, 1)
