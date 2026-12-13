import re

import pytest

import main


@pytest.fixture
def answers(monkeypatch):
    def give(*lines):
        waiting = iter(lines)
        monkeypatch.setattr("builtins.input", lambda question="": next(waiting))
    return give


@pytest.fixture(autouse=True)
def opened(monkeypatch):
    """Catches what would open in your browser."""
    pages = []
    monkeypatch.setattr("webbrowser.open", lambda page: pages.append(page) or True)
    return pages


def test_enter_all_the_way_gives_200_drones(answers, opened, capsys):
    answers("", "", "", "", "", "", "", "gears", "gear", "")
    main.main()
    shown = capsys.readouterr().out
    assert "3 factories for 200 drone per tick" in shown
    for goal in ("Fewest parcels", "Least power", "Least raw"):
        assert re.search(rf"{goal}: \d+ parcels, 20\d\.\d per tick", shown)
    assert "Unknown item 'gear'. Did you mean 'gears'?" in shown
    assert len(opened) == 1 and opened[0].endswith("drone_200_Factory_Empire.html")


def test_the_switch(answers):
    answers("infinite", "2", "foundry, speed_beacon")
    switch = main.get_user_switch()
    assert (switch.mode.name, switch.power) == ("Infinite", "solar")
    assert not switch.will("foundry") and not switch.will("speed_beacon")


def test_a_choice_goes_by_number_or_name(answers):
    for answer, expected in (("", "a"), ("2", "B"), ("b", "B")):
        answers(answer)
        assert main.choose("Which", ["a", "B"]) == expected
    answers("3")
    with pytest.raises(main.CalcError, match="Unknown choice '3'"):
        main.choose("Which", ["a", "B"])


def test_breakdowns_still_print(capsys):
    main.test_BrkDwn_Raw("gears", 2)
    main.test_BrkDwn_Comp_1("gears", 2)
    assert "iron_ore" in capsys.readouterr().out
