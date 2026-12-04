"""The DiD on synthetic households whose true effect is known."""
import numpy as np
import pandas as pd

from promotion_analysis.did import run_campaign_did

WEEKS = 6


def synthetic(effect_per_week, seed=0, n_treated=400, n_control=1600):
    """Treated households spend more than controls (selection on level), and all
    households share a common trend; only the treated get the effect."""
    rng = np.random.default_rng(seed)
    hh = np.arange(n_treated + n_control)
    treated = hh < n_treated
    level = np.where(treated, 30.0, 12.0) + rng.normal(0, 4, hh.size)
    baseline = level * WEEKS + rng.normal(0, 10, hh.size)
    trend = 1.5 * WEEKS
    during = level * WEEKS + trend + treated * effect_per_week * WEEKS + rng.normal(0, 10, hh.size)
    outcomes = pd.DataFrame({"HOUSEHOLD_KEY": hh, "CAMPAIGN": 1,
                             "Y_ELIGIBLE_SALES": during, "Y_BASELINE_ELIGIBLE_SALES": baseline})
    episodes = pd.DataFrame({"HOUSEHOLD_KEY": hh[treated], "CAMPAIGN": 1,
                             "START_DAY": 300, "END_DAY": 300 + 7 * WEEKS - 1, "DURATION_DAYS": 7 * WEEKS})
    return episodes, outcomes


def test_did_recovers_a_known_effect_despite_level_differences():
    episodes, outcomes = synthetic(effect_per_week=2.0)
    row = run_campaign_did(episodes, outcomes).iloc[0]
    assert abs(row["DID_ESTIMATE_PER_WEEK"] - 2.0) < 3 * row["SE_PER_WEEK"]
    assert row["N_TREATED"] == 400


def test_did_is_centred_on_zero_without_an_effect():
    estimates = [run_campaign_did(*synthetic(0.0, seed=s)).iloc[0] for s in range(20)]
    z = np.mean([r["DID_ESTIMATE_PER_WEEK"] / r["SE_PER_WEEK"] for r in estimates])
    assert abs(z) < 3 / np.sqrt(20)


def test_households_with_an_overlapping_campaign_are_left_out():
    episodes, outcomes = synthetic(effect_per_week=2.0)
    # household 0 also has campaign 2, which overlaps campaign 1's pre window
    other = pd.DataFrame({"HOUSEHOLD_KEY": [0, 5000], "CAMPAIGN": 2, "START_DAY": 280, "END_DAY": 290,
                          "DURATION_DAYS": 11})
    outcomes2 = pd.concat([outcomes, outcomes.iloc[:1].assign(HOUSEHOLD_KEY=5000)])
    outcomes2 = pd.concat([outcomes2, outcomes2.assign(CAMPAIGN=2)])
    result = run_campaign_did(pd.concat([episodes, other]), outcomes2).set_index("CAMPAIGN")
    assert result.loc[1, "N_TREATED"] == 399
    # household 5000 is linked only to campaign 2, which overlaps: not a control either
    assert result.loc[1, "N_CONTROL"] == 1600
