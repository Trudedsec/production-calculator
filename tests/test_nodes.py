"""Node rules checked against Incremental Factory 0.7.53.1."""
import math

import pytest

from Core.Data.upgrades import TechUpgrades
from Core.Logic.Nodes import Link, Node, NodeLimits, minimum_nodes

LIMITS = NodeLimits(edge_throughput=32, node_multiplier=2)  # 64 per link out


def kinds(node):
    return [p.kind for p in node.problems()]


@pytest.mark.parametrize("tier, limits", [
    ("Tier 1", [32, 64, 96, 128]),
    ("Tier 2", [64, 128, 192, 256]),
    ("Tier 3", [96, 192, 288, 384]),
    ("Tier 4", [192, 384, 576, 768]),
    ("Tier 5", [320, 640, 960, 1280]),
])
def test_output_limit_matches_game(tier, limits):
    for edge, expected in enumerate(limits):
        tech = TechUpgrades(edge_throughput=edge, tech_tier=tier)
        assert NodeLimits.from_tech(tech).output_limit == expected
        assert tech.nd_limit == expected


def test_from_tech_needs_both_tiers():
    with pytest.raises(ValueError):
        NodeLimits.from_tech(TechUpgrades(edge_throughput="Tier 3"))


def test_link_limits():
    assert LIMITS.link_limit("extraction", "node") == math.inf
    assert LIMITS.link_limit("node", "node") == math.inf
    assert LIMITS.link_limit("node", "production") == 64
    assert LIMITS.link_limit("extraction", "production") == 32


def test_working_node_reports_spare():
    node = Node("N1", LIMITS)
    node.add_input("copper-1", "copper_ore", 36.54, "extraction")
    node.add_input("coal-1", "coal", 9, "extraction")
    node.add_output("smelter-1", "copper_ore", 30)
    node.add_output("smelter-1", "coal", 3)
    assert node.is_valid()
    assert node.connections_used == 4 and node.connections_free == 16
    assert node.balance() == pytest.approx({"coal": 6, "copper_ore": 6.54})


def test_shortage_and_missing_resource_worst_first():
    node = Node("N1", LIMITS)
    node.add_input("copper-1", "copper_ore", 20, "extraction")
    node.add_output("smelter-1", "copper_ore", 40)
    node.add_output("smelter-1", "coal", 4)
    problems = node.problems()
    assert [(p.kind, p.resource) for p in problems] == [("shortage", "coal"), ("shortage", "copper_ore")]
    assert problems[1].severity == 2


def test_link_out_too_small_but_node_to_node_is_fine():
    node = Node("N1", LIMITS)
    node.add_input("N0", "coal", 200, "node")
    node.add_output("smelter-1", "coal", 100)
    assert kinds(node) == ["link"]
    chained = Node("N1", LIMITS)
    chained.add_input("N0", "coal", 200, "node")
    chained.add_output("N2", "coal", 100, "node")
    assert chained.is_valid()


def test_storage_limit():
    node = Node("N1", LIMITS)
    node.add_input("N0", "coal", 1300, "node")
    node.add_output("N2", "coal", 1250, "node")
    assert node.is_valid()
    node.add_output("N3", "coal", 50, "node")
    assert kinds(node) == ["storage"]


def test_connection_limit():
    node = Node("N1", LIMITS)
    for i in range(20):
        node.add_input(f"coal-{i}", "coal", 1, "extraction")
    assert node.is_valid()
    node.add_input("coal-20", "coal", 1, "extraction")
    assert kinds(node) == ["connections"]


def test_bad_links_are_rejected():
    node = Node("N1", LIMITS)
    node.add_input("coal-1", "coal", 5, "extraction")
    with pytest.raises(ValueError):
        node.add_input("coal-1", "coal", 5, "extraction")
    with pytest.raises(ValueError):
        node.add_output("N1", "coal", 5, "node")
    for rate in (0, -1, math.nan, math.inf):
        with pytest.raises(ValueError):
            node.add_output("smelter-1", "coal", rate)


def test_minimum_nodes():
    assert minimum_nodes([], [], LIMITS) == 0
    inputs = [Link(f"coal-{i}", "coal", 36, "extraction") for i in range(21)]
    assert minimum_nodes(inputs, [], LIMITS) == 2
    assert minimum_nodes([], [Link("N2", "coal", 1250, "node")], LIMITS) == 1
    assert minimum_nodes([], [Link("N2", "coal", 2501, "node")], LIMITS) == 3
