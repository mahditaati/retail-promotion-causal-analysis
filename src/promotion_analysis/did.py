"""
Episode table, transaction audit, and the per-campaign DiD with its shrinkage
and checks.

  - Treatment is CAMPAIGN ASSIGNMENT (campaign_table.csv), never redemption.
  - coupon.csv is deduplicated on (CAMPAIGN, COUPON_UPC, PRODUCT_ID) before
    eligible products are counted (dedupe_coupon_table).
  - A household with another of its own campaigns in a window a comparison
    uses is left out of that comparison (_comparison_rows): the baseline and
    the campaign window for the sales lift, and also the earlier or later
    windows a check uses, for that check.
  - The baseline of each campaign is as long as its coupon products' repurchase
    cycle needs (build_campaign_baseline_windows; BASELINE_WEEKS in the outcome
    table); run_baseline_sensitivity reruns the lift with other lengths.
  - Effects are per household-week, not campaign totals, because campaign
    duration ranges 33-162 days.
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from .config import Config
from .data import dedupe_coupon_table
from .outcomes import pre_window_column, pretrend_window_count

log = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# 1. Episode table
# --------------------------------------------------------------------------- #

def build_episode_table(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """
    Build the household x campaign episode table.
    D (treatment indicator) = row exists here = household assigned to campaign.
    Redemption is kept as a separate outcome-adjacent column, never as D.
    """
    log.info("Building episode table")

    campaign_table = tables["campaign_table"]
    campaign_desc = tables["campaign_desc"]
    coupon = dedupe_coupon_table(tables["coupon"])
    coupon_redempt = tables["coupon_redempt"]
    hh_demographic = tables["hh_demographic"]

    episodes = campaign_table.merge(
        campaign_desc[["CAMPAIGN", "DESCRIPTION", "START_DAY", "END_DAY"]].rename(
            columns={"DESCRIPTION": "CAMPAIGN_TYPE"}
        ),
        on="CAMPAIGN",
        how="left",
        validate="many_to_one",
    )
    episodes["DURATION_DAYS"] = episodes["END_DAY"] - episodes["START_DAY"] + 1

    # --- concurrent campaigns: count of *other* campaigns this household is
    # also linked to, whose windows overlap this campaign's window.
    episodes = _add_concurrent_campaign_count(episodes, campaign_desc)

    # --- eligible product count per campaign (post-dedup)
    eligible_counts = (
        coupon.groupby("CAMPAIGN")["PRODUCT_ID"].nunique().rename("ELIGIBLE_PRODUCT_COUNT")
    )
    episodes = episodes.merge(eligible_counts, on="CAMPAIGN", how="left")

    # --- redemption flag + first redemption day (household x campaign)
    redempt_agg = (
        coupon_redempt.groupby(["HOUSEHOLD_KEY", "CAMPAIGN"])["DAY"]
        .min()
        .rename("FIRST_REDEMPTION_DAY")
        .reset_index()
    )
    episodes = episodes.merge(redempt_agg, on=["HOUSEHOLD_KEY", "CAMPAIGN"], how="left")
    episodes["REDEEMED"] = episodes["FIRST_REDEMPTION_DAY"].notna().astype(int)

    # --- demographics (kept as explicit categories; missing stays missing)
    episodes = episodes.merge(hh_demographic, on="HOUSEHOLD_KEY", how="left")
    episodes["HAS_DEMOGRAPHICS"] = episodes["AGE_DESC"].notna().astype(int)

    log.info(f"Episode table: {len(episodes)} rows, {episodes['HOUSEHOLD_KEY'].nunique()} households")
    return episodes


def _add_concurrent_campaign_count(episodes: pd.DataFrame, campaign_desc: pd.DataFrame) -> pd.DataFrame:
    """
    For every episode (household, campaign), count how many OTHER campaigns
    that same household is linked to whose [START_DAY, END_DAY] overlaps this
    campaign's window. O(n_households * campaigns_per_household^2) via groupby
    -- fine at 7,208 rows / max 17 campaigns per household.
    """
    windows = campaign_desc.set_index("CAMPAIGN")[["START_DAY", "END_DAY"]]

    def _count_for_group(group: pd.DataFrame) -> pd.Series:
        camps = group["CAMPAIGN"].tolist()
        counts = []
        for c in camps:
            s0, e0 = windows.loc[c, "START_DAY"], windows.loc[c, "END_DAY"]
            n_overlap = 0
            for other in camps:
                if other == c:
                    continue
                s1, e1 = windows.loc[other, "START_DAY"], windows.loc[other, "END_DAY"]
                if s0 <= e1 and s1 <= e0:
                    n_overlap += 1
            counts.append(n_overlap)
        return pd.Series(counts, index=group.index)

    episodes = episodes.copy()
    episodes["N_CONCURRENT_CAMPAIGNS"] = (
        episodes.groupby("HOUSEHOLD_KEY", group_keys=False).apply(_count_for_group)
    )
    return episodes


# --------------------------------------------------------------------------- #
# 2. Transaction audit
# --------------------------------------------------------------------------- #

def audit_transactions(cfg: Config) -> dict:
    """
    Streams the transaction file in chunks (about 2.6M rows) and reports:
      - rows/units carried by extreme-quantity outliers (possible fuel mixing)
      - household-week combinations with zero shopping trips
      - basic negative/zero-value integrity checks
    Does not modify the file; returns a summary dict to inform filtering
    decisions made explicitly later (never silently).
    """
    log.info("Auditing transaction file (chunked)")

    qty_values = []
    total_rows = 0
    total_qty = 0.0
    neg_sales = 0
    neg_qty = 0
    hh_week_pairs = set()
    all_households = set()
    all_weeks = set()

    for chunk in pd.read_csv(cfg.paths["transaction"], chunksize=cfg.transaction_chunksize):
        chunk.columns = [c.strip() for c in chunk.columns]
        total_rows += len(chunk)
        total_qty += chunk["QUANTITY"].sum()
        neg_sales += (chunk["SALES_VALUE"] < 0).sum()
        neg_qty += (chunk["QUANTITY"] < 0).sum()

        qty_values.append(chunk["QUANTITY"].to_numpy())

        pairs = set(zip(chunk["household_key"], chunk["WEEK_NO"]))
        hh_week_pairs |= pairs
        all_households |= set(chunk["household_key"].unique())
        all_weeks |= set(chunk["WEEK_NO"].unique())

    qty_all = np.concatenate(qty_values)
    q99 = np.quantile(qty_all, 0.99)
    outlier_mask = qty_all >= q99
    outlier_row_share = outlier_mask.mean()
    outlier_unit_share = qty_all[outlier_mask].sum() / qty_all.sum()

    n_possible_hh_weeks = len(all_households) * len(all_weeks)
    no_trip_share = 1 - (len(hh_week_pairs) / n_possible_hh_weeks) if n_possible_hh_weeks else np.nan

    summary = {
        "total_rows": total_rows,
        "total_quantity": float(total_qty),
        "negative_sales_rows": int(neg_sales),
        "negative_quantity_rows": int(neg_qty),
        "top_1pct_qty_row_share": float(outlier_row_share),
        "top_1pct_qty_unit_share": float(outlier_unit_share),
        "n_households": len(all_households),
        "n_weeks": len(all_weeks),
        "household_week_no_trip_share": float(no_trip_share),
    }
    log.info(f"Audit summary: {summary}")
    log.info(
        f"Rows at or above the 99th percentile of quantity ({outlier_row_share:.1%} of rows) carry "
        f"{outlier_unit_share:.1%} of all units: raw quantity is not usable as a volume measure."
    )
    return summary


# --------------------------------------------------------------------------- #
# 3. Difference-in-differences per campaign
# --------------------------------------------------------------------------- #


def baseline_days(uo, campaign):
    """Days of the campaign's baseline (BASELINE_WEEKS in the outcome table; one pre window if absent)."""
    if "BASELINE_WEEKS" in uo.columns:
        weeks = uo.loc[uo["CAMPAIGN"] == campaign, "BASELINE_WEEKS"]
        if len(weeks):
            return 7 * int(weeks.iloc[0])
    return 7 * Config.pre_window_weeks


