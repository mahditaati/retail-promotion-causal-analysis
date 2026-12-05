"""In-store display and mailer support of each campaign's coupon products."""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from .did import _comparison_rows, baseline_days

log = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# Display and mailer support
# --------------------------------------------------------------------------- #
#
# causal_data.csv lists, per product, store and week, whether the product was on
# display in the store and whether it was in the retailer's weekly mailer (only
# rows with one of them). Both are store-wide: every household shopping in the
# store that week sees them, targeted or not.
#
# Exposure of a household to a campaign's support in a window = the sum over
# stores of its share of baskets in the store before the campaign starts, times
# the share of the campaign's coupon products x weeks of the window on display
# (or in the mailer) in that store. The store shares come from before the start,
# so the coupons cannot move them.
#
# Two uses:
#   - A check of the DiD: if support of the coupon products rose more for the
#     targeted households than for the controls between the baseline and the
#     campaign, part of the lift would be the display or the mailer. The lift is
#     re-estimated with each household's change in exposure as a covariate.
#   - The channel dimension of the patterns: how much the retailer raised the
#     display and mailer support of the coupon products during the campaign, in
#     the stores of the targeted households. Not the level of support, which
#     mostly follows how many products the coupons cover.

SUPPORT_KINDS = ("DISPLAY", "MAILER", "ANY")


def day_to_week(day):
    """WEEK_NO of the data files: week 1 is days 1-5, then weeks of 7 days."""
    return (day + 8) // 7


def load_instore_support(cfg, coupon):
    """
    Per CAMPAIGN, STORE_ID and WEEK_NO, how many of the campaign's coupon products
    were on display (DISPLAY), in the mailer (MAILER) or either (ANY); and the
    number of coupon products per campaign. (None, None) if the file is missing.
    """
    path = cfg.paths["causal"]
    if not path.exists():
        log.info(f"{path.name} not found: no display and mailer check, no channel pattern")
        return None, None
    products = coupon[["CAMPAIGN", "PRODUCT_ID"]].drop_duplicates()
    wanted = set(products["PRODUCT_ID"])
    counts = []
    for chunk in pd.read_csv(path, chunksize=cfg.transaction_chunksize,
                             dtype={"display": str, "mailer": str}):
        chunk = chunk[chunk["PRODUCT_ID"].isin(wanted)].merge(products, on="PRODUCT_ID")
        chunk["DISPLAY"] = chunk["display"] != "0"
        chunk["MAILER"] = chunk["mailer"] != "0"
        chunk["ANY"] = chunk["DISPLAY"] | chunk["MAILER"]
        counts.append(chunk.groupby(["CAMPAIGN", "STORE_ID", "WEEK_NO"])[list(SUPPORT_KINDS)].sum())
    support = pd.concat(counts).groupby(level=[0, 1, 2]).sum().reset_index()
    log.info(f"Display and mailer support: {len(support):,} campaign-store-weeks, "
             f"weeks {support['WEEK_NO'].min()}-{support['WEEK_NO'].max()}, {support['STORE_ID'].nunique()} stores")
    return support, products.groupby("CAMPAIGN").size()


def load_baskets(cfg):
    """One row per basket: household_key, DAY, STORE_ID."""
    baskets = [chunk.drop_duplicates("BASKET_ID") for chunk in pd.read_csv(
        cfg.paths["transaction"], usecols=["household_key", "BASKET_ID", "DAY", "STORE_ID"],
        chunksize=cfg.transaction_chunksize)]
    return pd.concat(baskets).drop_duplicates("BASKET_ID")[["household_key", "DAY", "STORE_ID"]]


def _store_support(support, n_products, campaign, first_day, last_day, kind):
    """
    Share of the campaign's coupon products x weeks with support, per store, over
    the days given; only weeks the file covers count (a week it does not list is
    unknown, not a week without support). None if it covers none of them.
    """
    weeks = range(max(day_to_week(first_day), support["WEEK_NO"].min()),
                  min(day_to_week(last_day), support["WEEK_NO"].max()) + 1)
    if not len(weeks):
        return None
    sub = support[(support["CAMPAIGN"] == campaign) & support["WEEK_NO"].isin(weeks)]
    return sub.groupby("STORE_ID")[kind].sum() / (n_products[campaign] * len(weeks))


