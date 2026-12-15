import logging

import pytest

from Core.Data.beacons import BeaconInfo
from Core.Data.recipes import Production_Chain
from Core.Data.upgrades import TechUpgrades
from Core.errors import (
    CalcError, ConfigError, CycleError, DataFileError, InvalidInput, RecipeNotFound,
    UnknownOption, describe, load_json, require_number, run, trail,
)
from Core.Logic.Extraction import Extractor
from Core.Logic.Production import Producer
from Core.Logic.RecipeBreakDown import BreakdownManager

CONFIG = {
    "df_raw": [("copper_ore", 3200)], "min_yield": 0.5, "initial_R": "copper_ore",
    "initial_Qty": 1, "Initial_Ext_Bec_Qty": 2, "ext_tier": 4.5, "ext_eff_bonus": 0.08,
}


@pytest.fixture
def chain():
    return Production_Chain()


@pytest.fixture
def manager(chain, tmp_path):
    return BreakdownManager(chain, temp_dir=str(tmp_path))


def test_typo_suggests_the_recipe_and_points_to_the_caller(manager):
    with pytest.raises(RecipeNotFound, match="Did you mean 'gen1_chip'") as caught:
        manager.get_BrkDwn_Raw("gen1 chip", 10)
    lines = trail(caught.value)
    assert "recipes.py" in lines[0] and "get_recipe" in lines[0]
    assert "test_errors.py" in lines[-1]
    assert not any("errors.py:" in line and "test_" not in line for line in lines)
    assert describe(caught.value).startswith("RecipeNotFound: Unknown recipe 'gen1 chip'.")


def test_recipe_lists_no_longer_hide_typos(chain):
    for method in (chain.ProdRecipeList, chain.ExtRecipeList, chain.CombinedRecipeList):
        with pytest.raises(RecipeNotFound):
            method("not_a_recipe")


def test_recipe_loop_is_caught_and_can_be_retried(chain, manager):
    chain.production_chain["a"] = {"b": 1, "output": 1}
    chain.production_chain["b"] = {"a": 1, "output": 1}
    for _ in range(2):
        with pytest.raises(CycleError, match="'a' has a recipe loop"):
            manager.get_BrkDwn_Raw("a", 1)
        with pytest.raises(CycleError):
            manager.get_Prod_BrkDwn("a", 1)


def test_shared_ingredients_are_not_a_loop(chain, manager):
    assert all(len(manager.get_BrkDwn_Raw(name, 1)) >= 0 for name in chain.production_chain)


@pytest.mark.parametrize("amount", [0, -5, "abc", None, float("nan")])
def test_bad_amounts(manager, amount):
    with pytest.raises(InvalidInput, match="Amount"):
        manager.get_BrkDwn_Raw("gears", amount)


def test_beacons_accept_either_order_and_name_the_bad_value():
    assert BeaconInfo.resolve("Tier 3", "Speed") == BeaconInfo.resolve("speed", "tier 3") == 0.16
    assert BeaconInfo.resolve("Producer", "Tier 3") == 0.08
    with pytest.raises(UnknownOption, match="beacon type 'Sped'"):
        BeaconInfo.resolve("Sped", "Tier 1")
    with pytest.raises(UnknownOption, match="beacon tier 'Tier 9'"):
        BeaconInfo.resolve("Speed", "Tier 9")


@pytest.mark.parametrize("setting", ["edge_throughput", "energy_efficiency", "tech_tier", "extraction_tier"])
def test_unknown_tiers_raise_instead_of_becoming_zero(setting):
    with pytest.raises(UnknownOption):
        TechUpgrades(**{setting: "Tier 99"})


def test_gui_tiers_match_the_constructor():
    for tier in range(1, 6):
        gui = TechUpgrades()
        gui.set_tech_levels_from_gui({"node_output_tech": f"Tier {tier}", "edge_throughput": "Tier 3"})
        assert gui.nd_limit == TechUpgrades(edge_throughput="Tier 3", tech_tier=f"Tier {tier}").nd_limit


def test_config_lists_every_missing_setting():
    with pytest.raises(ConfigError, match="min_yield, ext_tier"):
        Extractor({k: v for k, v in CONFIG.items() if k not in ("min_yield", "ext_tier")})
    with pytest.raises(ConfigError, match="Producer is missing"):
        Producer({})
    with pytest.raises(InvalidInput, match="min_yield must be a number"):
        Extractor({**CONFIG, "min_yield": "half"})


def test_extractor_keeps_its_target():
    assert Extractor(CONFIG).extractors_needed() == {"copper_ore": 1}


def test_require_number_limits():
    assert require_number("x", "2.5") == 2.5
    with pytest.raises(InvalidInput, match="at least 1"):
        require_number("x", 0, minimum=1)


def test_bad_data_files(tmp_path):
    with pytest.raises(DataFileError, match="Can't open"):
        load_json(tmp_path / "missing.json")
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    with pytest.raises(DataFileError, match="not valid JSON"):
        load_json(broken)


def test_run_reports_known_errors_briefly_and_bugs_fully(caplog):
    def known():
        raise CalcError("bad plan")

    def bug():
        return 1 / 0

    with caplog.at_level(logging.INFO, logger="calculator"):
        assert run(lambda: None) == 0 and not caplog.records
        assert run(known) == 1 and caplog.records[-1].exc_info is None
        assert run(bug) == 1 and caplog.records[-1].exc_info
    assert "test_errors.py" in caplog.records[-1].getMessage()
