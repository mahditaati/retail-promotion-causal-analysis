"""Effect within each campaign for lighter and heavier buyers of its coupon products."""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from .config import Config
from .did import _comparison_rows, baseline_days, holm_adjust, run_pretrend_test
from .patterns import chi2_sf, cochran_q, inverse_variance_pool

log = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# Lighter and heavier buyers within a campaign
# --------------------------------------------------------------------------- #
#
# Does a campaign pay more on households that already buy its products a lot,
# or on those that buy them little? Within each campaign with its own estimate,
# its households are split at the median of the treated households' spend on
# the coupon products in the stretch right before the baseline, as long as the
# baseline (Y_EARLY_BASELINE_ELIGIBLE_SALES, the level of the level-adjusted
# DiD). Not on the baseline itself: the change is measured from it, so a split
# on it would turn the fall of high values and the rise of low ones (regression
# to the mean) into an effect. Not on the campaign weeks, which the campaign
# itself moves. Treated and control households are split at the same line.
#
# Each segment gets the DiD of the whole campaign (lift and profit) and its own
# pre-trend test: inside a segment the treated households can still be heavier
# than the controls, and in this data some segments drift apart before the
# campaign although the campaign as a whole does not. That test uses the windows
# before the stretch the split is made on: households picked on their spend in
# a window drift back from it by chance, and by a different amount for treated
# and controls, whose spend lies differently around the line. The question is the
# difference between the segments, not whether each segment's lift clears 0,
# so the test is on the profit difference (heavier minus lighter), studentized,
# against fake treated groups drawn from each segment's controls, with a Holm
# correction over the campaigns tested. A campaign is tested only if both
# segments have at least min_households treated and control households and
# neither fails its pre-trend test.
#
# Across campaigns the differences are pooled with inverse-variance weights,
# with Cochran's Q for whether they differ between campaigns. Demographics are
# not used: about half of the targeted households have them, and their eight
# fields would multiply the tests.

SEGMENTS = ("LIGHTER", "HEAVIER")


def _profit_outcomes(universal_outcomes, margin_on_shelf_by_campaign):
    """Per household, margin at shelf price minus retailer-paid discounts, in the campaign window and baseline."""
    margin = universal_outcomes["CAMPAIGN"].map(margin_on_shelf_by_campaign)
    return universal_outcomes.assign(
        Y_RETAILER_PROFIT=margin * universal_outcomes["Y_ELIGIBLE_SHELF_SALES"]
        - universal_outcomes["Y_ELIGIBLE_RETAILER_DISC"],
        Y_BASELINE_RETAILER_PROFIT=margin * universal_outcomes["Y_BASELINE_ELIGIBLE_SHELF_SALES"]
        - universal_outcomes["Y_BASELINE_ELIGIBLE_RETAILER_DISC"],
    )


def _studentized_difference(changes):
    """(heavier - lighter) DiD over its SE; changes = {segment: (treated array, control array)}."""
    diffs, variances = [], []
    for segment in SEGMENTS:
        treated, control = changes[segment]
        diffs.append(treated.mean() - control.mean())
        variances.append(treated.var(ddof=1) / len(treated) + control.var(ddof=1) / len(control))
    return (diffs[1] - diffs[0]) / np.sqrt(sum(variances))


