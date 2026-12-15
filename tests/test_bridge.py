import shutil
import tempfile
from pathlib import Path

import pytest

from Core.errors import RecipeNotFound
from Core.Gui.Bridge import BACKUP, INSTALLED, TAG, Bridge, install, remove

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
    assert "fetch" in (game / INSTALLED).read_text(encoding="utf-8")
    remove(game)
    assert (game / "index.html").read_bytes() == PAGE.encode()
    assert not (game / INSTALLED).exists() and not (game / BACKUP).exists()


@pytest.mark.parametrize("mode, name, power", [("macro", "Factory Empire", "coal"), ("micro", "Infinite", "solar")])
def test_choices_use_the_games_own_mode_names(mode, name, power):
    choices = Bridge.Choices(mode)
    assert choices["mode"] == name and power in choices["power"]
    assert {"id": "drone", "name": "Drone"} in choices["products"]
    assert "speed_beacon" in choices["switches"] and "iron_ore" not in choices["switches"]


def test_plan_is_the_tree_page():
    page = Bridge.Plan({"mode": "macro", "product": "gears", "rate": "10", "off": "speed_beacon"})
    assert page.startswith("<!DOCTYPE html>") and '"product":"gears"' in page
    with pytest.raises(RecipeNotFound, match="Did you mean 'gears'"):
        Bridge.Plan({"mode": "macro", "product": "gear", "rate": "10"})
