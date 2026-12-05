"""Campaign estimates pooled by type, coupon depth, department, duration and in-store support."""
from __future__ import annotations

import logging
import math

import numpy as np
import pandas as pd

from .data import dedupe_coupon_table
from .did import holm_adjust

log = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# Cross-campaign patterns
# --------------------------------------------------------------------------- #
#
# Do campaigns of one kind do better than others? Four dimensions: campaign
# type, coupon depth (share of the shelf price the customer saves on redeemed
# units), the dominant department of the coupon products (by product count) and
# duration (split at the median). A fifth, the channel, when the display and
# mailer file is there: how much the retailer raised display and mailer support
# of the coupon products during the campaign (instore.campaign_support_rise,
# split at the median). Calendar timing is not a dimension: the data numbers
# days but gives no dates. Only campaigns with their own estimate that
# pass the pre-trend test are used: the others have no reliable number to pool.
#
# Within a segment, the campaigns' DiD lifts and bootstrap profits are pooled
# with inverse-variance weights (a campaign measured more precisely counts
# more), with a 95% interval. Campaign estimates share control households but
# are nearly uncorrelated (checked with a joint bootstrap over households:
# correlations of at most 0.05), so the pooled SE treats them as independent.
#
# A pattern is supported only if the segments of a dimension differ by more
# than noise: Cochran's Q on the segment estimates, chi-square with
# (segments - 1) degrees of freedom. With a dozen campaigns spread over 2-4
# segments, one segment's interval clearing 0 is not a pattern on its own. The
# dimensions are tested together, so their p-values get a Holm correction: with
# five of them, one below 0.05 would come from chance about one time in four.
#
# Differences between kinds of households need the DiD within household groups
# of one campaign, not a comparison across campaigns: segments.py.

PATTERN_DIMENSIONS = ["CAMPAIGN_TYPE", "DISCOUNT_DEPTH_BIN", "DOMINANT_DEPARTMENT", "DURATION_BIN"]


