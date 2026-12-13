import pytest

from Core.Logic.Tick import Network, Wire, Work, make, power, share


def work(**changes):
    return Work(**{
        "item": "gears", "count": 10, "inputs": (("iron_plates", 1),), "outputs": (("gears", 2),),
        "storage": 256, "energy": 2, **changes,
    })


# ---------------------------------------------------------------- power
@pytest.mark.parametrize("demand, coal, free, expected", [
    (100, 200, 0, (0.5, 1)),    # plants only burn what is asked for
    (300, 200, 0, (1, 2 / 3)),  # not enough
    (100, 200, 40, (0.3, 1)),   # solar goes first
    (0, 0, 0.001, (0, 1)),      # nothing asks for power
    (50, 0, 100, (0, 1)),
])
def test_power(demand, coal, free, expected):
    assert power(demand, coal, free) == pytest.approx(expected)


# ---------------------------------------------------------------- what a parcel makes
def test_makers_only_start_with_a_full_set():
    stock = {"iron_plates": 7.9}
    made = make(work(), stock, 1, 0)
    assert (made.output, made.used, made.wanted) == (14, 7, 14)
    assert stock == pytest.approx({"iron_plates": 0.9, "gears": 14})


def test_low_power_takes_inputs_twice():
    stock = {"iron_plates": 100.0}
    assert make(work(), stock, 0.5, 0).output == 10
    assert stock["iron_plates"] == 97.5  # 0.5 x 0.5 of 10
    stock = {"iron_plates": 100.0}
    make(work(), stock, 0.5, 0, quirks=False)
    assert stock["iron_plates"] == 95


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
    assert stock["oxygen"] == 1.666  # the game cuts it off after 3 decimals
    assert made.wanted == 80


def test_coal_plants_burn_what_is_asked_for():
    plants = work(item="coal_ash", inputs=(("coal", 0.5),), outputs=(("coal_ash", 0.1),), energy=0, makes_energy=16)
    stock = {"coal": 100.0}
    made = make(plants, stock, 1, 0.5)
    assert (made.coal_power, stock["coal"]) == (160, 97.5)
    assert stock["coal_ash"] == pytest.approx(0.5)
    assert make(plants, {"coal": 2.5}, 1, 1).coal_power == 80  # half the coal, half the power


# ---------------------------------------------------------------- how items move
def test_share_is_even_but_never_more_than_wanted():
    assert share(30, [10, 3, 100]) == [10, 3, 17]
    assert share(30, [100, 100, 100]) == [10, 10, 10]
    assert share(5, [100]) == [5]
    assert share(0, [1, 1]) == [0, 0]


def network(*wires, **storage):
    return Network("gears", [Wire(source, target, "gears", limit) for source, target, limit in wires], storage)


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
    # Both nodes book all 20, and each gets half of it. That is why Layout spreads the work evenly.
    net = network(("x", "n1", 32), ("x", "n2", 32), ("n1", "a", 20), ("n2", "b", 20), x=256, a=256, b=256)
    stocks = {"x": {"gears": 20.0}, "a": {}, "b": {}}
    net.move(stocks)
    assert (stocks["a"]["gears"], stocks["b"]["gears"]) == (10, 10)


def test_nodes_in_a_circle_are_refused():
    with pytest.raises(ValueError, match="circle"):
        network(("n1", "n2", 1), ("n2", "n1", 1))