def _comparison_rows(
    campaign, windows, episodes, uo, linked_campaigns_by_hh, never_linked_hh,
    days_before_start: int | None = None,
    days_after_end: int = 0,
):
    """
    Treated and control rows of one campaign for a comparison over the span from
    days_before_start before the campaign's start to days_after_end after its end.

    The defaults are the span of the sales lift: the baseline (baseline_days)
    and the campaign window. A check that also uses earlier
    or later windows passes a longer span. A household with another of its own
    campaigns anywhere in the span is left out of both groups: its change between
    those windows would mix this campaign's effect with the other one's (the DiD
    can't separate overlapping treatments). Outside the span other campaigns do
    not matter, so each comparison keeps every household it can.

      Treated  = households assigned to this campaign and to no other campaign
                 whose window overlaps the span.
      Controls = every other household that is NOT linked to this campaign or to
                 a campaign whose window overlaps the span, plus households never
                 linked to any campaign. Their outcome is pulled from uo for THIS
                 campaign's calendar window, so treated and control cover the
                 identical period.
    """
    if days_before_start is None:
        days_before_start = baseline_days(uo, campaign)
    c_start, c_end = windows.loc[campaign, ["START_DAY", "END_DAY"]]
    span_start, span_end = c_start - days_before_start, c_end + days_after_end

    overlapping_campaigns = {
        other for other in windows.index
        if other != campaign and span_start <= windows.loc[other, "END_DAY"] and windows.loc[other, "START_DAY"] <= span_end
    }
    treated_hh = {
        hh for hh in episodes.loc[episodes["CAMPAIGN"] == campaign, "HOUSEHOLD_KEY"]
        if not (linked_campaigns_by_hh[hh] & overlapping_campaigns)
    }
    control_hh = {
        hh for hh, camps in linked_campaigns_by_hh.items()
        if hh not in treated_hh and not (camps & ({campaign} | overlapping_campaigns))
    }
    control_hh |= never_linked_hh - treated_hh

    campaign_rows = uo[uo["CAMPAIGN"] == campaign]
    return (
        campaign_rows[campaign_rows["HOUSEHOLD_KEY"].isin(treated_hh)].copy(),
        campaign_rows[campaign_rows["HOUSEHOLD_KEY"].isin(control_hh)].copy(),
    )