def _store_weights(baskets, households, before_day):
    """Each household's share of baskets per store before before_day."""
    before = baskets[(baskets["DAY"] < before_day) & baskets["household_key"].isin(households)]
    n = before.groupby(["household_key", "STORE_ID"]).size()
    return n / n.groupby(level=0).transform("sum")


def _exposure(weights, store_share):
    stores = weights.index.get_level_values("STORE_ID")
    return (weights * store_share.reindex(stores).fillna(0).to_numpy()).groupby(level=0).sum()


def _ols_hc1(y, X):
    """Coefficients (intercept first) and heteroskedasticity-robust (HC1) SEs."""
    X = np.column_stack([np.ones(len(y)), X])
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    resid = y - X @ beta
    bread = np.linalg.pinv(X.T @ X)
    cov = bread @ (X.T * resid ** 2) @ X @ bread * len(y) / (len(y) - X.shape[1])
    return beta, np.sqrt(np.diag(cov))


def run_instore_check(episodes, universal_outcomes, support, n_products, baskets, min_households=10):
    """
    For each campaign with a direct estimate: the change in exposure to display
    and to mailer support of its coupon products from the baseline to the
    campaign weeks, treated minus control; and the lift with and without the two
    changes as covariates, on the households with baskets before the start.

    Returns one row per campaign: CAMPAIGN, N_TREATED, N_CONTROL (households
    used), N_NO_STORE_HISTORY (left out: no basket before the start; all of
    them if the file does not cover the baseline or the campaign weeks),
    DISPLAY_CHANGE_GAP, DISPLAY_CHANGE_GAP_SE, MAILER_CHANGE_GAP,
    MAILER_CHANGE_GAP_SE (share of coupon products x weeks), DID_PER_WEEK,
    DID_SE, ADJUSTED_DID_PER_WEEK, ADJUSTED_SE, SHIFT_IN_SE (adjusted minus DiD,
    over the DiD's SE) and MOVES_ESTIMATE (shift of half an SE or more).
    """
    log.info("Display and mailer check: did support of the coupon products change alike for treated and controls?")
    linked_campaigns_by_hh = episodes.groupby("HOUSEHOLD_KEY")["CAMPAIGN"].apply(set).to_dict()
    never_linked_hh = set(universal_outcomes["HOUSEHOLD_KEY"].unique()) - set(linked_campaigns_by_hh)
    windows = episodes.drop_duplicates("CAMPAIGN").set_index("CAMPAIGN")[["START_DAY", "END_DAY", "DURATION_DAYS"]]

    rows = []
    for campaign in windows.index:
        start, end, duration_days = windows.loc[campaign]
        treated, control = (r.dropna(subset=["Y_ELIGIBLE_SALES", "Y_BASELINE_ELIGIBLE_SALES"]) for r in
                            _comparison_rows(campaign, windows, episodes, universal_outcomes,
                                             linked_campaigns_by_hh, never_linked_hh))
        if len(treated) < min_households or len(control) < min_households:
            continue  # no direct estimate
        hh = pd.concat([treated.assign(TREATED=1), control.assign(TREATED=0)])
        weights = _store_weights(baskets, set(hh["HOUSEHOLD_KEY"]), start)
        first_baseline_day = start - baseline_days(universal_outcomes, campaign)
        for kind in ("DISPLAY", "MAILER"):
            during = _store_support(support, n_products, campaign, start, end, kind)
            before = _store_support(support, n_products, campaign, first_baseline_day, start - 1, kind)
            if during is None or before is None:
                hh[f"{kind}_CHANGE"] = np.nan  # the file does not cover the window
                continue
            change = _exposure(weights, during) - _exposure(weights, before)
            hh[f"{kind}_CHANGE"] = hh["HOUSEHOLD_KEY"].map(change)
        used = hh.dropna(subset=["DISPLAY_CHANGE", "MAILER_CHANGE"])
        row = {"CAMPAIGN": campaign, "N_TREATED": int(used["TREATED"].sum()),
               "N_CONTROL": int((used["TREATED"] == 0).sum()), "N_NO_STORE_HISTORY": len(hh) - len(used)}
        if min(row["N_TREATED"], row["N_CONTROL"]) < min_households:
            rows.append(row)
            continue
        is_treated = used["TREATED"] == 1
        for kind in ("DISPLAY", "MAILER"):
            t, c = used.loc[is_treated, f"{kind}_CHANGE"], used.loc[~is_treated, f"{kind}_CHANGE"]
            row[f"{kind}_CHANGE_GAP"] = t.mean() - c.mean()
            row[f"{kind}_CHANGE_GAP_SE"] = np.sqrt(t.var(ddof=1) / len(t) + c.var(ddof=1) / len(c))
        change = ((used["Y_ELIGIBLE_SALES"] - used["Y_BASELINE_ELIGIBLE_SALES"]) / (duration_days / 7.0)).to_numpy()
        beta, se = _ols_hc1(change, used[["TREATED"]].to_numpy(float))
        beta_adj, se_adj = _ols_hc1(change, used[["TREATED", "DISPLAY_CHANGE", "MAILER_CHANGE"]].to_numpy(float))
        row.update({"DID_PER_WEEK": beta[1], "DID_SE": se[1],
                    "ADJUSTED_DID_PER_WEEK": beta_adj[1], "ADJUSTED_SE": se_adj[1],
                    "SHIFT_IN_SE": (beta_adj[1] - beta[1]) / se[1]})
        rows.append(row)

    check = pd.DataFrame(rows).reindex(columns=[
        "CAMPAIGN", "N_TREATED", "N_CONTROL", "N_NO_STORE_HISTORY", "DISPLAY_CHANGE_GAP", "DISPLAY_CHANGE_GAP_SE",
        "MAILER_CHANGE_GAP", "MAILER_CHANGE_GAP_SE", "DID_PER_WEEK", "DID_SE", "ADJUSTED_DID_PER_WEEK",
        "ADJUSTED_SE", "SHIFT_IN_SE"])
    check["MOVES_ESTIMATE"] = (check["SHIFT_IN_SE"].abs() >= 0.5).astype("boolean").mask(check["SHIFT_IN_SE"].isna())
    tested = check.dropna(subset=["SHIFT_IN_SE"])
    if len(tested):
        log.info(f"Checked {len(tested)} campaigns: largest gap in exposure change "
                 f"{tested[['DISPLAY_CHANGE_GAP', 'MAILER_CHANGE_GAP']].abs().max().max():.4f}; adjusting moves the "
                 f"lift by at most {tested['SHIFT_IN_SE'].abs().max():.2f} SE; "
                 f"{int(tested['MOVES_ESTIMATE'].sum())} campaigns move by half an SE or more")
    return check


