import pytest

from Core.Logic.Engine import waiting_on
from Core.Logic.Tick import Network, Wire, Work, make, power, run_parcel, share


def work(**changes):
    return Work(**{
        "item": "gears", "count": 10, "inputs": (("iron_plates", 1),), "outputs": (("gears", 2),),
        "storage": 256, "energy": 2, **changes,
    })


@pytest.mark.parametrize("demand, coal, free, expected", [
    (100, 200, 0, (0.5, 1)),
    (300, 200, 0, (1, 2 / 3)),
    (100, 200, 40, (0.3, 1)),
    (0, 0, 0.001, (0, 1)),
    (50, 0, 100, (0, 1)),
])
def test_power(demand, coal, free, expected):
    assert power(demand, coal, free) == pytest.approx(expected)


def test_makers_only_start_with_a_full_set():
    stock = {"iron_plates": 7.9}
    made = make(work(), stock, 1, 0)
    assert (made.output, made.taken, made.wanted) == (14, 7, 14)
    assert stock == pytest.approx({"iron_plates": 0.9, "gears": 14})


def test_low_power_takes_inputs_twice():
    stock = {"iron_plates": 100.0}
    assert make(work(), stock, 0.5, 0).output == 10
    assert stock["iron_plates"] == 97.5
    stock = {"iron_plates": 100.0}
    make(work(), stock, 0.5, 0, quirks=False)
    assert stock["iron_plates"] == 95


@pytest.mark.parametrize("quirks", [True, False])
@pytest.mark.parametrize("power_share", [1, 0.5])
@pytest.mark.parametrize("bonus", [1, 1.32])
def test_what_a_parcel_says_it_took_and_made_is_what_its_stock_shows(bonus, power_share, quirks):
    refinery = work(
        item="petroleum_barrel", inputs=(("oil_barrel", 10),), outputs=(("petroleum_barrel", 1), ("sulfur", 1)),
        production=bonus, speed=bonus,
    )
    stock = {"oil_barrel": 250.0, "sulfur": 1.0}
    made = make(refinery, stock, power_share, 0, quirks)
    assert 250 - stock["oil_barrel"] == pytest.approx(10 * made.taken)
    assert dict(made.on_the_side) == pytest.approx({"sulfur": stock["sulfur"] - 1})
    assert made.output == pytest.approx(stock["petroleum_barrel"])


def test_full_speed_takes_and_gives_with_beacons():
    refinery = work(
        item="petroleum_barrel", inputs=(("oil_barrel", 10),), outputs=(("petroleum_barrel", 1), ("sulfur", 1)),
        production=1.5, speed=1.25,
    )
    assert refinery.takes == {"oil_barrel": 125} and refinery.gives == {"petroleum_barrel": 15, "sulfur": 15}


def test_the_scarcest_input_is_what_a_parcel_waits_on():
    smelter = work(inputs=(("iron_ore", 2), ("coal", 0.2)))
    assert waiting_on(smelter, {"iron_ore": 8, "coal": 1.5}) == ("iron_ore", 0.6)
    assert waiting_on(smelter, {"iron_ore": 20, "coal": 2}) is None
    assert waiting_on(work(inputs=()), {}) is None


def test_full_storage_stops_the_makers():
    stock = {"iron_plates": 100.0, "gears": 250.0}
    made = make(work(), stock, 1, 0)
    assert (made.output, stock["gears"], stock["iron_plates"]) == (6, 256, 97)


def test_a_full_byproduct_makes_the_rest_free():
    refinery = work(item="petroleum_barrel", inputs=(("oil_barrel", 10),), outputs=(("petroleum_barrel", 1), ("sulfur", 1)))
    stock = {"oil_barrel": 200.0, "sulfur": 256.0}
    assert make(refinery, stock, 1, 0).output == 10
    assert stock["oil_barrel"] == 200
    stock = {"oil_barrel": 200.0, "sulfur": 256.0}
    make(refinery, stock, 1, 0, quirks=False)
    assert stock["oil_barrel"] == 100


def test_beacons():
    stock = {"iron_plates": 100.0}
    assert make(work(production=1.5, speed=1.5), stock, 1, 0).output == 30
    assert stock["iron_plates"] == 85
    stock = {"iron_plates": 100.0}
    assert make(work(production=1.5), stock, 1, 0).output == 30
    assert stock["iron_plates"] == 90