def run_campaign_did(
    episodes: pd.DataFrame,
    universal_outcomes: pd.DataFrame,
    outcome_col: str = "Y_ELIGIBLE_SALES",
    baseline_col: str = "Y_BASELINE_ELIGIBLE_SALES",
    days_before_start: int | None = None,
) -> pd.DataFrame:
    """
    For each campaign:
      1. Treated and control households from _comparison_rows, clean from
         days_before_start before the start (by default the start of the
         baseline) to the end of the campaign, with
         both columns observed (a column of a window the household was not in
         the panel for is NaN).
      2. DiD estimate = mean change of the treated households - mean change of the
         control households, where change = outcome_col - baseline_col, per week.
         baseline_col must hold the same outcome measured before the campaign, on
         the campaign window's scale.

    Treated households spend more than controls. DiD does not need equal levels,
    only that both groups would have moved in parallel without the campaign, which
    the pre-trend test in add_reliability_checks checks. Controls are deliberately
    not matched on pre-period spend: households selected for a high pre-period
    level partly fall back afterwards (regression to the mean), and that fall would
    show up as a lift.

    Returns one row per campaign with the DiD estimate and its two-sample SE (used
    for pooling weights, and in the placebo test, which compares estimate / SE
    with the same ratio on fake treatment groups: run_placebo_null), and the
    treated households' mean baseline_col per week (TREATED_BASELINE_PER_WEEK),
    the level the estimate is a change from.
    """
    log.info(f"DiD per campaign: {outcome_col} - {baseline_col}")
    results = []

    # household -> set of campaigns they're linked to, for exclusion checks
    linked_campaigns_by_hh = episodes.groupby("HOUSEHOLD_KEY")["CAMPAIGN"].apply(set).to_dict()
    never_linked_hh = set(universal_outcomes["HOUSEHOLD_KEY"].unique()) - set(linked_campaigns_by_hh)

    windows = episodes.drop_duplicates("CAMPAIGN").set_index("CAMPAIGN")[["START_DAY", "END_DAY", "DURATION_DAYS"]]

    for campaign in windows.index:
        duration_weeks = max(windows.loc[campaign, "DURATION_DAYS"] / 7.0, 1e-9)
        treated_rows, control_rows = _comparison_rows(
            campaign, windows, episodes, universal_outcomes, linked_campaigns_by_hh, never_linked_hh,
            days_before_start,
        )
        treated_rows = treated_rows.dropna(subset=[outcome_col, baseline_col])
        control_rows = control_rows.dropna(subset=[outcome_col, baseline_col])

        if len(treated_rows) < 10 or len(control_rows) < 10:
            results.append({"CAMPAIGN": campaign, "N_TREATED": len(treated_rows), "N_CONTROL": len(control_rows), "DID_ESTIMATE_PER_WEEK": np.nan, "NOTE": "insufficient sample -- not estimable"})
            continue

        change_treated = (treated_rows[outcome_col] - treated_rows[baseline_col]).to_numpy()
        change_control = (control_rows[outcome_col] - control_rows[baseline_col]).to_numpy()
        did_estimate = (change_treated.mean() - change_control.mean()) / duration_weeks
        se = np.sqrt(
            change_treated.var(ddof=1) / len(change_treated)
            + change_control.var(ddof=1) / len(change_control)
        ) / duration_weeks
        results.append({
            "CAMPAIGN": campaign,
            "N_TREATED": len(treated_rows),
            "N_CONTROL": len(control_rows),
            "DID_ESTIMATE_PER_WEEK": did_estimate,
            "SE_PER_WEEK": se,
            "TREATED_BASELINE_PER_WEEK": treated_rows[baseline_col].mean() / duration_weeks,
            "NOTE": "single campaign -- pool across campaigns before reporting",
        })

    results = pd.DataFrame(results)
    not_estimable = sorted(int(c) for c in results.loc[results["DID_ESTIMATE_PER_WEEK"].isna(), "CAMPAIGN"])
    if not_estimable:
        log.info(f"No estimate, fewer than 10 clean treated or control households: "
                 f"{len(not_estimable)} campaigns {not_estimable}")
    return results


# --------------------------------------------------------------------------- #
# 4. Hierarchical shrinkage and ranking
# --------------------------------------------------------------------------- #

