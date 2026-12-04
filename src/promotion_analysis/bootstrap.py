"""Household bootstrap of profit and Fieller intervals for ROI."""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from .did import _comparison_rows
from .economics import margin_on_shelf

log = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# Profit with bootstrap intervals, ROI with Fieller intervals
# --------------------------------------------------------------------------- #
#
# 1. build_household_arrays() builds, once per campaign, the same treated
#    and control households as run_campaign_did (_comparison_rows) and
#    returns one array per outcome per group: spend at shelf price, discounts the
#    retailer pays, and rival sales, each with its pre-window baseline.
#
# 2. bootstrap_roi_intervals() resamples treated households and control
#    households separately, WITH replacement, and applies the same drawn
#    households to every outcome. That keeps the correlation between outcomes
#    of one household, which resampling each outcome independently would lose.
#    The point estimates are the DiDs on the households themselves; the draws
#    give a percentile CI for weekly profit and the variances and covariance of
#    return and cost. ROI (profit per dollar of discount the retailer pays) gets
#    a Fieller interval, the right tool for a ratio of two noisy, correlated
#    estimates, and only where the cost is positive and distinguishable from 0:
#    a ratio over a cost that may be 0 or negative has no meaning.
#
# 3. The profit's p-value comes from the same placebo test as the sales lift
#    (run_placebo_null): the profit DiD divided by its SE, against the same
#    ratio on fake treated groups drawn from the controls. Targeted households
#    are few in some campaigns and their spend is skewed, so a normal
#    approximation would be least reliable exactly where a profit is claimed.

OUTCOME_ARRAYS = {
    "shelf_sales": "Y_ELIGIBLE_SHELF_SALES",
    "baseline_shelf_sales": "Y_BASELINE_ELIGIBLE_SHELF_SALES",
    "cost": "Y_ELIGIBLE_RETAILER_DISC",
    "baseline_cost": "Y_BASELINE_ELIGIBLE_RETAILER_DISC",
    "manuf_coupon": "Y_ELIGIBLE_MANUF_COUPON",
    "baseline_manuf_coupon": "Y_BASELINE_ELIGIBLE_MANUF_COUPON",
    "rival": "Y_RIVAL_SALES",
    "baseline_rival": "Y_BASELINE_RIVAL_SALES",
}


def build_household_arrays(episodes, universal_outcomes):
    """
    Same treated and control households as run_campaign_did
    (_comparison_rows), returned as per-campaign arrays instead of a summary row,
    so downstream code can bootstrap-resample households directly.

    Returns ({campaign: {"treated": {name: array}, "control": {name: array}}},
    {campaign: duration in weeks}), with names from OUTCOME_ARRAYS.
    """
    log.info("Building per-household outcome arrays for the bootstrap...")
    linked_campaigns_by_hh = episodes.groupby("HOUSEHOLD_KEY")["CAMPAIGN"].apply(set).to_dict()
    never_linked_hh = set(universal_outcomes["HOUSEHOLD_KEY"].unique()) - set(linked_campaigns_by_hh)

    windows = episodes.drop_duplicates("CAMPAIGN").set_index("CAMPAIGN")[["START_DAY", "END_DAY", "DURATION_DAYS"]]

    arrays = {}
    duration_weeks_by_campaign = {}

    for campaign in windows.index:
        duration_weeks_by_campaign[campaign] = windows.loc[campaign, "DURATION_DAYS"] / 7.0

        treated_rows, control_rows = _comparison_rows(
            campaign, windows, episodes, universal_outcomes, linked_campaigns_by_hh, never_linked_hh
        )
        if len(treated_rows) < 10 or len(control_rows) < 10:
            continue

        arrays[campaign] = {
            group: {name: rows[col].to_numpy() for name, col in OUTCOME_ARRAYS.items()}
            for group, rows in (("treated", treated_rows), ("control", control_rows))
        }

    return arrays, duration_weeks_by_campaign


def _per_week_did(treated, control, name, duration_weeks, t=slice(None), c=slice(None)):
    """DiD per week of outcome `name` (OUTCOME_ARRAYS) on treated rows t and control rows c."""
    change_treated = treated[name][t] - treated[f"baseline_{name}"][t]
    change_control = control[name][c] - control[f"baseline_{name}"][c]
    return (change_treated.mean() - change_control.mean()) / duration_weeks