def test_bioreactors_need_nothing_but_power():
    stock = {}
    made = make(work(item="oxygen", inputs=(), outputs=(("oxygen", 0.5),), energy=8), stock, 1 / 3, 0)
    assert stock["oxygen"] == 1.666
    assert made.wanted == 80


def test_coal_plants_burn_what_is_asked_for():
    plants = work(item="coal_ash", inputs=(("coal", 0.5),), outputs=(("coal_ash", 0.1),), energy=0, makes_energy=16)
    stock = {"coal": 100.0}
    made = make(plants, stock, 1, 0.5)
    assert (made.coal_power, stock["coal"]) == (160, 97.5)
    assert stock["coal_ash"] == pytest.approx(0.5)
    assert make(plants, {"coal": 2.5}, 1, 1).coal_power == 80


def test_share_is_even_but_never_more_than_wanted():
    assert share(30, [10, 3, 100]) == [10, 3, 17]
    assert share(30, [100, 100, 100]) == [10, 10, 10]
    assert share(5, [100]) == [5]
    assert share(0, [1, 1]) == [0, 0]


def network(*wires, **storage):
    return Network("gears", [Wire(source, target, "gears", limit) for source, target, limit in wires], storage)


def test_a_move_is_repeated_only_while_the_stocks_it_reads_are_the_same():
    line = network(("a", "n", 9), ("n", "b", 9), a=100, b=100)
    for had, left in ((9, 0), (9, 0), (4, 0), (9, 0)):
        stocks = {"a": {"gears": had}, "b": {}}
        line.move(stocks)
        assert (stocks["a"]["gears"], stocks["b"]["gears"]) == (left, had)
    assert line.carried == [31, 31]


def test_nodes_pass_everything_on_in_the_same_tick():
    net = network(("press", "n1", 32), ("n1", "n2", 1e9), ("n2", "lab", 64), press=256, lab=256)
    stocks = {"press": {"gears": 100.0}, "lab": {}}
    assert net.move(stocks) == [32, 32, 32]
    assert stocks == {"press": {"gears": 68}, "lab": {"gears": 32}}


def test_a_node_shares_between_those_who_have_room():
    net = network(("press", "n", 90), ("n", "a", 90), ("n", "b", 90), ("n", "c", 90), press=256, a=256, b=256, c=256)
    stocks = {"press": {"gears": 90.0}, "a": {}, "b": {"gears": 246.0}, "c": {}}
    net.move(stocks)
    assert (stocks["a"]["gears"], stocks["b"]["gears"], stocks["c"]["gears"]) == (40, 256, 40)
    assert stocks["press"]["gears"] == 0


def test_a_node_asks_its_makers_for_the_same():
    net = network(("x", "n", 32), ("y", "n", 32), ("n", "lab", 20), x=256, y=256, lab=256)
    stocks = {"x": {"gears": 200.0}, "y": {"gears": 50.0}, "lab": {}}
    net.move(stocks)
    assert (stocks["x"]["gears"], stocks["y"]["gears"]) == (190, 40)


def test_two_links_can_ask_for_more_than_there_is():
    net = network(("x", "n1", 32), ("x", "n2", 32), ("n1", "a", 20), ("n2", "b", 20), x=256, a=256, b=256)
    stocks = {"x": {"gears": 20.0}, "a": {}, "b": {}}
    net.move(stocks)
    assert (stocks["a"]["gears"], stocks["b"]["gears"]) == (10, 10)


def test_nodes_in_a_circle_are_refused():
    with pytest.raises(ValueError, match="circle"):
        network(("n1", "n2", 1), ("n2", "n1", 1))


PLATES = work(item="iron_plates", count=10, inputs=(("iron_ore", 2), ("coal", 0.2)), outputs=(("iron_plates", 1),), energy=0)


def test_a_parcel_runs_its_kinds_in_order_on_one_stock():
    stock = {"iron_ore": 20, "coal": 2}
    plates_first = run_parcel([PLATES, work()], stock, 1.0, 1.0)
    assert [made.output for made in plates_first] == [10, 20] and stock["iron_plates"] == 0

    stock = {"iron_ore": 20, "coal": 2}
    gears_first = run_parcel([work(), PLATES], stock, 1.0, 1.0)
    assert [made.output for made in gears_first] == [0, 10] and stock["iron_plates"] == 10


def test_kinds_in_a_parcel_share_its_storage():
    stock = {"iron_ore": 1000, "coal": 100, "iron_plates": 250}
    run_parcel([PLATES, work(count=1)], stock, 1.0, 1.0)
    assert stock["iron_plates"] == 255 and stock["gears"] == 2