def pool_campaign_effects(did_results: pd.DataFrame, episodes: pd.DataFrame) -> pd.DataFrame:
    """
    Random-effects (DerSimonian-Laird) partial pooling of the per-campaign DiD
    estimates, nested by campaign type (TypeA/B/C from campaign_desc's
    DESCRIPTION field):

      1. Campaigns with too few treated/control households (DID_ESTIMATE_PER_WEEK
         is NaN) have no comparison of their own. They keep a NaN estimate and
         no rank and are reported as not estimable: their type's pooled mean
         would be a prior, not a measurement of the campaign.
      2. Campaigns WITH a direct estimate are shrunk toward their type's pooled
         mean in proportion to how noisy they are (small SE -> little shrinkage,
         large SE -> shrunk hard toward the group). This stops small campaigns
         from ranking high by chance. It does not remove the winner's curse;
         the held-out check (run_post_selection_pipeline) measures what is left.

    Returns did_results with added columns: GROUP_MEAN,
    TAU2 (between-campaign variance within type), SHRUNK_ESTIMATE_PER_WEEK,
    IS_DIRECT_ESTIMATE (0 if this campaign had no usable sample and is not
    estimable), and RANK (by SHRUNK_ESTIMATE_PER_WEEK, descending; empty when
    not estimable).
    """
    log.info("Pooling campaign effects (empirical-Bayes shrinkage by campaign type)")

    campaign_type = episodes.drop_duplicates("CAMPAIGN").set_index("CAMPAIGN")["CAMPAIGN_TYPE"]
    df = did_results.copy()
    df["CAMPAIGN_TYPE"] = df["CAMPAIGN"].map(campaign_type)
    df["IS_DIRECT_ESTIMATE"] = df["DID_ESTIMATE_PER_WEEK"].notna().astype(int)

    def _pool_group(group: pd.DataFrame) -> pd.DataFrame:
        direct = group[group["IS_DIRECT_ESTIMATE"] == 1]
        if len(direct) == 0:
            group["GROUP_MEAN"] = np.nan
            group["TAU2"] = np.nan
            group["SHRUNK_ESTIMATE_PER_WEEK"] = np.nan
            return group

        y = direct["DID_ESTIMATE_PER_WEEK"].to_numpy()
        se = direct["SE_PER_WEEK"].replace(0, np.nan).to_numpy()
        se = np.where(np.isnan(se), np.nanmedian(se) if not np.all(np.isnan(se)) else 1.0, se)
        w = 1.0 / (se ** 2)

        y_bar = np.sum(w * y) / np.sum(w)
        if len(y) > 1:
            Q = np.sum(w * (y - y_bar) ** 2)
            C = np.sum(w) - np.sum(w ** 2) / np.sum(w)
            tau2 = max(0.0, (Q - (len(y) - 1)) / C) if C > 0 else 0.0
        else:
            tau2 = 0.0  # single-campaign type: no between-campaign variance to estimate

        group["GROUP_MEAN"] = y_bar
        group["TAU2"] = tau2

        def _shrink(row):
            if row["IS_DIRECT_ESTIMATE"] == 0:
                return np.nan  # no direct estimate: not estimable
            se_i2 = row["SE_PER_WEEK"] ** 2 if pd.notna(row["SE_PER_WEEK"]) and row["SE_PER_WEEK"] > 0 else np.nanmedian(se) ** 2
            if tau2 == 0:
                return y_bar
            lam = tau2 / (tau2 + se_i2)  # weight on the campaign's own estimate
            return lam * row["DID_ESTIMATE_PER_WEEK"] + (1 - lam) * y_bar

        group["SHRUNK_ESTIMATE_PER_WEEK"] = group.apply(_shrink, axis=1)
        return group

    pooled = df.groupby("CAMPAIGN_TYPE", group_keys=False).apply(_pool_group)

    pooled = pooled.sort_values("SHRUNK_ESTIMATE_PER_WEEK", ascending=False).reset_index(drop=True)
    pooled["RANK"] = (
        pd.Series(pooled.index + 1, index=pooled.index)
        .where(pooled["SHRUNK_ESTIMATE_PER_WEEK"].notna())
        .astype("Int64")
    )

    log.info(
        f"Pooling complete: {pooled['IS_DIRECT_ESTIMATE'].sum()} campaigns had a direct "
        f"estimate, {len(pooled) - pooled['IS_DIRECT_ESTIMATE'].sum()} have too few "
        f"households and are not estimable."
    )
    return pooled


# --------------------------------------------------------------------------- #
# 5. Placebo null and pre-trend test
# --------------------------------------------------------------------------- #

