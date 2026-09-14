import pytest
from openroot_product import core

def test_carnot_exact():
    assert core.carnet_from_c(127, 27) == 0.25

def test_carnot_invalid():
    with pytest.raises(ValueError): core.carnet_from_c(20, 30)

def test_dispatch_stirling_positive():
    w = core.dispatch("stirling", {"q_in_w": 1000, "t_hot_c": 150, "t_cold_c": 40})
    assert 0 < w < 500

def test_unknown_endpoint():
    with pytest.raises(KeyError): core.dispatch("nope", {})

from openroot_product.agape_distribution import distribute, gini

def test_uplift_lifts_bottom_first():
    nodes = [{"id": "rich", "capacity": 900.0, "contribution": 50},
             {"id": "poor", "capacity": 10.0, "contribution": 1}]
    r = distribute(200.0, nodes, threshold=100.0)
    assert r["allocation"]["poor"] >= 90.0          # bottom lifted to threshold
    assert r["gini_after"] < r["gini_before"]      # inequality reduced

def test_contributor_reward_capped():
    nodes = [{"id": f"n{i}", "capacity": 100.0, "contribution": 100 if i == 0 else 0}
             for i in range(10)]
    r = distribute(1000.0, nodes, threshold=100.0)
    top = r["allocation"]["n0"]; avg = (1000.0 - r["legacy_endowment"]) / 10
    assert top <= avg * 3.0 + 1e-6 + r["legacy_endowment"]/10  # within brake

def test_gini_bounds():
    assert gini([]) == 0.0
    assert gini([5, 5, 5]) == 0.0
    assert gini([0, 100]) > 0.9
