"""One row per campaign with its verdict and its totals."""
from __future__ import annotations


import numpy as np
import pandas as pd

from .did import _comparison_rows


# --------------------------------------------------------------------------- #
# One leaderboard, one row per campaign
# --------------------------------------------------------------------------- #
#
# Sales lift and its checks (pooled_results), profit and ROI intervals
# (roi_intervals) and the held-out check of the best campaigns
# (post_selection_summary), with margin_econ's break-even flag and the rival
# DiD's fake-date check, in one table with a VERDICT per campaign. A large sales
# lift that fails the profit, pre-trend, placebo or held-out check is not
# reported as a win.
#
# A profit or loss is "confirmed" only if it holds after a Holm correction over
# the campaigns with their own estimate: with a dozen campaigns tested, one
# profit interval above 0 can come from chance alone. One that does not hold is
# reported as "likely".

# Smallest effect a campaign's comparison detects with 80% power in a two-sided
# 5% test: (1.96 + 0.84) standard errors.
Z_POWER = 1.959964 + 0.841621

CONFIRMED_PROFIT = "CONFIRMED PROFIT"
LIKELY_PROFIT = "LIKELY PROFIT -- not significant after Holm correction"
CONFIRMED_LOSS = "CONFIRMED LOSS"
LIKELY_LOSS = "LIKELY LOSS -- not significant after Holm correction"
PROFIT_VERDICTS = (CONFIRMED_PROFIT, LIKELY_PROFIT)


def holm_adjust(p_values: pd.Series) -> pd.Series:
    """Holm step-down adjusted p-values (family = the series passed)."""
    p = p_values.dropna().sort_values()
    n = len(p)
    adjusted = np.maximum.accumulate([min(1.0, (n - i) * value) for i, value in enumerate(p)])
    return pd.Series(adjusted, index=p.index).reindex(p_values.index)


def build_master_leaderboard(pooled_results, roi_intervals, post_selection_summary, margin_econ, fake_date_checks):
    """
    One row per campaign with a VERDICT (see the notes above), and next to it
    how small an effect its comparison could have detected (80% power, two-sided
    5%; Z_POWER standard errors). A campaign with no detectable lift and a
    detectable lift of a large share of its baseline was not measured precisely
    enough to say there is no lift; one with a small share was.

      MDE_LIFT_PER_WEEK            : smallest detectable sales lift, $ per household-week
      MDE_LIFT_SHARE_OF_BASELINE   : the same as a share of the treated households'
                                     baseline spend on the coupon products
      MDE_PROFIT_PER_WEEK          : smallest detectable profit, $ per household-week
    """
    df = pooled_results[[
        "CAMPAIGN", "N_TREATED", "N_CONTROL", "IS_DIRECT_ESTIMATE", "SHRUNK_ESTIMATE_PER_WEEK",
        "PLACEBO_P_VALUE", "LIFT_DETECTED", "PRETREND_P_VALUE", "PASSES_PRETREND",
    ]].copy()
    df = df.rename(columns={"SHRUNK_ESTIMATE_PER_WEEK": "SALES_LIFT_PER_WEEK"})

    df = df.merge(
        roi_intervals[[
            "CAMPAIGN", "PROFIT_PER_WEEK_POINT", "PROFIT_CI_LOW", "PROFIT_CI_HIGH",
            "RIVAL_MARGIN_CHANGE_PER_WEEK",
            "ROI_RATIO_POINT", "ROI_FIELLER_CI_LOW", "ROI_FIELLER_CI_HIGH", "ROI_NOTE",
        ]],
        on="CAMPAIGN", how="left",
    )

    # No profit interval (campaign not estimable): no sign.
    df["PROFIT_SIGN"] = np.select(
        [df["PROFIT_CI_LOW"] > 0, df["PROFIT_CI_HIGH"] < 0, df["PROFIT_CI_LOW"].notna()],
        ["POSITIVE", "NEGATIVE", "INCONCLUSIVE"], default=None,
    )

    # Placebo p-values of the profit (bootstrap_roi_intervals) and Holm-adjusted
    # p-values of lift and profit, over the campaigns with their own estimate.
    df = df.merge(roi_intervals[["CAMPAIGN", "PROFIT_SE_PER_WEEK", "PROFIT_P_VALUE"]], on="CAMPAIGN", how="left")
    direct = df["IS_DIRECT_ESTIMATE"] == 1
    df["PROFIT_P_VALUE"] = df["PROFIT_P_VALUE"].where(direct)
    df["LIFT_P_HOLM"] = holm_adjust(df["PLACEBO_P_VALUE"].where(direct))
    df["PROFIT_P_HOLM"] = holm_adjust(df["PROFIT_P_VALUE"].where(direct))

    post_sel = post_selection_summary[[
        "CAMPAIGN", "HELD_OUT_ESTIMATE_PER_WEEK", "WINNERS_CURSE_GAP",
    ]].rename(columns={"HELD_OUT_ESTIMATE_PER_WEEK": "POST_SELECTION_UNBIASED_SALES_LIFT"})
    df = df.merge(post_sel, on="CAMPAIGN", how="left")
    df["WAS_POST_SELECTION_WINNER"] = df["CAMPAIGN"].isin(post_selection_summary["CAMPAIGN"])

    df = df.merge(margin_econ[["CAMPAIGN", "UNPROFITABLE_BY_DESIGN"]], on="CAMPAIGN", how="left")
    df = df.merge(fake_date_checks[["CAMPAIGN", "RIVAL_PASSES_FAKE_DATE"]], on="CAMPAIGN", how="left")

    def _verdict(row):
        if row["IS_DIRECT_ESTIMATE"] == 0:
            return "NOT ESTIMABLE -- fewer than 10 clean treated or control households"
        # A positive claim (lift detected on the full sample) that does not hold on
        # the held-out half. Without a detected lift there is no claim to be false.
        if row["WAS_POST_SELECTION_WINNER"] and pd.notna(row["LIFT_DETECTED"]) and row["LIFT_DETECTED"] \
                and row["POST_SELECTION_UNBIASED_SALES_LIFT"] <= 0:
            return "FALSE POSITIVE -- winner's curse (fails on held-out half)"
        if pd.notna(row["PASSES_PRETREND"]) and not row["PASSES_PRETREND"]:
            return "UNRELIABLE -- fails pre-trend test"
        holds = row["PROFIT_P_HOLM"] < 0.05
        if row["PROFIT_SIGN"] == "NEGATIVE":
            return CONFIRMED_LOSS if holds else LIKELY_LOSS
        if row["PROFIT_SIGN"] == "POSITIVE" and pd.notna(row["LIFT_DETECTED"]) and row["LIFT_DETECTED"]:
            return CONFIRMED_PROFIT if holds else LIKELY_PROFIT
        if pd.notna(row["LIFT_DETECTED"]) and not row["LIFT_DETECTED"]:
            return "NO DETECTABLE LIFT -- inside placebo null"
        return "INCONCLUSIVE -- CI too wide"

    df["VERDICT"] = df.apply(_verdict, axis=1)

    lift = pooled_results.set_index("CAMPAIGN")
    df["MDE_LIFT_PER_WEEK"] = Z_POWER * df["CAMPAIGN"].map(lift["SE_PER_WEEK"])
    df["MDE_LIFT_SHARE_OF_BASELINE"] = df["MDE_LIFT_PER_WEEK"] / df["CAMPAIGN"].map(lift["TREATED_BASELINE_PER_WEEK"])
    df["MDE_PROFIT_PER_WEEK"] = Z_POWER * df["PROFIT_SE_PER_WEEK"].where(direct)
    return df.sort_values("PROFIT_PER_WEEK_POINT", ascending=False, na_position="last")