def chi2_sf(x, df):
    """Upper tail probability of the chi-square distribution, integer df >= 1 (closed form)."""
    half = x / 2
    if df % 2 == 0:
        return math.exp(-half) * sum(half ** i / math.factorial(i) for i in range(df // 2))
    return math.erfc(math.sqrt(half)) + math.exp(-half) * sum(
        half ** (i - 0.5) / math.gamma(i + 0.5) for i in range(1, df // 2 + 1)
    )


def inverse_variance_pool(estimates, ses):
    """Inverse-variance weighted mean of independent estimates and its SE."""
    weights = 1 / np.asarray(ses, dtype=float) ** 2
    return float((weights * np.asarray(estimates, dtype=float)).sum() / weights.sum()), float(np.sqrt(1 / weights.sum()))


def cochran_q(estimates, ses):
    """Cochran's Q for equal means and its chi-square p-value (NaN with one estimate)."""
    estimates, ses = np.asarray(estimates, dtype=float), np.asarray(ses, dtype=float)
    if len(estimates) < 2:
        return np.nan, np.nan
    pooled, _ = inverse_variance_pool(estimates, ses)
    q = float((((estimates - pooled) / ses) ** 2).sum())
    return q, chi2_sf(q, len(estimates) - 1)


def discover_cross_campaign_patterns(pooled_results, roi_intervals, master_leaderboard, margin_econ, tables,
                                     support_rise=None):
    """
    Returns
      campaign_level_patterns : one row per campaign (all 30) with its estimates,
                                verdict and segment on each dimension;
      pattern_summary         : per dimension and segment, the pooled lift and
                                profit with SE and 95% CI, from the campaigns
                                used (own estimate, passes the pre-trend test),
                                plus a row with all of them (DIMENSION "ALL");
      pattern_tests           : per dimension, Cochran's Q and p for lift and
                                profit (do the segments differ?), and the p
                                values Holm-adjusted over the dimensions
                                (P_LIFT_HOLM, P_PROFIT_HOLM).
    """
    log.info("Pooling campaign estimates by type, coupon depth, department, duration and in-store support...")
    coupon = dedupe_coupon_table(tables["coupon"])
    product = tables["product"]
    campaign_desc = tables["campaign_desc"]

    base = master_leaderboard[[
        "CAMPAIGN", "N_TREATED", "IS_DIRECT_ESTIMATE", "PLACEBO_P_VALUE", "LIFT_DETECTED", "PASSES_PRETREND",
        "PROFIT_PER_WEEK_POINT", "PROFIT_CI_LOW", "PROFIT_CI_HIGH", "PROFIT_P_VALUE", "LIFT_P_HOLM",
        "PROFIT_P_HOLM", "VERDICT",
    ]].merge(pooled_results[["CAMPAIGN", "DID_ESTIMATE_PER_WEEK", "SE_PER_WEEK"]], on="CAMPAIGN", how="left")
    base = base.merge(roi_intervals[["CAMPAIGN", "PROFIT_SE_PER_WEEK"]], on="CAMPAIGN", how="left")
    base = base.merge(
        margin_econ[["CAMPAIGN", "DESCRIPTION", "DISCOUNT_DEPTH_PCT", "RETAILER_DEPTH_PCT"]]
        .rename(columns={"DESCRIPTION": "CAMPAIGN_TYPE"}),
        on="CAMPAIGN", how="left",
    )

    duration = campaign_desc[["CAMPAIGN", "START_DAY", "END_DAY"]].copy()
    duration["DURATION_DAYS"] = duration["END_DAY"] - duration["START_DAY"] + 1
    base = base.merge(duration[["CAMPAIGN", "DURATION_DAYS"]], on="CAMPAIGN", how="left")

    # Dominant department: the most common department among the coupon products
    # (ties broken alphabetically).
    eligible = coupon[["CAMPAIGN", "PRODUCT_ID"]].drop_duplicates().merge(
        product[["PRODUCT_ID", "DEPARTMENT"]], on="PRODUCT_ID", how="left"
    )
    dominant = (
        eligible.groupby(["CAMPAIGN", "DEPARTMENT"]).size().rename("N").reset_index()
        .sort_values(["CAMPAIGN", "N", "DEPARTMENT"], ascending=[True, False, True])
        .drop_duplicates("CAMPAIGN")[["CAMPAIGN", "DEPARTMENT"]]
        .rename(columns={"DEPARTMENT": "DOMINANT_DEPARTMENT"})
    )
    base = base.merge(dominant, on="CAMPAIGN", how="left")

    base["DISCOUNT_DEPTH_BIN"] = pd.cut(
        base["DISCOUNT_DEPTH_PCT"], bins=[-0.001, 0.10, 0.20, 0.30, np.inf],
        labels=["0-10%", "10-20%", "20-30%", ">30%"],
    )
    median_duration = base["DURATION_DAYS"].median()
    base["DURATION_BIN"] = np.where(
        base["DURATION_DAYS"] <= median_duration, "SHORT (<= median)", "LONG (> median)"
    )

    dimensions = list(PATTERN_DIMENSIONS)
    if support_rise is not None:
        base = base.merge(support_rise[["CAMPAIGN", "SUPPORT_RISE"]], on="CAMPAIGN", how="left")
        median_rise = base["SUPPORT_RISE"].median()
        base["IN_STORE_SUPPORT_BIN"] = np.where(
            base["SUPPORT_RISE"] > median_rise, "RAISED MORE (> median)", "RAISED LESS (<= median)"
        )
        base.loc[base["SUPPORT_RISE"].isna(), "IN_STORE_SUPPORT_BIN"] = np.nan
        dimensions.append("IN_STORE_SUPPORT_BIN")

    used = base[(base["IS_DIRECT_ESTIMATE"] == 1) & base["PASSES_PRETREND"].fillna(False).astype(bool)]

    def _segment_row(dimension, value, sub):
        lift, lift_se = inverse_variance_pool(sub["DID_ESTIMATE_PER_WEEK"], sub["SE_PER_WEEK"])
        profit, profit_se = inverse_variance_pool(sub["PROFIT_PER_WEEK_POINT"], sub["PROFIT_SE_PER_WEEK"])
        return {
            "DIMENSION": dimension, "SEGMENT_VALUE": value, "N_CAMPAIGNS": len(sub),
            "CAMPAIGNS": " ".join(str(c) for c in sorted(sub["CAMPAIGN"])),
            "POOLED_LIFT_PER_WEEK": lift, "LIFT_SE": lift_se,
            "POOLED_PROFIT_PER_WEEK": profit, "PROFIT_SE": profit_se,
            "PROFIT_CI_LOW": profit - 1.96 * profit_se, "PROFIT_CI_HIGH": profit + 1.96 * profit_se,
            "N_CONFIRMED_PROFIT": int((sub["VERDICT"] == "CONFIRMED PROFIT").sum()),
            "N_CONFIRMED_LOSS": int((sub["VERDICT"] == "CONFIRMED LOSS").sum()),
        }

    summary_rows = [_segment_row("ALL", "campaigns used", used)]
    test_rows = []
    for dimension in dimensions:
        segments = [_segment_row(dimension, value, sub) for value, sub in used.groupby(dimension, observed=True)]
        summary_rows.extend(segments)
        segments = pd.DataFrame(segments)
        q_lift, p_lift = cochran_q(segments["POOLED_LIFT_PER_WEEK"], segments["LIFT_SE"])
        q_profit, p_profit = cochran_q(segments["POOLED_PROFIT_PER_WEEK"], segments["PROFIT_SE"])
        test_rows.append({
            "DIMENSION": dimension, "N_SEGMENTS": len(segments), "DF": len(segments) - 1,
            "Q_LIFT": q_lift, "P_LIFT": p_lift, "Q_PROFIT": q_profit, "P_PROFIT": p_profit,
        })

    pattern_summary = pd.DataFrame(summary_rows)
    pattern_tests = pd.DataFrame(test_rows)
    pattern_tests["P_LIFT_HOLM"] = holm_adjust(pattern_tests["P_LIFT"])
    pattern_tests["P_PROFIT_HOLM"] = holm_adjust(pattern_tests["P_PROFIT"])
    log.info(f"Patterns from {len(used)} campaigns (own estimate, pass the pre-trend test). "
             f"Segments differ in profit at Holm p < 0.05 on {int((pattern_tests['P_PROFIT_HOLM'] < 0.05).sum())} "
             f"of {len(pattern_tests)} dimensions.")
    return base, pattern_summary, pattern_tests