def run_segment_effects(episodes, universal_outcomes, margin_on_shelf_by_campaign, n_draws_per_campaign=2000,
                        seed=42, min_households=10):
    """
    Returns
      by_segment : one row per campaign and segment: CAMPAIGN, SEGMENT, LEVEL_SPLIT_PER_WEEK
                   (the median line, $ per week), N_TREATED, N_CONTROL, SALES_LIFT_PER_WEEK,
                   SALES_LIFT_SE, PROFIT_PER_WEEK, PROFIT_SE, PRETREND_WINDOWS, PRETREND_P_VALUE,
                   PASSES_PRETREND
      by_campaign: one row per campaign with a direct estimate: CAMPAIGN, TESTED, NOTE,
                   PROFIT_DIFF_PER_WEEK (heavier - lighter), PROFIT_DIFF_SE, PROFIT_DIFF_P_VALUE,
                   PROFIT_DIFF_P_HOLM
      pooled     : one row: N_CAMPAIGNS, POOLED_PROFIT_DIFF_PER_WEEK, POOLED_SE, POOLED_P_VALUE,
                   Q, Q_P_VALUE
    All per household-week.
    """
    log.info("Segment effects: lighter and heavier buyers of each campaign's coupon products")
    rng = np.random.default_rng(seed)
    outcomes = _profit_outcomes(universal_outcomes, margin_on_shelf_by_campaign)
    linked_campaigns_by_hh = episodes.groupby("HOUSEHOLD_KEY")["CAMPAIGN"].apply(set).to_dict()
    never_linked_hh = set(outcomes["HOUSEHOLD_KEY"].unique()) - set(linked_campaigns_by_hh)
    windows = episodes.drop_duplicates("CAMPAIGN").set_index("CAMPAIGN")[["START_DAY", "END_DAY", "DURATION_DAYS"]]
    level = "Y_EARLY_BASELINE_ELIGIBLE_SALES"
    used = ["Y_ELIGIBLE_SALES", "Y_BASELINE_ELIGIBLE_SALES", "Y_RETAILER_PROFIT", "Y_BASELINE_RETAILER_PROFIT", level]

    by_segment, by_campaign = [], []
    for campaign in windows.index:
        duration_weeks = windows.loc[campaign, "DURATION_DAYS"] / 7.0
        treated_rows, control_rows = _comparison_rows(
            campaign, windows, episodes, outcomes, linked_campaigns_by_hh, never_linked_hh
        )
        if len(treated_rows.dropna(subset=used[:2])) < min_households \
                or len(control_rows.dropna(subset=used[:2])) < min_households:
            continue  # no direct estimate
        treated_rows, control_rows = treated_rows.dropna(subset=used), control_rows.dropna(subset=used)
        split = treated_rows[level].median()
        split_windows = baseline_days(outcomes, campaign) // (7 * Config.pre_window_weeks)
        campaign_rows = outcomes[(outcomes["CAMPAIGN"] == campaign) & outcomes[level].notna()]
        segment_rows = {"LIGHTER": campaign_rows[campaign_rows[level] <= split],
                        "HEAVIER": campaign_rows[campaign_rows[level] > split]}

        changes, passes, enough = {}, [], True
        for segment, rows in segment_rows.items():
            t, c = (r.dropna(subset=used) for r in _comparison_rows(
                campaign, windows, episodes, rows, linked_campaigns_by_hh, never_linked_hh))
            row = {"CAMPAIGN": campaign, "SEGMENT": segment, "LEVEL_SPLIT_PER_WEEK": split / duration_weeks,
                   "N_TREATED": len(t), "N_CONTROL": len(c)}
            by_segment.append(row)
            if len(t) < min_households or len(c) < min_households:
                enough = False
                continue
            for name, outcome, baseline in (("SALES_LIFT", "Y_ELIGIBLE_SALES", "Y_BASELINE_ELIGIBLE_SALES"),
                                            ("PROFIT", "Y_RETAILER_PROFIT", "Y_BASELINE_RETAILER_PROFIT")):
                change_t = ((t[outcome] - t[baseline]) / duration_weeks).to_numpy()
                change_c = ((c[outcome] - c[baseline]) / duration_weeks).to_numpy()
                row[f"{name}_PER_WEEK"] = change_t.mean() - change_c.mean()
                row[f"{name}_SE"] = np.sqrt(change_t.var(ddof=1) / len(change_t) + change_c.var(ddof=1) / len(change_c))
            changes[segment] = (change_t, change_c)
            pretrend = run_pretrend_test(episodes, rows, n_draws_per_campaign=n_draws_per_campaign,
                                         seed=int(rng.integers(2**31)), campaigns=[campaign],
                                         skip_windows=split_windows)[0]
            pretrend = pretrend.set_index("CAMPAIGN").reindex(index=[campaign],
                                                              columns=["PRETREND_WINDOWS", "PRETREND_P_VALUE"])
            p = pretrend.loc[campaign, "PRETREND_P_VALUE"]
            row["PRETREND_WINDOWS"] = pretrend.loc[campaign, "PRETREND_WINDOWS"]
            row["PRETREND_P_VALUE"] = p
            passes.append(pd.isna(p) or p >= 0.05)

        result = {"CAMPAIGN": campaign, "TESTED": False}
        if not enough:
            result["NOTE"] = f"fewer than {min_households} treated or control households in a segment"
        elif not all(passes):
            result["NOTE"] = "a segment fails its pre-trend test"
        else:
            diff = [changes[s][0].mean() - changes[s][1].mean() for s in SEGMENTS]
            se = np.sqrt(sum(changes[s][0].var(ddof=1) / len(changes[s][0])
                             + changes[s][1].var(ddof=1) / len(changes[s][1]) for s in SEGMENTS))
            statistic = _studentized_difference(changes)
            null = np.empty(n_draws_per_campaign)
            for b in range(n_draws_per_campaign):
                fake = {}
                for s in SEGMENTS:
                    pool = changes[s][1]
                    n_fake = min(len(changes[s][0]), len(pool) // 2)
                    order = rng.permutation(len(pool))
                    fake[s] = (pool[order[:n_fake]], pool[order[n_fake:]])
                null[b] = _studentized_difference(fake)
            upper = (1 + np.sum(null >= statistic)) / (n_draws_per_campaign + 1)
            lower = (1 + np.sum(null <= statistic)) / (n_draws_per_campaign + 1)
            result.update({"TESTED": True, "NOTE": "tested", "PROFIT_DIFF_PER_WEEK": diff[1] - diff[0],
                           "PROFIT_DIFF_SE": se, "PROFIT_DIFF_P_VALUE": min(1.0, 2 * min(upper, lower))})
        by_campaign.append(result)

    by_segment = pd.DataFrame(by_segment).reindex(columns=[
        "CAMPAIGN", "SEGMENT", "LEVEL_SPLIT_PER_WEEK", "N_TREATED", "N_CONTROL", "SALES_LIFT_PER_WEEK",
        "SALES_LIFT_SE", "PROFIT_PER_WEEK", "PROFIT_SE", "PRETREND_WINDOWS", "PRETREND_P_VALUE"])
    by_segment["PASSES_PRETREND"] = (by_segment["PRETREND_P_VALUE"] >= 0.05).astype("boolean").mask(
        by_segment["PRETREND_P_VALUE"].isna())
    by_campaign = pd.DataFrame(by_campaign).reindex(columns=[
        "CAMPAIGN", "TESTED", "NOTE", "PROFIT_DIFF_PER_WEEK", "PROFIT_DIFF_SE", "PROFIT_DIFF_P_VALUE"])
    by_campaign["PROFIT_DIFF_P_HOLM"] = holm_adjust(by_campaign["PROFIT_DIFF_P_VALUE"])

    tested = by_campaign[by_campaign["TESTED"]]
    pooled = {"N_CAMPAIGNS": len(tested)}
    if len(tested):
        estimate, se = inverse_variance_pool(tested["PROFIT_DIFF_PER_WEEK"], tested["PROFIT_DIFF_SE"])
        q, q_p = cochran_q(tested["PROFIT_DIFF_PER_WEEK"], tested["PROFIT_DIFF_SE"])
        pooled.update({"POOLED_PROFIT_DIFF_PER_WEEK": estimate, "POOLED_SE": se,
                       "POOLED_P_VALUE": chi2_sf((estimate / se) ** 2, 1), "Q": q, "Q_P_VALUE": q_p})
    pooled = pd.DataFrame([pooled])

    log.info(f"Segment difference tested in {len(tested)} of {len(by_campaign)} campaigns with an estimate; "
             f"not tested: " + "; ".join(f"{int(r['CAMPAIGN'])} ({r['NOTE']})"
                                         for _, r in by_campaign[~by_campaign["TESTED"]].iterrows()))
    if len(tested):
        row = pooled.iloc[0]
        log.info(f"Profit difference, heavier minus lighter buyers, pooled: {row['POOLED_PROFIT_DIFF_PER_WEEK']:.3f} "
                 f"$/household-week (SE {row['POOLED_SE']:.3f}, p {row['POOLED_P_VALUE']:.2f}); "
                 f"differs between campaigns? Q p {row['Q_P_VALUE']:.2f}")
    return by_segment, by_campaign, pooled
