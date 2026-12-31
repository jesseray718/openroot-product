"""Agape Distribution Algorithm.

Principle (Jesse Ray, OpenRoot): total growth of the organism is limited by
its weakest node (Liebig's law of the minimum / minimal-cut). Therefore the
highest-expected-yield use of surplus is lifting bottom nodes to the viability
threshold BEFORE any other allocation. Order:
  1. UPLIFT  — raise nodes below threshold to threshold (max marginal ROI)
  2. REWARD  — contributors, proportional to verified PoPW contribution
  3. LEGACY  — endowment share, never spent, compounds (ancestor bone layer)
  4. UNIFORM — remaining surplus spread evenly across all nodes
Gap between richest and poorest is reported: it is the speed limit of the whole.
"""
import math

def gini(values):
    """Inequality coefficient 0 (equal) .. 1 (max concentration)."""
    v = sorted(values); n = len(v)
    if n == 0 or sum(v) == 0: return 0.0
    cum = sum((i + 1) * x for i, x in enumerate(v))
    return (2 * cum) / (n * sum(v)) - (n + 1) / n

def distribute(pool, nodes, threshold=100.0,
               legacy_share=0.10, contrib_weight=None):
    """pool: surplus to allocate. nodes: list of dicts
    {id, capacity, contribution}. Returns allocation dict + metrics.
    contrib_weight caps how much contribution rewards can skew outcomes —
    the fairness brake that keeps winners from starving the mesh."""
    contrib_weight = contrib_weight if contrib_weight is not None else 0.40
    alive = [n for n in nodes if n["capacity"] >= 0]
    alloc = {n["id"]: 0.0 for n in alive}
    remaining = float(pool)

    # 1. UPLIFT: bottom-first until threshold (greedy on deficit = min-cut fix)
    deficits = sorted(((threshold - n["capacity"], n["id"]) for n in alive),
                      key=lambda t: t[0], reverse=False)
    uplift_spent = 0.0
    for deficit, nid in deficits:
        # FIX F-B (2026-12-31): above-threshold nodes (deficit <= 0) must be
        # SKIPPED, not abort the loop. Deficits sort ascending, so the first
        # healthy node used to `break` the loop and silently disable uplift
        # for every needy node (repro: poor got 55.57, uplift_spent=0.0).
        if remaining <= 0: break
        if deficit <= 0: continue
        give = min(deficit, remaining)
        alloc[nid] += give; remaining -= give; uplift_spent += give

    # 2. REWARD: contributor share, softmax-capped so no node dominates
    if remaining > 0 and any(n.get("contribution", 0) > 0 for n in alive):
        reward_budget = remaining * contrib_weight
        total_c = sum(max(n.get("contribution", 0), 0) for n in alive) or 1
        raw = {n["id"]: max(n.get("contribution", 0), 0) / total_c for n in alive}
        # FIX F-C (2026-12-31): fairness brake applied POST-normalization.
        # Capping pre-normalization shares then renormalizing by tc let a
        # single dominant contributor absorb the whole reward budget again
        # (measured 4.83x uniform). Scale all shares so the max equals the
        # 3x uniform share of the reward budget; the unspent remainder stays
        # in `remaining` and flows to legacy/uniform (conservation kept).
        cap_frac = 3.0 / len(alive) if alive else 1.0
        mx = max(raw.values()) if raw else 0.0
        scale = min(1.0, cap_frac / mx) if mx > 0 else 0.0
        for k, v in raw.items():
            share = reward_budget * v * scale
            alloc[k] += share; remaining -= share

    # 3. LEGACY: compounding endowment (never spent by the living)
    legacy = remaining * legacy_share
    remaining -= legacy

    # 4. UNIFORM: the rest, equal everywhere
    if alive and remaining > 0:
        per = remaining / len(alive)
        for n in alive: alloc[n["id"]] += per
        remaining = 0.0

    # FIX (accounting, found by S2 falsification harness 2026-12-31): with no
    # alive nodes the pool (minus the legacy skim) had nowhere to go and
    # vanished from the books. Report it explicitly; conservation now reads
    #   sum(alloc) + legacy_endowment + undistributed == pool
    undistributed = max(remaining, 0.0)

    after = [n["capacity"] + alloc[n["id"]] for n in alive]
    return {
        "allocation": alloc,
        "legacy_endowment": round(legacy, 2),
        "undistributed": round(undistributed, 2),
        "uplift_spent": round(uplift_spent, 2),
        "gini_before": round(gini([n["capacity"] for n in alive]), 4),
        "gini_after": round(gini(after), 4),
        "speed_limit_gap": round(max(after) - min(after), 2) if after else 0,
    }
