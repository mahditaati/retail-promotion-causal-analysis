"""One row per campaign with its verdict."""
from __future__ import annotations

import numpy as np
import pandas as pd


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

def build_master_leaderboard(pooled_results, roi_intervals, post_selection_summary, margin_econ, fake_date_checks):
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
        if row["PROFIT_SIGN"] == "NEGATIVE":
            return "CONFIRMED LOSS"
        if row["PROFIT_SIGN"] == "POSITIVE" and pd.notna(row["LIFT_DETECTED"]) and row["LIFT_DETECTED"]:
            return "CONFIRMED PROFIT"
        if pd.notna(row["LIFT_DETECTED"]) and not row["LIFT_DETECTED"]:
            return "NO DETECTABLE LIFT -- inside placebo null"
        return "INCONCLUSIVE -- CI too wide"

    df["VERDICT"] = df.apply(_verdict, axis=1)
    return df.sort_values("PROFIT_PER_WEEK_POINT", ascending=False, na_position="last")
