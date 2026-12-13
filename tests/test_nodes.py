import math

import pytest

from Core.Data.upgrades import TechUpgrades
from Core.errors import LinkError
from Core.Logic.Nodes import Link, Node, NodeLimits, minimum_nodes, nodes_needed

LIMITS = NodeLimits(edge_throughput=32, node_multiplier=2)  # 64 per link into a factory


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


@pytest.mark.parametrize("source, target, limit", [
    ("node", "node", math.inf), ("node", "production", 64), ("production", "node", 32), ("production", "production", 32),
    ("hub_output", "production", math.inf), ("production", "hub_input", math.inf),
    ("source", "node", math.inf), ("node", "warehouse", math.inf),
])
def test_link_limits(source, target, limit):
    assert LIMITS.link_limit(source, target) == limit


def test_patch_cables_only_help_links_that_have_a_limit():
    cabled = NodeLimits(32, 1, patch_cable=12)
    assert (cabled.parcel_limit, cabled.output_limit, cabled.link_limit("node", "node")) == (384, 384, math.inf)


def test_working_node_reports_spare():
    node = Node("N1", LIMITS)
    node.add_input("smelter-1", "iron_plates", 30)
    node.add_input("N0", "iron_plates", 200, "node")
    node.add_output("press-1", "iron_plates", 60)
    assert node.is_valid()
    assert (node.connections_used, node.connections_free, node.balance) == (3, 22, 170)


def test_a_node_carries_one_kind_of_item():
    node = Node("N1", LIMITS)
    node.add_input("smelter-1", "iron_plates", 30)
    with pytest.raises(LinkError, match="already carries 'iron_plates'"):
        node.add_input("smelter-2", "copper_plates", 30)


def test_problems_come_worst_first():
    node = Node("N1", LIMITS)
    node.add_input("smelter-1", "iron_plates", 40)
    node.add_output("press-1", "iron_plates", 100)
    problems = node.problems()
    assert [(p.kind, round(p.severity, 4)) for p in problems] == [("shortage", 2.5), ("link", 1.5625), ("link", 1.25)]
    assert "only 40 arrives" in problems[0].message


def test_node_to_node_has_no_limit():
    node = Node("N1", LIMITS)
    node.add_input("N0", "coal", 5000, "node")
    node.add_output("N2", "coal", 5000, "node")
    assert node.is_valid()


def test_connection_limit():
    node = Node("N1", LIMITS)
    for i in range(25):
        node.add_input(f"kiln-{i}", "coal", 1)
    assert node.is_valid()
    node.add_input("kiln-25", "coal", 1)
    assert kinds(node) == ["connections"]


def test_bad_links_are_rejected():
    node = Node("N1", LIMITS)
    node.add_input("kiln-1", "bricks", 5)
    with pytest.raises(LinkError, match="already linked"):
        node.add_input("kiln-1", "bricks", 5)
    with pytest.raises(LinkError, match="linked to itself"):
        node.add_output("N1", "bricks", 5, "node")
    for rate in (0, -1, math.nan, math.inf):
        with pytest.raises(ValueError):
            node.add_output("lab-1", "bricks", rate)


def test_nodes_needed():
    # Every extra node spends 2 of the 50 connections on the link between them
    assert [nodes_needed(links, LIMITS) for links in (0, 1, 25, 26, 48, 49)] == [0, 1, 1, 2, 2, 3]
    links = [Link(f"kiln-{i}", item, 1) for item in ("bricks", "steel") for i in range(26)]
    assert minimum_nodes(links, [], LIMITS) == 4
