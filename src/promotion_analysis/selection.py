"""Winner's curse: rank on one half of the households, re-estimate on the other."""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from .did import pool_campaign_effects, run_campaign_did

log = logging.getLogger("campaign_pipeline")


# --------------------------------------------------------------------------- #
# Post-selection inference via data-splitting
# --------------------------------------------------------------------------- #
#
# A single 50/50 split of the WHOLE household universe (not a separate split
# per campaign) applied consistently everywhere -- a household is entirely in
# the "ranking" half or entirely in the "estimation" half for every campaign
# it could appear in, as either treated or control. Splitting per-campaign
# instead would let the same household serve as its own check in a different
# role across campaigns, which defeats the point.
#
# Half A: rank campaigns by SHRUNK_ESTIMATE_PER_WEEK (ties, which occur when
# a campaign type's TAU2 is 0, broken by the campaign's own half-A DiD) and
# select the top_n.
# Half B: the winners' own DiD and SE, on households that played no role in
# selecting them, for the sales lift and for profit (margin at shelf price on
# the spend change minus the change in retailer-paid discounts, as in build_incremental_roi_table).
# This held-out estimate is free of selection bias, so it is
# not shrunk: shrinking it toward the type mean would replace the campaign by
# its type, and with TAU2 = 0 it would be exactly the type mean.
# Only campaigns with a direct estimate in both halves are ranked; the
# eligibility uses household counts only, not half-B outcomes. With about 9
# candidates, the top 3 (a third) is a real selection; a top 5 would be most of them.

def split_household_universe(universal_outcomes: pd.DataFrame, seed: int = 7):
    rng = np.random.default_rng(seed)
    all_hh = universal_outcomes["HOUSEHOLD_KEY"].unique()
    shuffled = rng.permutation(all_hh)
    half = len(shuffled) // 2
    half_a, half_b = set(shuffled[:half]), set(shuffled[half:])
    log.info(
        f"Post-selection split: {len(half_a)} households in ranking half (A), "
        f"{len(half_b)} in estimation half (B)"
    )
    return half_a, half_b


def run_post_selection_pipeline(
    episodes, universal_outcomes, margin_on_shelf_by_campaign: pd.Series,
    outcome_col: str = "Y_ELIGIBLE_SALES", top_n: int = 3, seed: int = 7,
):
    half_a, half_b = split_household_universe(universal_outcomes, seed=seed)

    ep_a = episodes[episodes["HOUSEHOLD_KEY"].isin(half_a)]
    uo_a = universal_outcomes[universal_outcomes["HOUSEHOLD_KEY"].isin(half_a)]
    ep_b = episodes[episodes["HOUSEHOLD_KEY"].isin(half_b)]
    uo_b = universal_outcomes[universal_outcomes["HOUSEHOLD_KEY"].isin(half_b)]

    log.info("Post-selection: DiD and pooling on the ranking half (A)...")
    did_a = run_campaign_did(ep_a, uo_a, outcome_col=outcome_col)
    pooled_a = pool_campaign_effects(did_a, ep_a)

    log.info("Post-selection: DiD on the estimation half (B)...")
    did_b = run_campaign_did(ep_b, uo_b, outcome_col=outcome_col)
    held_out = did_b.loc[did_b["DID_ESTIMATE_PER_WEEK"].notna(), ["CAMPAIGN", "DID_ESTIMATE_PER_WEEK", "SE_PER_WEEK"]]
    held_out = held_out.rename(columns={
        "DID_ESTIMATE_PER_WEEK": "HELD_OUT_ESTIMATE_PER_WEEK", "SE_PER_WEEK": "HELD_OUT_SE_PER_WEEK",
    })

    # Per household, margin at shelf price minus retailer-paid discounts; its DiD is the profit.
    shelf_margin = uo_b["CAMPAIGN"].map(margin_on_shelf_by_campaign)
    uo_b_profit = uo_b.assign(
        Y_RETAILER_PROFIT=shelf_margin * uo_b["Y_ELIGIBLE_SHELF_SALES"] - uo_b["Y_ELIGIBLE_RETAILER_DISC"],
        Y_BASELINE_RETAILER_PROFIT=shelf_margin * uo_b["Y_BASELINE_ELIGIBLE_SHELF_SALES"]
        - uo_b["Y_BASELINE_ELIGIBLE_RETAILER_DISC"],
    )
    profit_b = run_campaign_did(ep_b, uo_b_profit, outcome_col="Y_RETAILER_PROFIT",
                                         baseline_col="Y_BASELINE_RETAILER_PROFIT")
    held_out = held_out.merge(
        profit_b[["CAMPAIGN", "DID_ESTIMATE_PER_WEEK", "SE_PER_WEEK"]].rename(columns={
            "DID_ESTIMATE_PER_WEEK": "HELD_OUT_PROFIT_PER_WEEK", "SE_PER_WEEK": "HELD_OUT_PROFIT_SE_PER_WEEK",
        }),
        on="CAMPAIGN", how="left",
    )

    ranked = (
        pooled_a[pooled_a["IS_DIRECT_ESTIMATE"] == 1]
        .loc[lambda d: d["CAMPAIGN"].isin(held_out["CAMPAIGN"]),
             ["CAMPAIGN", "SHRUNK_ESTIMATE_PER_WEEK", "DID_ESTIMATE_PER_WEEK"]]
        .rename(columns={"SHRUNK_ESTIMATE_PER_WEEK": "RANKING_ESTIMATE_PER_WEEK_A",
                         "DID_ESTIMATE_PER_WEEK": "OWN_ESTIMATE_PER_WEEK_A"})
        .sort_values(["RANKING_ESTIMATE_PER_WEEK_A", "OWN_ESTIMATE_PER_WEEK_A"], ascending=False)
    )
    log.info(f"{len(ranked)} campaigns have a direct estimate in both halves and are ranked.")
    winners = ranked.head(top_n)
    log.info(f"Top {top_n} campaigns selected on half A: {winners['CAMPAIGN'].tolist()}")

    # Side-by-side: the ranking estimate that selected each winner next to
    # its held-out estimate.
    compare = winners.merge(held_out, on="CAMPAIGN")
    compare["WINNERS_CURSE_GAP"] = (
        compare["RANKING_ESTIMATE_PER_WEEK_A"] - compare["HELD_OUT_ESTIMATE_PER_WEEK"]
    )
    log.info(
        f"Mean winner's-curse gap (ranking estimate minus held-out estimate): "
        f"{compare['WINNERS_CURSE_GAP'].mean():.3f} per week -- positive means the ranking "
        f"half systematically overstated the winners, as the winner's-curse theory predicts."
    )
    log.info(f"Held-out profit of the winners: mean {compare['HELD_OUT_PROFIT_PER_WEEK'].mean():.3f} per week.")

    return compare.sort_values("HELD_OUT_ESTIMATE_PER_WEEK", ascending=False)