def _studentized_did(change_treated, change_control):
    """Difference of means divided by its two-sample SE."""
    se = np.sqrt(change_treated.var(ddof=1) / len(change_treated) + change_control.var(ddof=1) / len(change_control))
    return (change_treated.mean() - change_control.mean()) / se


def placebo_p_value(change_treated, change_control, n_draws, rng):
    """
    Two-sided placebo p-value of the studentized DiD, as in run_placebo_null and
    placebo_p_values: fake treated groups of the same size (at most half the
    pool) drawn from the control households, the estimate counted as one draw.
    """
    estimate = _studentized_did(change_treated, change_control)
    n_fake_treated = min(len(change_treated), len(change_control) // 2)
    null = np.empty(n_draws)
    for b in range(n_draws):
        order = rng.permutation(len(change_control))
        null[b] = _studentized_did(change_control[order[:n_fake_treated]], change_control[order[n_fake_treated:]])
    upper = (1 + np.sum(null >= estimate)) / (n_draws + 1)
    lower = (1 + np.sum(null <= estimate)) / (n_draws + 1)
    return min(1.0, 2 * min(upper, lower))


def bootstrap_roi_intervals(
    household_arrays, duration_weeks_by_campaign, retailer_price_share,
    margin: float = 0.30, n_boot: int = 2000, seed: int = 42, ci: float = 0.95,
    n_placebo: int = 2000, placebo_seed: int = 42,
):
    """
    For each campaign in household_arrays, per household-week:
      - Return = shelf_sales_lift*margin_on_shelf(margin), the margin on the
        lift at shelf price; DISCOUNT_COST_PER_WEEK = the change in discounts
        the retailer pays. Both are DiDs on the campaign's own households, not
        shrunk (as in build_incremental_roi_table). retailer_price_share maps
        each campaign to its RETAILER_PRICE_SHARE (margin_econ).
      - PROFIT_PER_WEEK_POINT = return - discount cost.
      - Bootstrap: treated and control households resampled separately, WITH
        replacement, n_boot times; each draw recomputes return and cost from
        the SAME resampled households (preserves their correlation). Gives the
        percentile CI on profit, its SE (PROFIT_SE_PER_WEEK, the sd of the
        draws) for pooling across campaigns, and the variances and covariance
        of return and cost.
      - ROI_RATIO_POINT = profit / discount cost, with Fieller's CI
        (ROI_FIELLER_CI_LOW/HIGH): Fieller's interval for return / cost, minus
        1, since profit / cost = return / cost - 1. Only when the cost is
        positive and distinguishable from 0 (g = z^2 var(cost) / cost^2 < 1,
        i.e. cost > 1.96 SE); otherwise NaN and ROI_NOTE says why: read the
        profit.
      - PROFIT_P_VALUE: two-sided placebo p-value of the profit (placebo_p_value,
        n_placebo draws), the test the profit verdicts and their Holm
        correction use.
      - PROFIT_IF_RETAILER_FUNDED_PER_WEEK, with its bootstrap CI: the profit if
        the retailer also paid the manufacturer coupons (the change in them
        subtracted as well). A sensitivity for a retailer whose coupons are not
        paid back; not used in the verdict.
      - RIVAL_MARGIN_CHANGE_PER_WEEK = rival_change*margin, where rival_change
        is the change in spend on the rest of the category (negative =
        cannibalization, positive = halo). Reported, not part of profit: it
        does not pass the fake-date check (run_fake_date_checks).
    """
    z = 1.959963985  # 95% two-sided normal critical value
    rng = np.random.default_rng(seed)
    placebo_rng = np.random.default_rng(placebo_seed)

    rows = []
    for campaign, groups in household_arrays.items():
        treated, control = groups["treated"], groups["control"]
        n_treated, n_control = len(treated["cost"]), len(control["cost"])
        duration_weeks = max(duration_weeks_by_campaign.get(campaign, 1.0), 1e-9)
        shelf_margin = margin_on_shelf(margin, retailer_price_share[campaign])

        return_ = _per_week_did(treated, control, "shelf_sales", duration_weeks) * shelf_margin
        cost = _per_week_did(treated, control, "cost", duration_weeks)
        manuf_coupon = _per_week_did(treated, control, "manuf_coupon", duration_weeks)
        rival_change = _per_week_did(treated, control, "rival", duration_weeks)

        boot_return = np.empty(n_boot)
        boot_cost = np.empty(n_boot)
        boot_manuf_coupon = np.empty(n_boot)
        for b in range(n_boot):
            t = rng.integers(0, n_treated, size=n_treated)  # resample households, with replacement
            c = rng.integers(0, n_control, size=n_control)
            boot_return[b] = _per_week_did(treated, control, "shelf_sales", duration_weeks, t, c) * shelf_margin
            boot_cost[b] = _per_week_did(treated, control, "cost", duration_weeks, t, c)
            boot_manuf_coupon[b] = _per_week_did(treated, control, "manuf_coupon", duration_weeks, t, c)
        boot_profit = boot_return - boot_cost
        quantiles = [(1 - ci) / 2 * 100, (1 + ci) / 2 * 100]
        profit_lo, profit_hi = np.percentile(boot_profit, quantiles)
        funded_lo, funded_hi = np.percentile(boot_profit - boot_manuf_coupon, quantiles)

        def _profit_change(group):
            return (shelf_margin * (group["shelf_sales"] - group["baseline_shelf_sales"])
                    - (group["cost"] - group["baseline_cost"]))

        profit_p = placebo_p_value(_profit_change(treated), _profit_change(control), n_placebo, placebo_rng)

        var_return, var_cost = boot_return.var(ddof=1), boot_cost.var(ddof=1)
        cov = np.cov(boot_return, boot_cost, ddof=1)[0, 1]
        g = z ** 2 * var_cost / cost ** 2 if cost != 0 else np.inf
        roi = roi_lo = roi_hi = np.nan
        if g >= 1:
            roi_note = "discount cost not distinguishable from 0 -- ROI undefined, read the profit"
        elif cost < 0:
            roi_note = "discount cost below 0 (the retailer paid less discount) -- ROI undefined, read the profit"
        else:
            ratio = return_ / cost
            center = ratio - g * cov / var_cost
            spread = (z / cost) * np.sqrt(
                var_return - 2 * ratio * cov + ratio ** 2 * var_cost - g * (var_return - cov ** 2 / var_cost)
            )
            roi = ratio - 1
            roi_lo, roi_hi = (center - spread) / (1 - g) - 1, (center + spread) / (1 - g) - 1
            roi_note = "ok"

        rows.append({
            "CAMPAIGN": campaign,
            "N_TREATED": n_treated,
            "N_CONTROL": n_control,
            "PROFIT_PER_WEEK_POINT": return_ - cost,
            "PROFIT_CI_LOW": profit_lo,
            "PROFIT_CI_HIGH": profit_hi,
            "PROFIT_SE_PER_WEEK": boot_profit.std(ddof=1),
            "PROFIT_P_VALUE": profit_p,
            "DISCOUNT_COST_PER_WEEK": cost,
            "ROI_RATIO_POINT": roi,
            "ROI_FIELLER_CI_LOW": roi_lo,
            "ROI_FIELLER_CI_HIGH": roi_hi,
            "ROI_NOTE": roi_note,
            "PROFIT_IF_RETAILER_FUNDED_PER_WEEK": return_ - cost - manuf_coupon,
            "PROFIT_IF_RETAILER_FUNDED_CI_LOW": funded_lo,
            "PROFIT_IF_RETAILER_FUNDED_CI_HIGH": funded_hi,
            "RIVAL_MARGIN_CHANGE_PER_WEEK": rival_change * margin,
        })

    out = pd.DataFrame(rows).sort_values("PROFIT_PER_WEEK_POINT", ascending=False)
    log.info(
        f"Profit intervals computed for {len(out)} campaigns ({n_boot} resamples each, margin={margin:.0%}); "
        f"ROI defined for {int(out['ROI_RATIO_POINT'].notna().sum())} (discount cost above 0 beyond 1.96 SE)."
    )
    return out