def run_placebo_null(
    episodes: pd.DataFrame,
    universal_outcomes: pd.DataFrame,
    outcome_col: str = "Y_ELIGIBLE_SALES",
    baseline_col: str = "Y_BASELINE_ELIGIBLE_SALES",
    n_draws_per_campaign: int = 2000,
    seed: int = 42,
    days_before_start: int | None = None,
) -> pd.DataFrame:
    """
    Where run_campaign_did's estimate sits when nothing happened.

    For each campaign with a direct estimate, households are drawn at random from
    that campaign's own control pool (_comparison_rows over the same span as the
    estimate it tests: days_before_start) and labelled treated (as many as the real
    treated group, at most half the pool); the rest of the pool are the controls.
    The same DiD is run on these fake groups, with the same columns, and divided
    by its own two-sample SE. Repeating this gives the spread of that ratio when
    nothing happened, for this campaign's window and sample size.

    The ratio, not the DiD itself, is what the real estimate is compared with
    (placebo_p_values): the fake groups are all control households and have their
    spread, while targeted households are heavier buyers whose changes vary more,
    so raw fake DiDs would spread less than the real estimate does by chance.
    Dividing each estimate by its own SE puts both on the same scale.

    Returns one row per draw: CAMPAIGN, PLACEBO_DID_PER_WEEK, PLACEBO_T.
    """
    log.info(f"Placebo null for {outcome_col} - {baseline_col}: {n_draws_per_campaign} fake treatments per campaign")
    rng = np.random.default_rng(seed)

    linked_campaigns_by_hh = episodes.groupby("HOUSEHOLD_KEY")["CAMPAIGN"].apply(set).to_dict()
    never_linked_hh = set(universal_outcomes["HOUSEHOLD_KEY"].unique()) - set(linked_campaigns_by_hh)
    windows = episodes.drop_duplicates("CAMPAIGN").set_index("CAMPAIGN")[["START_DAY", "END_DAY", "DURATION_DAYS"]]

    draws = []
    for campaign in windows.index:
        duration_weeks = max(windows.loc[campaign, "DURATION_DAYS"] / 7.0, 1e-9)
        treated_rows, control_rows = _comparison_rows(
            campaign, windows, episodes, universal_outcomes, linked_campaigns_by_hh, never_linked_hh,
            days_before_start,
        )
        treated_rows = treated_rows.dropna(subset=[outcome_col, baseline_col])
        control_rows = control_rows.dropna(subset=[outcome_col, baseline_col])
        if len(treated_rows) < 10 or len(control_rows) < 10:
            continue  # no direct estimate to test

        pool = control_rows.reset_index(drop=True)
        n_fake_treated = min(len(treated_rows), len(pool) // 2)
        change = (pool[outcome_col] - pool[baseline_col]).to_numpy()

        for _ in range(n_draws_per_campaign):
            is_treated = np.zeros(len(pool), dtype=bool)
            is_treated[rng.permutation(len(pool))[:n_fake_treated]] = True
            fake_treated, fake_control = change[is_treated], change[~is_treated]
            placebo_did = (fake_treated.mean() - fake_control.mean()) / duration_weeks
            placebo_se = np.sqrt(
                fake_treated.var(ddof=1) / len(fake_treated)
                + fake_control.var(ddof=1) / len(fake_control)
            ) / duration_weeks
            draws.append({"CAMPAIGN": campaign, "PLACEBO_DID_PER_WEEK": placebo_did,
                          "PLACEBO_T": placebo_did / placebo_se})

    return pd.DataFrame(draws, columns=["CAMPAIGN", "PLACEBO_DID_PER_WEEK", "PLACEBO_T"])


def placebo_p_values(t_statistics: pd.Series, placebo_draws: pd.DataFrame) -> pd.Series:
    """
    Two-sided empirical p-value of each campaign's estimate / SE against the
    PLACEBO_T of that campaign's own placebo draws: twice the smaller tail share,
    counting the estimate as one of the draws (so p is never 0), capped at 1.

    t_statistics is indexed by CAMPAIGN. Campaigns without draws get NaN.
    """
    null_by_campaign = placebo_draws.groupby("CAMPAIGN")["PLACEBO_T"].apply(np.asarray).to_dict()

    def _p_value(campaign, estimate):
        null = null_by_campaign.get(campaign)
        if null is None or pd.isna(estimate):
            return np.nan
        upper = (1 + np.sum(null >= estimate)) / (len(null) + 1)
        lower = (1 + np.sum(null <= estimate)) / (len(null) + 1)
        return min(1.0, 2 * min(upper, lower))

    return pd.Series({campaign: _p_value(campaign, t) for campaign, t in t_statistics.items()})


def run_level_adjusted_did(
    episodes: pd.DataFrame,
    universal_outcomes: pd.DataFrame,
    outcome_col: str = "Y_ELIGIBLE_SALES",
    baseline_col: str = "Y_BASELINE_ELIGIBLE_SALES",
    level_col: str = "Y_EARLY_BASELINE_ELIGIBLE_SALES",
) -> pd.DataFrame:
    """
    The DiD of run_campaign_did, adjusted for each household's spend
    level, in case heavy and light shoppers trend differently (outcome-regression
    DiD for the effect on the treated, Sant'Anna and Zhao 2020).

    On the control households, change = outcome_col - baseline_col is regressed
    on level_col; the fitted line gives each treated household the change it
    would have had without the campaign, and the estimate is the treated
    households' mean change minus that counterfactual, per week. The level is
    measured in the window before the baseline: the baseline itself sits inside
    the change, so adjusting for it would bring back regression to the mean.

    SE: treated sampling variance plus the variance of the fitted line at the
    treated mean level (heteroskedasticity-robust, HC1). A robustness check,
    not a replacement: it has no pre-trend test of its own, because the window
    that test would use is the one the level comes from. It runs on the
    households of run_campaign_did whose level is observed (in the panel over
    that window), so the two can be read side by side: the level is a
    covariate, not a change, and another campaign in its window would only blur
    it, on treated and control households alike.

    Returns one row per campaign with a direct estimate: CAMPAIGN,
    ADJUSTED_DID_PER_WEEK, ADJUSTED_SE_PER_WEEK.
    """
    linked_campaigns_by_hh = episodes.groupby("HOUSEHOLD_KEY")["CAMPAIGN"].apply(set).to_dict()
    never_linked_hh = set(universal_outcomes["HOUSEHOLD_KEY"].unique()) - set(linked_campaigns_by_hh)
    windows = episodes.drop_duplicates("CAMPAIGN").set_index("CAMPAIGN")[["START_DAY", "END_DAY", "DURATION_DAYS"]]

    rows = []
    for campaign in windows.index:
        duration_weeks = max(windows.loc[campaign, "DURATION_DAYS"] / 7.0, 1e-9)
        treated_rows, control_rows = _comparison_rows(
            campaign, windows, episodes, universal_outcomes, linked_campaigns_by_hh, never_linked_hh
        )
        treated_rows = treated_rows.dropna(subset=[outcome_col, baseline_col, level_col])
        control_rows = control_rows.dropna(subset=[outcome_col, baseline_col, level_col])
        if len(treated_rows) < 10 or len(control_rows) < 10:
            continue

        change_treated = (treated_rows[outcome_col] - treated_rows[baseline_col]).to_numpy()
        change_control = (control_rows[outcome_col] - control_rows[baseline_col]).to_numpy()
        X = np.column_stack([np.ones(len(control_rows)), control_rows[level_col].to_numpy()])
        beta = np.linalg.lstsq(X, change_control, rcond=None)[0]
        resid = change_control - X @ beta
        n, k = X.shape
        XtX_inv = np.linalg.inv(X.T @ X)
        cov_beta = XtX_inv @ (X.T * resid ** 2) @ X @ XtX_inv * n / (n - k)

        x_treated = np.array([1.0, treated_rows[level_col].mean()])
        estimate = (change_treated.mean() - x_treated @ beta) / duration_weeks
        se = np.sqrt(
            change_treated.var(ddof=1) / len(change_treated) + x_treated @ cov_beta @ x_treated
        ) / duration_weeks
        rows.append({"CAMPAIGN": campaign, "ADJUSTED_DID_PER_WEEK": estimate, "ADJUSTED_SE_PER_WEEK": se})

    return pd.DataFrame(rows, columns=["CAMPAIGN", "ADJUSTED_DID_PER_WEEK", "ADJUSTED_SE_PER_WEEK"])


def _mean_covariance(changes):
    """
    Covariance matrix of the column means of changes (households x windows; NaN
    where a household is not used for that window). The households of a farther
    window are a subset of those of a nearer one, so the covariance of two
    means is the households' covariance over the farther window's households
    divided by the larger count.
    """
    n = (~np.isnan(changes)).sum(axis=0)
    m = changes.shape[1]
    cov = np.empty((m, m))
    for j in range(m):
        for k in range(j, m):
            both = ~np.isnan(changes[:, j]) & ~np.isnan(changes[:, k])
            x, y = changes[both, j], changes[both, k]
            cov[j, k] = cov[k, j] = (
                ((x - x.mean()) * (y - y.mean())).sum() / (both.sum() - 1) / max(n[j], n[k])
            )
    return cov


def _joint_did(changes_treated, changes_control):
    """Per-window DiDs, their covariance and the Wald statistic of all being 0."""
    did = np.nanmean(changes_treated, axis=0) - np.nanmean(changes_control, axis=0)
    cov = _mean_covariance(changes_treated) + _mean_covariance(changes_control)
    return did, cov, float(did @ np.linalg.pinv(cov) @ did)


def run_pretrend_test(episodes, universal_outcomes, n_draws_per_campaign=2000, seed=42, min_households=10,
                      window_weeks=Config.pre_window_weeks, campaigns=None, skip_windows=0):
    """
    Pre-trend test of the sales lift over several windows before the baseline.

    For each campaign with a direct estimate, the windows of window_weeks before
    its baseline, as many as cover the campaign's length (pretrend_window_count):
    the DiD assumes the treated-control gap of the baseline holds over the
    campaign, so the test checks that it held over as long a stretch before it.
    For each window, the DiD of its eligible spend against the baseline (scaled
    like the lift, per household-week) is the change of the treated-control gap
    from that window to the baseline; without a trend every one is near 0.

    Each window uses the households of the lift's estimate that also had no other
    campaign of their own back to that window and were in the panel then; with
    fewer than min_households of them on either side it is left out, and so are
    the windows before it. A campaign with no window left is not tested (NaN),
    and its estimate stands.

    The windows are tested together: a Wald statistic of all the window DiDs,
    with their covariance (the same households appear in several windows),
    against its placebo null, the same statistic on fake treated groups drawn
    from the controls (as run_placebo_null). With one window this is the
    two-sided placebo test of that window's DiD.

    A failed test means the groups were already moving apart, so the lift is not
    reliable. The estimate is not corrected with the trend: targeted households
    were picked on their past buying and drift back towards the controls at a
    pace that slows and stops, so continuing a line through the campaign weeks
    would make up a lift or a loss.

    campaigns limits the test to those campaigns (all by default; then the
    window counts are logged). skip_windows leaves out that many windows right
    before the baseline and tests the ones after them: households picked on
    their spend in a window drift back from it by chance, so its gap is no test
    of the trend (segments.py).

    Returns (one row per tested campaign: CAMPAIGN, PRETREND_WINDOWS,
    PRETREND_WALD, PRETREND_P_VALUE, PRETREND_LARGEST_PER_WEEK (the window DiD
    largest in size); one row per window: CAMPAIGN, WINDOW_START_WEEK,
    WINDOW_END_WEEK (weeks relative to the start), GAP_CHANGE_PER_WEEK, SE_PER_WEEK,
    N_TREATED, N_CONTROL; placebo draws: CAMPAIGN, PLACEBO_WALD).
    """
    if campaigns is None:
        log.info("Pre-trend test: the treated-control gap in the windows before the baseline against the baseline")
    rng = np.random.default_rng(seed)
    linked_campaigns_by_hh = episodes.groupby("HOUSEHOLD_KEY")["CAMPAIGN"].apply(set).to_dict()
    never_linked_hh = set(universal_outcomes["HOUSEHOLD_KEY"].unique()) - set(linked_campaigns_by_hh)
    windows = episodes.drop_duplicates("CAMPAIGN").set_index("CAMPAIGN")[["START_DAY", "END_DAY", "DURATION_DAYS"]]
    window_days = 7 * window_weeks

    tests, by_window, draws = [], [], []
    for campaign in windows.index if campaigns is None else campaigns:
        duration_days = windows.loc[campaign, "DURATION_DAYS"]
        duration_weeks = max(duration_days / 7.0, 1e-9)
        args = (campaign, windows, episodes, universal_outcomes, linked_campaigns_by_hh, never_linked_hh)
        treated_rows, control_rows = _comparison_rows(*args)
        treated_rows = treated_rows.dropna(subset=["Y_ELIGIBLE_SALES", "Y_BASELINE_ELIGIBLE_SALES"])
        control_rows = control_rows.dropna(subset=["Y_ELIGIBLE_SALES", "Y_BASELINE_ELIGIBLE_SALES"])
        if len(treated_rows) < min_households or len(control_rows) < min_households:
            continue  # no direct estimate to test

        n_baseline = baseline_days(universal_outcomes, campaign) // window_days
        columns_t, columns_c, spans = [], [], []
        first = n_baseline + skip_windows + 1
        for k in range(first, first + pretrend_window_count(duration_days, window_weeks)):
            col = pre_window_column(k)
            if col not in universal_outcomes.columns:
                break
            clean_t, clean_c = (set(rows["HOUSEHOLD_KEY"]) for rows in _comparison_rows(*args, k * window_days))
            change = []
            for rows, clean in ((treated_rows, clean_t), (control_rows, clean_c)):
                used = rows["HOUSEHOLD_KEY"].isin(clean) & rows[col].notna()
                change.append(((rows[col] - rows["Y_BASELINE_ELIGIBLE_SALES"]) / duration_weeks)
                              .where(used).to_numpy())
            if min((~np.isnan(change[0])).sum(), (~np.isnan(change[1])).sum()) < min_households:
                break
            columns_t.append(change[0]); columns_c.append(change[1])
            spans.append((-k * window_weeks, -(k - 1) * window_weeks))
        if not spans:
            tests.append({"CAMPAIGN": campaign, "PRETREND_WINDOWS": 0})
            continue

        changes_t, changes_c = np.column_stack(columns_t), np.column_stack(columns_c)
        did, cov, wald = _joint_did(changes_t, changes_c)
        for j, (first_week, last_week) in enumerate(spans):
            by_window.append({
                "CAMPAIGN": campaign, "WINDOW_START_WEEK": first_week, "WINDOW_END_WEEK": last_week,
                "GAP_CHANGE_PER_WEEK": did[j], "SE_PER_WEEK": np.sqrt(cov[j, j]),
                "N_TREATED": int((~np.isnan(changes_t[:, j])).sum()),
                "N_CONTROL": int((~np.isnan(changes_c[:, j])).sum()),
            })

        n_fake_treated = min(len(changes_t), len(changes_c) // 2)
        null = []
        for _ in range(n_draws_per_campaign):
            order = rng.permutation(len(changes_c))
            fake_t, fake_c = changes_c[order[:n_fake_treated]], changes_c[order[n_fake_treated:]]
            if min((~np.isnan(fake_t)).sum(axis=0).min(), (~np.isnan(fake_c)).sum(axis=0).min()) < 2:
                continue
            null.append(_joint_did(fake_t, fake_c)[2])
        null = np.asarray(null)
        draws.append(pd.DataFrame({"CAMPAIGN": campaign, "PLACEBO_WALD": null}))
        tests.append({
            "CAMPAIGN": campaign, "PRETREND_WINDOWS": len(spans), "PRETREND_WALD": wald,
            "PRETREND_P_VALUE": (1 + np.sum(null >= wald)) / (len(null) + 1),
            "PRETREND_LARGEST_PER_WEEK": did[np.argmax(np.abs(did))],
        })

    tests = pd.DataFrame(tests, columns=["CAMPAIGN", "PRETREND_WINDOWS", "PRETREND_WALD", "PRETREND_P_VALUE",
                                         "PRETREND_LARGEST_PER_WEEK"])
    by_window = pd.DataFrame(by_window, columns=["CAMPAIGN", "WINDOW_START_WEEK", "WINDOW_END_WEEK",
                                                 "GAP_CHANGE_PER_WEEK", "SE_PER_WEEK", "N_TREATED", "N_CONTROL"])
    draws = pd.concat(draws, ignore_index=True) if draws else pd.DataFrame(columns=["CAMPAIGN", "PLACEBO_WALD"])
    if campaigns is None:
        log.info(f"Pre-trend windows per tested campaign: "
                 f"{tests['PRETREND_WINDOWS'].value_counts().sort_index().to_dict()}")
    return tests, by_window, draws


def holm_adjust(p_values: pd.Series) -> pd.Series:
    """Holm step-down adjusted p-values (family = the series passed)."""
    p = p_values.dropna().sort_values()
    n = len(p)
    adjusted = np.maximum.accumulate([min(1.0, (n - i) * value) for i, value in enumerate(p)])
    return pd.Series(adjusted, index=p.index).reindex(p_values.index)


def run_baseline_sensitivity(episodes, universal_outcomes, baseline_weeks=(4, 8, 12), n_draws_per_campaign=2000,
                             window_weeks=Config.pre_window_weeks):
    """
    The sales lift of every campaign with baselines of other lengths: the DiD of
    run_campaign_did (not shrunk), its placebo p-value (run_placebo_null) and the
    Holm-adjusted p-value over the campaigns estimable with that baseline. A
    baseline is the mean of the nearest windows of window_weeks before the start;
    each length keeps the households clean of other campaigns over it, so longer
    baselines may leave fewer households, or too few to estimate (NaN). Households
    are those of the outcome table, in the panel over the campaign's own baseline.

    Returns one row per campaign and length: CAMPAIGN, BASELINE_WEEKS,
    IS_MAIN_BASELINE, N_TREATED, N_CONTROL, DID_ESTIMATE_PER_WEEK, SE_PER_WEEK,
    PLACEBO_P_VALUE, LIFT_P_HOLM.
    """
    main = universal_outcomes.groupby("CAMPAIGN")["BASELINE_WEEKS"].first()
    rows = []
    for weeks in baseline_weeks:
        n_windows = weeks // window_weeks
        columns = [pre_window_column(k) for k in range(1, n_windows + 1)]
        uo = universal_outcomes.assign(
            BASELINE_WEEKS=weeks,
            Y_BASELINE_ELIGIBLE_SALES=universal_outcomes[columns].mean(axis=1, skipna=False),
        )
        log.info(f"Baseline sensitivity: {weeks} weeks")
        result = run_campaign_did(episodes, uo)
        draws = run_placebo_null(episodes, uo, n_draws_per_campaign=n_draws_per_campaign)
        result = result.set_index("CAMPAIGN")
        p = placebo_p_values(result["DID_ESTIMATE_PER_WEEK"] / result["SE_PER_WEEK"], draws)
        result["PLACEBO_P_VALUE"] = p
        result["LIFT_P_HOLM"] = holm_adjust(p)
        result["BASELINE_WEEKS"] = weeks
        rows.append(result.reset_index())
    out = pd.concat(rows, ignore_index=True)
    out["IS_MAIN_BASELINE"] = out["CAMPAIGN"].map(main) == out["BASELINE_WEEKS"]
    return out[["CAMPAIGN", "BASELINE_WEEKS", "IS_MAIN_BASELINE", "N_TREATED", "N_CONTROL",
                "DID_ESTIMATE_PER_WEEK", "SE_PER_WEEK", "PLACEBO_P_VALUE", "LIFT_P_HOLM"]].sort_values(
        ["CAMPAIGN", "BASELINE_WEEKS"]).reset_index(drop=True)


def add_reliability_checks(pooled_results, did_results, episodes, universal_outcomes):
    """
    Adds the checks every direct estimate gets, as separate questions:

      Significance -- PLACEBO_P_VALUE, LIFT_DETECTED. Is the sales lift, divided
        by its SE, outside the placebo null of the same ratio (run_placebo_null)?
        If not, this comparison measured no signal, which is not the same as
        showing there is no effect.
      Falsification -- PRETREND_WINDOWS, PRETREND_P_VALUE, PRETREND_LARGEST_PER_WEEK,
        PASSES_PRETREND. Did the treated-control gap stay where it was in the
        baseline over the windows before it (run_pretrend_test)? Nothing was
        launched then, so a gap that moved beyond its placebo null means treated
        and control households were already moving apart, and the real estimate
        is not reliable whatever its sign. A campaign with too few households
        clean of other campaigns in those windows is not tested (NaN), and its
        estimate stands.
      Robustness -- ADJUSTED_DID_PER_WEEK, ADJUSTED_SE_PER_WEEK. The same DiD
        adjusted for the households' spend level (run_level_adjusted_did); next
        to DID_ESTIMATE_PER_WEEK it shows whether level-dependent trends move
        the estimate. Reported, not used in the verdict.

    Campaigns without a direct estimate are not tested (NaN / <NA>). With n
    campaigns tested at the 5% level, about 0.05 * n false alarms are expected per
    check.
    Returns pooled_results with the new columns, all placebo draws (column TEST;
    the pre-trend draws in PLACEBO_WALD) and the pre-trend DiD of each window.
    """
    lift_draws = run_placebo_null(episodes, universal_outcomes)
    did = did_results.set_index("CAMPAIGN")
    lift_t = did["DID_ESTIMATE_PER_WEEK"] / did["SE_PER_WEEK"]
    pretrend, pretrend_by_window, pretrend_draws = run_pretrend_test(episodes, universal_outcomes)

    out = pooled_results.copy()
    out["PLACEBO_P_VALUE"] = out["CAMPAIGN"].map(placebo_p_values(lift_t, lift_draws))
    out["LIFT_DETECTED"] = (out["PLACEBO_P_VALUE"] < 0.05).astype("boolean").mask(out["PLACEBO_P_VALUE"].isna())
    out = out.merge(pretrend.drop(columns="PRETREND_WALD"), on="CAMPAIGN", how="left")
    out["PASSES_PRETREND"] = (out["PRETREND_P_VALUE"] >= 0.05).astype("boolean").mask(out["PRETREND_P_VALUE"].isna())
    out = out.merge(run_level_adjusted_did(episodes, universal_outcomes), on="CAMPAIGN", how="left")

    n_tested = int(out["PLACEBO_P_VALUE"].notna().sum())
    log.info(f"Sales lift outside its placebo null (p < 0.05): {int(out['LIFT_DETECTED'].sum())}/{n_tested} tested campaigns")
    log.info(f"Pre-trend test failed (p < 0.05): {int((~out['PASSES_PRETREND']).sum())}/"
             f"{int(out['PASSES_PRETREND'].notna().sum())} tested campaigns")
    shift = ((out["ADJUSTED_DID_PER_WEEK"] - out["DID_ESTIMATE_PER_WEEK"]) / out["SE_PER_WEEK"]).abs()
    log.info(f"Level-adjusted DiD vs plain DiD: correlation "
             f"{out['ADJUSTED_DID_PER_WEEK'].corr(out['DID_ESTIMATE_PER_WEEK']):.3f}, shift in plain SEs: "
             f"median {shift.median():.2f}, max {shift.max():.2f}")

    placebo_draws = pd.concat(
        [lift_draws.assign(TEST="lift"), pretrend_draws.assign(TEST="pretrend")], ignore_index=True
    )
    return out, placebo_draws, pretrend_by_window


# --------------------------------------------------------------------------- #
# 6. Orchestration
# --------------------------------------------------------------------------- #
def run_pipeline(cfg: Config, tables: dict, universal_outcomes: pd.DataFrame) -> dict:
    """
    Episode table, transaction audit, per-campaign DiD, shrinkage and checks,
    on the reference tables (load_reference_tables) and the outcome table
    (build_universal_outcomes).
    """
    episodes = build_episode_table(tables)
    audit_summary = audit_transactions(cfg)

    episodes_with_outcomes = episodes.merge(
        universal_outcomes, on=["HOUSEHOLD_KEY", "CAMPAIGN"], how="left"
    )
    # A targeted household with no row was not in the panel over this campaign's
    # windows: its outcomes stay NaN.

    did_results = run_campaign_did(episodes, universal_outcomes)
    pooled_results = pool_campaign_effects(did_results, episodes)
    pooled_results, placebo_draws, pretrend_by_window = add_reliability_checks(
        pooled_results, did_results, episodes, universal_outcomes
    )
    baseline_sensitivity = run_baseline_sensitivity(episodes, universal_outcomes)

    return {
        "episodes": episodes_with_outcomes,
        "audit_summary": audit_summary,
        "did_results": did_results,
        "pooled_results": pooled_results,
        "placebo_draws": placebo_draws,
        "pretrend_by_window": pretrend_by_window,
        "baseline_sensitivity": baseline_sensitivity,
    }