def add_campaign_totals(master_leaderboard, pooled_results, episodes, universal_outcomes):
    """
    Campaign totals: the per-week estimates times the clean treated households
    measured (N_TREATED) and the campaign's weeks in the data. The DiD
    identifies the effect on those households only; targeted households that
    also had another campaign in the four weeks before or during are not
    counted (N_NOT_MEASURED), because their change mixes two campaigns.

      N_TREATED_REDEEMED : how many of the households measured redeemed a coupon
                         of the campaign (episodes' REDEEMED). Read next to the
                         lift: a lift far larger than the redemptions can carry
                         rests on households that did not use a coupon.
      SALES_LIFT_TOTAL : the campaign's own DiD on spend (not shrunk, like the
                         profit), with a 95% interval from its SE
      PROFIT_TOTAL     : the bootstrap profit, with its 95% interval
    """
    linked_campaigns_by_hh = episodes.groupby("HOUSEHOLD_KEY")["CAMPAIGN"].apply(set).to_dict()
    never_linked_hh = set(universal_outcomes["HOUSEHOLD_KEY"].unique()) - set(linked_campaigns_by_hh)
    campaign_windows = episodes.drop_duplicates("CAMPAIGN").set_index("CAMPAIGN")[["START_DAY", "END_DAY"]]
    redeemers = episodes[episodes["REDEEMED"] == 1].groupby("CAMPAIGN")["HOUSEHOLD_KEY"].apply(set).to_dict()
    n_redeemed = {}
    for campaign in campaign_windows.index:
        treated_rows, _ = _comparison_rows(
            campaign, campaign_windows, episodes, universal_outcomes, linked_campaigns_by_hh, never_linked_hh
        )
        n_redeemed[campaign] = int(treated_rows["HOUSEHOLD_KEY"].isin(redeemers.get(campaign, set())).sum())

    windows = episodes.drop_duplicates("CAMPAIGN").set_index("CAMPAIGN")["DURATION_DAYS"]
    df = master_leaderboard.merge(
        pooled_results[["CAMPAIGN", "DID_ESTIMATE_PER_WEEK", "SE_PER_WEEK"]], on="CAMPAIGN", how="left"
    )
    df["N_TARGETED"] = df["CAMPAIGN"].map(episodes.groupby("CAMPAIGN").size())
    df["N_NOT_MEASURED"] = df["N_TARGETED"] - df["N_TREATED"]
    df["N_TREATED_REDEEMED"] = df["CAMPAIGN"].map(n_redeemed)
    df["CAMPAIGN_WEEKS"] = df["CAMPAIGN"].map(windows) / 7
    household_weeks = (df["N_TREATED"] * df["CAMPAIGN_WEEKS"]).where(df["IS_DIRECT_ESTIMATE"] == 1)
    df["SALES_LIFT_TOTAL"] = df["DID_ESTIMATE_PER_WEEK"] * household_weeks
    df["SALES_LIFT_TOTAL_CI_LOW"] = (df["DID_ESTIMATE_PER_WEEK"] - 1.96 * df["SE_PER_WEEK"]) * household_weeks
    df["SALES_LIFT_TOTAL_CI_HIGH"] = (df["DID_ESTIMATE_PER_WEEK"] + 1.96 * df["SE_PER_WEEK"]) * household_weeks
    df["PROFIT_TOTAL"] = df["PROFIT_PER_WEEK_POINT"] * household_weeks
    df["PROFIT_TOTAL_CI_LOW"] = df["PROFIT_CI_LOW"] * household_weeks
    df["PROFIT_TOTAL_CI_HIGH"] = df["PROFIT_CI_HIGH"] * household_weeks
    return df.drop(columns=["DID_ESTIMATE_PER_WEEK", "SE_PER_WEEK"])

