"""The split of a campaign's households into lighter and heavier buyers."""
import numpy as np
import pandas as pd

from promotion_analysis.segments import run_segment_effects

WEEKS = 6


def households(heavier_effect_per_week, seed=0, n_treated=600, n_control=2400, noise=15.0):
    """Households of one 6-week campaign with a 4-week baseline, the 4-week window
    before it that the split is made on, and two windows before that for the
    pre-trend test, all scaled to the campaign's length. Spend levels differ
    between households and the treated buy more; nobody's spend trends. Treated
    households above the split line get heavier_effect_per_week during the campaign."""
    rng = np.random.default_rng(seed)
    hh = np.arange(n_treated + n_control)
    treated = hh < n_treated
    level = rng.gamma(2.0, 6.0, hh.size) + 4.0 * treated

    def spend():
        return level * WEEKS + rng.normal(0, noise, hh.size)

    windows = {k: spend() for k in range(1, 5)}
    heavier = treated & (windows[2] > np.median(windows[2][treated]))
    during = spend() + heavier * heavier_effect_per_week * WEEKS
    outcomes = pd.DataFrame({
        "HOUSEHOLD_KEY": hh, "CAMPAIGN": 1, "BASELINE_WEEKS": 4,
        "Y_ELIGIBLE_SALES": during, "Y_BASELINE_ELIGIBLE_SALES": windows[1],
        "Y_ELIGIBLE_SHELF_SALES": during, "Y_BASELINE_ELIGIBLE_SHELF_SALES": windows[1],
        "Y_ELIGIBLE_RETAILER_DISC": 0.0, "Y_BASELINE_ELIGIBLE_RETAILER_DISC": 0.0,
        "Y_EARLY_BASELINE_ELIGIBLE_SALES": windows[2],
        **{f"Y_PRE_WINDOW_{k}_ELIGIBLE_SALES": windows[k] for k in windows},
    })
    episodes = pd.DataFrame({"HOUSEHOLD_KEY": hh[treated], "CAMPAIGN": 1,
                             "START_DAY": 300, "END_DAY": 300 + 7 * WEEKS - 1, "DURATION_DAYS": 7 * WEEKS})
    return episodes, outcomes


def segments(heavier_effect_per_week, **kwargs):
    episodes, outcomes = households(heavier_effect_per_week, **kwargs)
    return run_segment_effects(episodes, outcomes, pd.Series({1: 1.0}), n_draws_per_campaign=199)


def test_a_difference_between_lighter_and_heavier_buyers_is_found():
    by_segment, by_campaign, pooled = segments(3.0)
    row = by_campaign.iloc[0]
    assert row["TESTED"]
    assert abs(row["PROFIT_DIFF_PER_WEEK"] - 3.0) < 3 * row["PROFIT_DIFF_SE"]
    assert row["PROFIT_DIFF_P_VALUE"] <= 2 / 200  # the smallest two-sided p of 199 draws
    assert pooled.loc[0, "N_CAMPAIGNS"] == 1


def test_households_picked_on_their_spend_do_not_fail_the_pre_trend_test():
    # Within each half, the window the split is made on is high or low partly by
    # chance; the pre-trend test must not read the drift back from it as a trend.
    # Noisy spend and many households make that drift clear (testing the split
    # window itself fails in most runs of this setup).
    by_segment, by_campaign, _ = segments(0.0, n_treated=1500, n_control=6000, noise=45.0)
    assert (by_segment["PRETREND_WINDOWS"] == 2).all()
    assert by_segment["PASSES_PRETREND"].all()
    assert by_campaign.loc[0, "PROFIT_DIFF_P_VALUE"] > 0.05


def test_too_few_households_in_a_half_leave_the_campaign_untested():
    by_segment, by_campaign, pooled = segments(3.0, n_treated=15)
    assert not by_campaign.loc[0, "TESTED"]
    assert by_campaign.loc[0, "NOTE"].startswith("fewer than 10")
    assert pooled.loc[0, "N_CAMPAIGNS"] == 0
