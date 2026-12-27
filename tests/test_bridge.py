import shutil
import tempfile
from pathlib import Path

import pytest

from Core.Data import GAME_FOLDERS, INFINITE, ITEM_GROUPS, RESEARCH, research_names
from Core.errors import InvalidInput, RecipeNotFound
from Core.Gui.Bridge import BACKUP, INSTALLED, STEPS, TAG, Bridge, install, remove
from Core.Gui.Page import fill
from Core.Gui.Updater import VERSION
from Core.Logic.Factory import Factory
from Core.Logic.Selector import Selector

PAGE = "<html><body>\n\t\t<div>game</div>\n\t</body>\n</html>\n"


@pytest.fixture
def game():
    folder = Path(tempfile.mkdtemp())
    (folder / "index.html").write_bytes(PAGE.encode())
    yield folder
    shutil.rmtree(folder)


def test_install_twice_then_remove_gives_the_game_back(game):
    install(game)
    install(game)
    page = (game / "index.html").read_bytes().decode()
    assert page.count(TAG) == 1 and "\r" not in page and page.index(TAG) < page.index("</body>")
    panel = (game / INSTALLED).read_text(encoding="utf-8")
    assert "fetch" in panel and f"const VERSION = '{VERSION}';" in panel
    remove(game)
    assert (game / "index.html").read_bytes() == PAGE.encode()
    assert not (game / INSTALLED).exists() and not (game / BACKUP).exists()


@pytest.mark.parametrize("mode, name, power", [("macro", "Factory Empire", "coal"), ("infinite", "Infinite", "solar")])
def test_choices_use_the_games_own_mode_names(mode, name, power):
    choices = Bridge.Choices({"mode": mode})
    assert choices["mode"] == name and power in choices["power"]
    drone = next(item for item in choices["products"] if item["id"] == "drone")
    assert (drone["name"], drone["needs"], drone["group"], drone["icon"]) == ("Drone", "", "Parts", "drone-96.png")
    assert "speed_beacon" in choices["switches"] and "iron_ore" not in choices["switches"]


@pytest.mark.skipif(not any((folder / "index.html").is_file() for folder in GAME_FOLDERS), reason="the game isn't installed")
def test_a_saves_research_decides_what_is_ready():
    choices = Bridge.Choices({"mode": "macro", "research": "steelMaking,droneTech,militaryTechTier1"})
    ready = {item["id"] for item in choices["products"] if not item["needs"]}
    assert "steel" in ready and "drone" not in ready and choices["power"] == ["coal", "own"]
    assert choices["synced"] == {"research": 2, "unknown": ["Military Tech Tier 1"]}
    assert research_names()["droneTechTier2"] == "Drone Hubs"


@pytest.mark.skipif(not any((folder / "index.html").is_file() for folder in GAME_FOLDERS), reason="the game isn't installed")
def test_every_research_the_calculator_knows_is_in_the_game():
    assert set(RESEARCH) <= set(research_names().values())


def test_custom_plans_on_its_base_rules_with_dials():
    choices = Bridge.Choices({"mode": "custom", "base": "infinite"})
    assert choices["mode"] == "Infinite" and choices["tiers"]["beacon"] == 3
    page = Bridge.Plan({"mode": "custom", "base": "macro", "tiers": "beacon:1", "headroom": "10", "product": "gears", "rate": "10"})
    assert '"product":"gears"' in page


def test_plan_is_the_tree_page():
    page = Bridge.Plan({"mode": "macro", "product": "gears", "rate": "10", "off": "speed_beacon"})
    assert page.startswith("<!DOCTYPE html>") and '"product":"gears"' in page
    with pytest.raises(RecipeNotFound, match="Did you mean 'gears'"):
        Bridge.Plan({"mode": "macro", "product": "gear", "rate": "10"})


def test_a_product_that_is_not_researched_yet_is_planned_with_what_it_needs(monkeypatch):
    monkeypatch.setattr(Bridge, "_switch", staticmethod(lambda ask: (Selector(INFINITE, ["Steel Making"]), {})))
    page = Bridge.Plan({"mode": "infinite", "product": "gen1_chip", "rate": "200", "research": "early"})
    assert '"ahead":["Copper Production Tech","Silicon Production Tech","Basic Electronics"]' in page
    assert '"research":"Assembly Parcel"' in page


