import pytest
from openroot_product import core

# FIX (2026-12-31, S2 falsification pass): tests referenced core.carnet_from_c
# (typo) which never existed -> AttributeError since creation. Module API is
# carnot_from_c / carnot_efficiency (core.py:6,10). Second-layer fix: the old
# "== 0.25" conflation -- the VERIFIED anchor (lumo handoff 2026-09-13:
# "Carnot(400K/300K)=0.25 exact") is the KELVIN-level identity; the Celsius
# route adds 273.15, giving 0.249906... (correct physics, not exact 0.25).
def test_carnot_exact():
    assert core.carnot_efficiency(400.0, 300.0) == 0.25
    assert core.carnot_from_c(127, 27) == pytest.approx(0.249906, abs=1e-5)

def test_carnot_invalid():
    with pytest.raises(ValueError): core.carnot_from_c(20, 30)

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
    # FIX (2026-12-31): old assertion gini([0,100]) > 0.9 is mathematically
    # impossible -- the Gini upper bound for n=2 is (n-1)/n = 0.5, and the
    # implementation's 0.5 is CORRECT (verified by hand: 2*200/(2*100)-3/2).
    # Original intent (strong concentration -> high Gini) preserved with an
    # n=100 vector whose bound is 0.99.
    assert gini([0, 100]) == pytest.approx(0.5)
    assert gini([0] * 99 + [100]) > 0.9
