"""The DiD on synthetic households whose true effect is known."""
import numpy as np
import pandas as pd

from promotion_analysis.bootstrap import placebo_p_value
from promotion_analysis.did import run_campaign_did, run_pretrend_test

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


def test_a_check_leaves_out_only_the_households_it_cannot_use():
    episodes, outcomes = synthetic(effect_per_week=2.0)
    outcomes["Y_EARLY_BASELINE_ELIGIBLE_SALES"] = outcomes["Y_BASELINE_ELIGIBLE_SALES"]
    outcomes.loc[outcomes["HOUSEHOLD_KEY"] == 1, "Y_EARLY_BASELINE_ELIGIBLE_SALES"] = np.nan  # not in the panel then
    # household 0 also has campaign 2, in the window before the pre window (days 244-271) only
    other = pd.DataFrame({"HOUSEHOLD_KEY": [0], "CAMPAIGN": 2, "START_DAY": 250, "END_DAY": 260, "DURATION_DAYS": 11})
    episodes = pd.concat([episodes, other])
    outcomes = pd.concat([outcomes, outcomes.assign(CAMPAIGN=2)])

    lift = run_campaign_did(episodes, outcomes).set_index("CAMPAIGN")
    assert lift.loc[1, "N_TREATED"] == 400
    pretrend = run_campaign_did(episodes, outcomes, outcome_col="Y_BASELINE_ELIGIBLE_SALES",
                                baseline_col="Y_EARLY_BASELINE_ELIGIBLE_SALES", days_before_start=56)
    assert pretrend.set_index("CAMPAIGN").loc[1, "N_TREATED"] == 398


def test_placebo_p_value_finds_an_effect_and_none_without_one():
    rng = np.random.default_rng(0)
    control = rng.lognormal(0, 1, 1000)
    assert placebo_p_value(rng.lognormal(0, 1, 30) + 3.0, control, 999, rng) < 0.01
    p_null = [placebo_p_value(rng.lognormal(0, 1, 30), control, 199, rng) for _ in range(40)]
    assert 0.3 < np.mean(p_null) < 0.7


def with_pre_windows(trend_per_window, seed=0, n_treated=300, n_control=1200):
    """Synthetic households with a 4-week baseline and two 4-week windows before it
    (as build_universal_outcomes stores them, scaled to the campaign's length).
    The treated households' spend moves by trend_per_window per window towards the
    baseline; the controls' does not."""
    rng = np.random.default_rng(seed)
    episodes, outcomes = synthetic(effect_per_week=0.0, seed=seed, n_treated=n_treated, n_control=n_control)
    treated = outcomes["HOUSEHOLD_KEY"] < n_treated
    level = outcomes["Y_BASELINE_ELIGIBLE_SALES"]
    outcomes["BASELINE_WEEKS"] = 4
    outcomes["Y_PRE_WINDOW_1_ELIGIBLE_SALES"] = level
    for k in (2, 3):
        drift = treated * trend_per_window * (k - 1) * WEEKS
        outcomes[f"Y_PRE_WINDOW_{k}_ELIGIBLE_SALES"] = level + drift + rng.normal(0, 10, len(outcomes))
    return episodes, outcomes


def test_pretrend_test_flags_a_trend_and_passes_without_one():
    tests, by_window, _ = run_pretrend_test(*with_pre_windows(0.0), n_draws_per_campaign=199)
    assert tests.loc[0, "PRETREND_WINDOWS"] == 2  # a 6-week campaign: two 4-week windows
    assert tests.loc[0, "PRETREND_P_VALUE"] > 0.05
    assert list(by_window["WINDOW_START_WEEK"]) == [-8, -12]

    tests, _, _ = run_pretrend_test(*with_pre_windows(1.0), n_draws_per_campaign=199)
    assert tests.loc[0, "PRETREND_P_VALUE"] < 0.01


def test_pretrend_window_without_enough_households_is_left_out():
    episodes, outcomes = with_pre_windows(0.0)
    # only 5 treated households were in the panel in the farthest window
    outcomes.loc[outcomes["HOUSEHOLD_KEY"].between(5, 299), "Y_PRE_WINDOW_3_ELIGIBLE_SALES"] = np.nan
    tests, by_window, _ = run_pretrend_test(episodes, outcomes, n_draws_per_campaign=99)
    assert tests.loc[0, "PRETREND_WINDOWS"] == 1
    assert len(by_window) == 1