def test_the_panel_can_follow_a_plan_and_stop_it(monkeypatch):
    seen = []
    projected = Factory.Projected

    def watched(self, product, rate, limits=None, done=lambda goal, blueprint: None):
        def step(goal, blueprint):
            done(goal, blueprint)
            seen.append(Bridge.Progress("one")["done"])
        return projected(self, product, rate, limits, step)

    monkeypatch.setattr(Factory, "Projected", watched)
    ask = {"mode": "macro", "product": "gears", "rate": "10", "job": "one"}
    Bridge.Plan(ask)
    assert seen[:4] == [list(STEPS[:count]) for count in range(1, 5)]
    assert Bridge.Progress("one") == {"steps": STEPS, "done": []}

    monkeypatch.setattr(Factory, "Projected", lambda self, *_, done: (Bridge.Progress("one", stop=True), done("Fewest parcels")))
    with pytest.raises(InvalidInput, match="Stopped"):
        Bridge.Plan(ask)
    assert not Bridge.stopped and not Bridge.jobs


def test_steams_launch_option_starts_the_game_with_the_calculator(monkeypatch, game):
    import mod
    started = []
    monkeypatch.setattr(mod, "install", lambda: install(game))
    monkeypatch.setattr(mod, "PORT", 1)
    monkeypatch.setattr(mod, "serve", lambda port: started.append(port))
    monkeypatch.setattr(mod.subprocess, "run", lambda command: started.append(command))
    monkeypatch.setattr(mod.sys, "argv", ["mod.py", "C:/Games/Incremental Factory.exe", "-flag"])
    mod.main()
    assert TAG in (game / "index.html").read_text(encoding="utf-8")
    assert started[-1] == ["C:/Games/Incremental Factory.exe", "-flag"] and 1 in started


@pytest.mark.parametrize("page", ["tree.html", "reach.html", "analyze.html"])
def test_every_page_gets_the_shared_part_and_its_data(page):
    text = fill(page, {"names": {"a": "</script>"}})
    assert text.count("--ground: #eef1f3") == 1 and "const esc" in text
    assert f"Production Calculator {VERSION} for game" in text
    assert "<!--SHARED-->" not in text and "/*DATA*/" not in text and '"</script>"' not in text
    packed = Path("calculator.spec").read_text(encoding="utf-8")
    assert f"Core/Gui/{page}" in packed and "Core/Gui/shared.html" in packed


def test_the_game_is_looked_for_in_every_steam_library():
    assert all(str(folder).endswith(str(Path("incremental-factory/resources/app"))) for folder in GAME_FOLDERS)
    assert len(set(GAME_FOLDERS)) == len(GAME_FOLDERS) >= 3


def test_reach_with_only_an_item_lists_what_it_can_make():
    page = Bridge.Reach({"mode": "macro", "item": "quartz", "have": "256"})
    assert '"kind":"supports"' in page and '"product":"silicon","rate":85' in page
    assert any(item["id"] == "quartz" and item["raw"] for item in Bridge.Choices({"mode": "macro"})["items"])


def test_reach_with_a_product_says_yes_or_no():
    page = Bridge.Reach({"mode": "macro", "item": "iron_ore", "have": "256", "product": "steel", "rate": "32"})
    assert '"kind":"check"' in page and '"needs":320.0' in page and '"most":25' in page and '"can":false' in page


def test_reach_says_when_a_product_is_not_made_from_the_item():
    with pytest.raises(InvalidInput, match="^Silicon isn't made from Iron Ore"):
        Bridge.Reach({"mode": "macro", "item": "iron_ore", "have": "256", "product": "silicon", "rate": "1"})
    with pytest.raises(InvalidInput, match="Iron Plates is both the supply and the product"):
        Bridge.Reach({"mode": "macro", "item": "iron_plates", "have": "512", "product": "iron_plates", "rate": "200"})


@pytest.mark.skipif(not any((folder / "index.html").is_file() for folder in GAME_FOLDERS), reason="the game isn't installed")
def test_reach_follows_the_research_setting_instead_of_a_toggle():
    synced = Bridge.Reach({"mode": "macro", "item": "iron_ore", "have": "256", "research": "steelMaking"})
    everything = Bridge.Reach({"mode": "macro", "item": "iron_ore", "have": "256"})
    assert '"product":"steel"' in synced and '"product":"drone"' not in synced
    assert '"product":"drone"' in everything and '"locked":0' in everything


@pytest.mark.parametrize("mode", ["macro", "infinite"])
def test_items_are_listed_from_raw_materials_up_to_science_with_every_item_in_a_group(mode):
    groups = [item["group"] for item in Bridge.Choices({"mode": mode})["items"]]
    assert list(dict.fromkeys(groups)) == list(ITEM_GROUPS) and groups == sorted(groups, key=list(ITEM_GROUPS).index)


def test_the_from_picker_knows_the_raw_materials():
    items = {item["id"]: item["raw"] for item in Bridge.Choices({"mode": "macro"})["items"]}
    assert items["iron_ore"] and items["quartz"] and not items["steel"]