def campaign_support_rise(episodes, universal_outcomes, support, n_products, baskets, campaign_desc):
    """
    Per campaign (all of them): the share of its coupon products x weeks on display
    or in the mailer in the baseline and in the campaign weeks, averaged over the
    stores of its targeted households by their baskets before the start, and the
    rise from one to the other (SUPPORT_RISE). NaN for a campaign without
    targeted households with a basket before the start, or whose baseline or
    campaign weeks the file does not cover.
    """
    rows = []
    targeted = episodes.groupby("CAMPAIGN")["HOUSEHOLD_KEY"].apply(set)
    for _, c in campaign_desc.iterrows():
        campaign, start, end = c["CAMPAIGN"], c["START_DAY"], c["END_DAY"]
        before = baskets[(baskets["DAY"] < start) & baskets["household_key"].isin(targeted.get(campaign, set()))]
        row = {"CAMPAIGN": campaign}
        if len(before) and campaign in n_products.index:
            weights = before["STORE_ID"].value_counts(normalize=True)
            first_baseline_day = start - baseline_days(universal_outcomes, campaign)
            for name, (a, b) in (("SUPPORT_BASELINE", (first_baseline_day, start - 1)),
                                 ("SUPPORT_CAMPAIGN", (start, end))):
                share = _store_support(support, n_products, campaign, a, b, "ANY")
                if share is not None:
                    row[name] = float((weights * share.reindex(weights.index).fillna(0)).sum())
        rows.append(row)
    rise = pd.DataFrame(rows).reindex(columns=["CAMPAIGN", "SUPPORT_BASELINE", "SUPPORT_CAMPAIGN"])
    rise["SUPPORT_RISE"] = rise["SUPPORT_CAMPAIGN"] - rise["SUPPORT_BASELINE"]
    return rise
