"""Coupon depth, break-even share, the rest-of-category and post-window checks,
and profit per campaign."""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from .did import baseline_days, comparison_rows, comparison_setup, pool_campaign_effects, run_campaign_did
from .outcomes import fake_date_windows

log = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# Discount depth of each campaign's coupons and break-even kappa*
# --------------------------------------------------------------------------- #
# The regular (shelf) price does not have to be recovered from price history:
# the transaction file records every discount, so shelf price = SALES_VALUE +
# |RETAIL_DISC| + |COUPON_MATCH_DISC| on each purchase.

def margin_on_shelf(gross_margin, retailer_price_share):
    """
    Gross margin as a share of the shelf price. The assumed gross margin m is a
    share of what the retailer takes in on a product, on average over all its
    sales; retailer_price_share is that average take as a share of the shelf
    price. A unit costs the same whatever discount it is sold at, so its cost is
    (1 - m) * retailer_price_share * shelf price, and the margin is
    1 - (1 - m) * retailer_price_share of the shelf price.
    """
    return 1 - (1 - gross_margin) * retailer_price_share


def add_profit_outcomes(universal_outcomes, margin_on_shelf_by_campaign):
    """
    The retailer's profit on each household's purchases of the coupon products:
    the margin at shelf price minus the discounts the retailer pays, in the
    campaign window (Y_RETAILER_PROFIT) and the baseline
    (Y_BASELINE_RETAILER_PROFIT). Its DiD is the campaign's profit.
    margin_on_shelf_by_campaign maps CAMPAIGN to margin_on_shelf(...).
    """
    margin = universal_outcomes["CAMPAIGN"].map(margin_on_shelf_by_campaign)
    return universal_outcomes.assign(
        Y_RETAILER_PROFIT=margin * universal_outcomes["Y_ELIGIBLE_SHELF_SALES"]
        - universal_outcomes["Y_ELIGIBLE_RETAILER_DISC"],
        Y_BASELINE_RETAILER_PROFIT=margin * universal_outcomes["Y_BASELINE_ELIGIBLE_SHELF_SALES"]
        - universal_outcomes["Y_BASELINE_ELIGIBLE_RETAILER_DISC"],
    )


def compute_campaign_margin_economics(
    cfg, campaign_desc: pd.DataFrame, coupon: pd.DataFrame, coupon_redempt: pd.DataFrame,
    product: pd.DataFrame, standard_gross_margin: float = 0.30
) -> pd.DataFrame:
    """
    Per campaign: the depth of the campaign's own coupons, the part of it the
    retailer pays, and the break-even share of extra purchases.

    Discount depth is measured only on units bought with this campaign's coupons:
    transaction rows of a household that redeemed one of the campaign's coupons
    that day, on a product the coupon covers, with a coupon discount. Averaging
    the discount over every eligible unit sold would dilute it with the many
    units bought without the coupon.

      DISCOUNT_DEPTH_D   : coupon discount the customer gets (COUPON_DISC +
                           COUPON_MATCH_DISC) per unit
      DISCOUNT_DEPTH_PCT : that discount as a share of the shelf price, where
                           shelf price = SALES_VALUE + |RETAIL_DISC| + |COUPON_MATCH_DISC|
      RETAILER_DEPTH_PCT : the part of it the retailer pays (its match, and the
                           whole coupon on its own brand) as a share of the shelf
                           price; manufacturers pay back the rest
      LOYALTY_DEPTH_PCT  : loyalty discount (RETAIL_DISC) on the same units, as a
                           share of the shelf price
      RETAILER_PRICE_SHARE : what the retailer takes in on the campaign's products
                           (shelf price minus the discounts it pays itself), as a
                           share of the shelf price, over all their sales in the data
      MARGIN_ON_SHELF    : margin_on_shelf(gross margin, RETAILER_PRICE_SHARE)
      BREAK_EVEN_KAPPA_STAR = RETAILER_DEPTH_PCT / (MARGIN_ON_SHELF - LOYALTY_DEPTH_PCT):
                           the share of coupon units that must be extra purchases
                           for their margin to cover the retailer's discount on all
                           coupon units. Infinite when the loyalty discount leaves
                           no margin on an extra unit.
    """
    log.info("Computing campaign discount depths (redeemed coupons) and break-even thresholds...")
    coupon_dedup = coupon.drop_duplicates(subset=["CAMPAIGN", "COUPON_UPC", "PRODUCT_ID"])
    eligible = coupon_dedup[["CAMPAIGN", "PRODUCT_ID"]].drop_duplicates()
    own_brand_products = set(product.loc[product["BRAND"] == "Private", "PRODUCT_ID"])
    elig_map = eligible.groupby("CAMPAIGN")["PRODUCT_ID"].apply(set).to_dict()

    # (household, day, product) -> campaign, for every product covered by a redeemed coupon
    redeemed = coupon_redempt.merge(coupon_dedup, on=["COUPON_UPC", "CAMPAIGN"])[
        ["HOUSEHOLD_KEY", "DAY", "PRODUCT_ID", "CAMPAIGN"]
    ].drop_duplicates()

    coupon_units = []
    price_share_parts = []
    for chunk in pd.read_csv(cfg.paths["transaction"], chunksize=cfg.transaction_chunksize):
        chunk.columns = [c.strip().upper() for c in chunk.columns]
        chunk = chunk[chunk["QUANTITY"] > 0]

        if "COUPON_DISC" not in chunk.columns or "RETAIL_DISC" not in chunk.columns:
            raise KeyError(
                "transaction_data.csv is missing COUPON_DISC/RETAIL_DISC -- "
                "check the actual column names/case in your file before running this."
            )

        # discount columns are stored as negative dollar amounts
        chunk["COUPON_DISC_ABS"] = chunk["COUPON_DISC"].abs()
        chunk["RETAIL_DISC_ABS"] = chunk["RETAIL_DISC"].abs()
        chunk["MATCH_DISC_ABS"] = chunk["COUPON_MATCH_DISC"].abs()
        chunk["SHELF_VALUE"] = chunk["SALES_VALUE"] + chunk["RETAIL_DISC_ABS"] + chunk["MATCH_DISC_ABS"]
        chunk["RETAILER_DISC"] = (chunk["RETAIL_DISC_ABS"] + chunk["MATCH_DISC_ABS"]
                                  + chunk["COUPON_DISC_ABS"].where(chunk["PRODUCT_ID"].isin(own_brand_products), 0.0))
        for campaign, skus in elig_map.items():
            rows = chunk[chunk["PRODUCT_ID"].isin(skus)]
            price_share_parts.append({"CAMPAIGN": campaign, "SHELF_VALUE": rows["SHELF_VALUE"].sum(),
                                      "RETAILER_DISC": rows["RETAILER_DISC"].sum()})

        with_coupon = chunk[chunk["COUPON_DISC"] < 0].merge(
            redeemed, on=["HOUSEHOLD_KEY", "DAY", "PRODUCT_ID"]
        )
        if not with_coupon.empty:
            coupon_units.append(pd.DataFrame({
                "CAMPAIGN": with_coupon["CAMPAIGN"],
                "UNITS": with_coupon["QUANTITY"],
                "DISCOUNT": with_coupon["COUPON_DISC_ABS"] + with_coupon["MATCH_DISC_ABS"],
                "RETAILER_DISCOUNT": with_coupon["MATCH_DISC_ABS"] + with_coupon["COUPON_DISC_ABS"].where(
                    with_coupon["PRODUCT_ID"].isin(own_brand_products), 0.0),
                "LOYALTY_DISCOUNT": with_coupon["RETAIL_DISC_ABS"],
                "SHELF_VALUE": with_coupon["SHELF_VALUE"],
            }))

    depth_columns = ["CAMPAIGN", "UNITS", "DISCOUNT", "RETAILER_DISCOUNT", "LOYALTY_DISCOUNT", "SHELF_VALUE"]
    depth = pd.concat([pd.DataFrame(columns=depth_columns), *coupon_units], ignore_index=True)
    depth = depth.astype({c: float for c in depth_columns[1:]}).groupby("CAMPAIGN").sum()
    depth["DISCOUNT_DEPTH_D"] = depth["DISCOUNT"] / depth["UNITS"]
    depth["DISCOUNT_DEPTH_PCT"] = depth["DISCOUNT"] / depth["SHELF_VALUE"]
    depth["RETAILER_DEPTH_PCT"] = depth["RETAILER_DISCOUNT"] / depth["SHELF_VALUE"]
    depth["LOYALTY_DEPTH_PCT"] = depth["LOYALTY_DISCOUNT"] / depth["SHELF_VALUE"]
    depth = depth.rename(columns={"UNITS": "N_COUPON_UNITS"}).reset_index()

    shares = pd.DataFrame(price_share_parts).groupby("CAMPAIGN").sum()
    shares["RETAILER_PRICE_SHARE"] = 1 - shares["RETAILER_DISC"] / shares["SHELF_VALUE"]

    econ = campaign_desc[["CAMPAIGN", "DESCRIPTION"]].merge(
        depth[["CAMPAIGN", "N_COUPON_UNITS", "DISCOUNT_DEPTH_D", "DISCOUNT_DEPTH_PCT",
               "RETAILER_DEPTH_PCT", "LOYALTY_DEPTH_PCT"]],
        on="CAMPAIGN", how="left",
    )
    econ = econ.merge(shares["RETAILER_PRICE_SHARE"].reset_index(), on="CAMPAIGN", how="left")
    econ["GROSS_MARGIN_M"] = standard_gross_margin
    econ["MARGIN_ON_SHELF"] = margin_on_shelf(econ["GROSS_MARGIN_M"], econ["RETAILER_PRICE_SHARE"])
    margin_left = econ["MARGIN_ON_SHELF"] - econ["LOYALTY_DEPTH_PCT"]
    econ["BREAK_EVEN_KAPPA_STAR"] = (
        (econ["RETAILER_DEPTH_PCT"] / margin_left).where(margin_left > 0, np.inf).mask(margin_left.isna())
    )
    econ["UNPROFITABLE_BY_DESIGN"] = econ["BREAK_EVEN_KAPPA_STAR"] >= 1.0

    log.info(f"Margin economics: {econ['UNPROFITABLE_BY_DESIGN'].sum()}/{len(econ)} campaigns "
             f"unprofitable by design; depth measured on {int(econ['N_COUPON_UNITS'].sum())} coupon units.")
    return econ


# --------------------------------------------------------------------------- #
# Incremental ROI: the retailer's margin on the lift minus the discounts it pays
# --------------------------------------------------------------------------- #
# Profit is the retailer's. The return is the margin on the change in spend on
# the campaign's products valued at shelf price; the assumed gross margin m is
# converted to a share of the shelf price by margin_on_shelf, because a unit
# costs the same whatever discount it sells at. The cost is the change in the
# discounts the retailer pays itself on those products: the loyalty discount,
# its match on coupons and coupons on its own brand. Both are DiDs against
# controls, so the discount on every unit sold counts, not only on the extra
# units. Manufacturer coupons are not a cost: the manufacturer pays them back,
# and SALES_VALUE already includes that payment. Fixed campaign costs are not in
# the data. The units lift is reported for information.
#
# Two category terms are measured but not added to profit:
#   - the change in spend on the rest of the category (rival products, same
#     commodities, no coupon) during the campaign, a DiD with its own pre-window
#     baseline: a fall would be cannibalization, a rise a halo;
#   - the change in category spend after the campaign (pull-forward).
# Treated households spend more on the category than controls (1.5 to 3 times
# as much in the largest campaigns), so these terms are exposed to drift between
# heavy and light shoppers. run_fake_date_checks reruns both at fake dates
# before the campaign, when nothing ran. Pooled over campaigns, the rival change
# at fake dates is at least as large as the real one, and the post window finds
# larger "dips" at fake dates than after the real campaigns, so neither separates
# a campaign effect from that drift. Both are reported with their fake-date results.
# The sales lift has its own pre-trend test (add_reliability_checks); PASSES_PRETREND and
# LIFT_DETECTED come from there.

def run_fake_date_checks(episodes, universal_outcomes, post_days_by_campaign):
    """
    For each campaign with a direct estimate, the rival and post-window DiDs
    rerun at fake dates: every window moved back so that the fake post window
    ends before the real pre window, with the same lengths and scaling
    (fake_date_windows), on the households in the panel over the fake windows.
    The post-window DiD itself uses the households in the panel to the end of the
    post window. Nothing was launched at the fake dates, so a fake-date estimate
    beyond 1.96 standard errors means treated and control households drift apart
    on the category over this horizon.

    Each DiD keeps the households with no other campaign of their own in the
    windows it compares (comparison_rows): the real rival DiD the sales lift's
    span, the post-window DiD that span and the post window, and a fake-date DiD
    also the fake windows, so that nothing ran for its households at the fake
    dates. A DiD with fewer than 10 such households on either side is not
    computed (NaN), and neither is its fake-date check.

    Columns (per week of the window concerned, not shrunk):
      RIVAL_CHANGE_PER_WEEK (negative = cannibalization, positive = halo),
      RIVAL_SE_PER_WEEK: the rival DiD at the real dates, for its size
      RIVAL_FAKE_DATE_CHANGE_PER_WEEK, RIVAL_FAKE_DATE_SE, RIVAL_PASSES_FAKE_DATE,
      RIVAL_FAKE_DATE_N_TREATED
      POST_WEEKS, POST_CATEGORY_CHANGE_PER_POST_WEEK (negative = pull-forward),
      POST_SE_PER_POST_WEEK, POST_N_TREATED, POST_FAKE_DATE_CHANGE_PER_POST_WEEK,
      POST_FAKE_DATE_SE, POST_PASSES_FAKE_DATE, POST_FAKE_DATE_N_TREATED
      (NaN without a post window)
    The N_TREATED columns count the treated households each DiD used.
    """
    windows, linked_campaigns_by_hh, never_linked_hh = comparison_setup(episodes, universal_outcomes)

    def _did(campaign, days_before_start, days_after_end, outcome_col, baseline_col, weeks):
        treated_rows, control_rows = comparison_rows(
            campaign, windows, episodes, universal_outcomes, linked_campaigns_by_hh, never_linked_hh,
            days_before_start, days_after_end,
        )
        change_treated = (treated_rows[outcome_col] - treated_rows[baseline_col]).dropna().to_numpy()
        change_control = (control_rows[outcome_col] - control_rows[baseline_col]).dropna().to_numpy()
        if weeks == 0 or len(change_treated) < 10 or len(change_control) < 10:
            return np.nan, np.nan, len(change_treated)
        estimate = (change_treated.mean() - change_control.mean()) / weeks
        se = np.sqrt(change_treated.var(ddof=1) / len(change_treated)
                     + change_control.var(ddof=1) / len(change_control)) / weeks
        return estimate, se, len(change_treated)

    rows = []
    for campaign in windows.index:
        treated_rows, control_rows = comparison_rows(
            campaign, windows, episodes, universal_outcomes, linked_campaigns_by_hh, never_linked_hh
        )
        if len(treated_rows) < 10 or len(control_rows) < 10:
            continue
        start, end = (int(d) for d in windows.loc[campaign, ["START_DAY", "END_DAY"]])
        duration_weeks = windows.loc[campaign, "DURATION_DAYS"] / 7.0
        post_days = post_days_by_campaign.get(campaign, 0)
        post_weeks = post_days / 7
        pre_days = baseline_days(universal_outcomes, campaign)
        fake_days_before_start = start - fake_date_windows(start, end, post_days, pre_days)["pre_start"]
        rival, rival_se, _ = _did(campaign, pre_days, 0,
                                  "Y_RIVAL_SALES", "Y_BASELINE_RIVAL_SALES", duration_weeks)
        rival_fake, rival_fake_se, rival_fake_n = _did(campaign, fake_days_before_start, 0,
                                                       "Y_FAKE_RIVAL_SALES", "Y_FAKE_BASELINE_RIVAL_SALES",
                                                       duration_weeks)
        post, post_se, post_n = _did(campaign, pre_days, post_days,
                                     "Y_POST_CATEGORY_SALES", "Y_BASELINE_POST_CATEGORY_SALES", post_weeks)
        post_fake, post_fake_se, post_fake_n = _did(campaign, fake_days_before_start, post_days,
                                                    "Y_FAKE_POST_CATEGORY_SALES",
                                                    "Y_FAKE_BASELINE_POST_CATEGORY_SALES", post_weeks)
        rows.append({
            "CAMPAIGN": campaign,
            "RIVAL_CHANGE_PER_WEEK": rival,
            "RIVAL_SE_PER_WEEK": rival_se,
            "RIVAL_FAKE_DATE_CHANGE_PER_WEEK": rival_fake,
            "RIVAL_FAKE_DATE_SE": rival_fake_se,
            "RIVAL_FAKE_DATE_N_TREATED": rival_fake_n,
            "POST_WEEKS": post_weeks,
            "POST_CATEGORY_CHANGE_PER_POST_WEEK": post,
            "POST_SE_PER_POST_WEEK": post_se,
            "POST_N_TREATED": post_n,
            "POST_FAKE_DATE_CHANGE_PER_POST_WEEK": post_fake,
            "POST_FAKE_DATE_SE": post_fake_se,
            "POST_FAKE_DATE_N_TREATED": post_fake_n,
        })

    out = pd.DataFrame(rows)
    weight = 1 / out["RIVAL_SE_PER_WEEK"] ** 2
    pooled = (weight * out["RIVAL_CHANGE_PER_WEEK"]).sum() / weight.sum()
    pooled_se = np.sqrt(1 / weight.sum())
    log.info(f"Rival DiD at the real dates, pooled over campaigns: {pooled:.2f} per week "
             f"(SE {pooled_se:.2f}); beyond 1.96 SE in "
             f"{int((out['RIVAL_CHANGE_PER_WEEK'].abs() > 1.96 * out['RIVAL_SE_PER_WEEK']).sum())}/{len(out)} campaigns.")
    for term, estimate_col in (("RIVAL", "RIVAL_FAKE_DATE_CHANGE_PER_WEEK"),
                               ("POST", "POST_FAKE_DATE_CHANGE_PER_POST_WEEK")):
        estimate = out[estimate_col]
        passes = (estimate.abs() <= 1.96 * out[f"{term}_FAKE_DATE_SE"]).astype("boolean").mask(estimate.isna())
        out[f"{term}_PASSES_FAKE_DATE"] = passes
        n_tested = int(passes.notna().sum())
        log.info(f"{term.capitalize()} DiD at fake dates beyond 1.96 SE: {int((~passes).sum())}/{n_tested} "
                 f"tested campaigns (about {0.05 * n_tested:.1f} expected by chance).")
        weight = 1 / out[f"{term}_FAKE_DATE_SE"] ** 2
        pooled = (weight * estimate).sum() / weight.sum()
        pooled_se = np.sqrt(1 / weight.sum())
        log.info(f"{term.capitalize()} DiD at fake dates, pooled over campaigns: {pooled:.2f} per week "
                 f"(SE {pooled_se:.2f}, z {pooled / pooled_se:.1f}).")
    return out


def build_incremental_roi_table(
    episodes,
    universal_outcomes,
    pooled_results,          # from Y_ELIGIBLE_SALES DiD (already computed)
    margin_econ,             # from compute_campaign_margin_economics
    fake_date_checks,        # from run_fake_date_checks
    margin_scenarios=(0.20, 0.30, 0.40),
):
    """
    Combines the lift with the campaign's discount cost:

        INCREMENTAL_PROFIT_PER_WEEK = shelf_sales_lift*margin_on_shelf(m) - discount_cost

    where shelf_sales_lift (spend on eligible products at shelf price) and
    discount_cost (discounts the retailer pays on them) are per-household-week
    DiD estimates on the campaign's own households, not shrunk: the same
    estimates as bootstrap_roi_intervals, so the m = 0.30 column equals
    PROFIT_PER_WEEK_POINT there. m is the gross margin scenario, a share of
    what the retailer takes in on the products (margin_on_shelf).
    SALES_LIFT_PER_WEEK is the shrunk lift in what the retailer receives
    (pooled_results), the number campaigns are ranked on. The
    change in spend on the rest of the category (RIVAL_SALES_CHANGE_PER_WEEK,
    < 0 cannibalization, > 0 halo), the post-window change and their fake-date
    checks are merged in for reading; they are not part of profit.

    margin_scenarios sweeps 0.20/0.30/0.40 because m is an assumption (no real
    margin data exists) and a single value would overstate confidence.
    """
    log.info("DiD on Y_ELIGIBLE_UNITS for incremental units lift...")
    did_units = run_campaign_did(
        episodes, universal_outcomes, outcome_col="Y_ELIGIBLE_UNITS",
        baseline_col="Y_BASELINE_ELIGIBLE_UNITS",
    )
    pooled_units = pool_campaign_effects(did_units, episodes)
    log.info("DiD on Y_ELIGIBLE_SHELF_SALES for the lift at shelf price...")
    did_shelf = run_campaign_did(
        episodes, universal_outcomes, outcome_col="Y_ELIGIBLE_SHELF_SALES",
        baseline_col="Y_BASELINE_ELIGIBLE_SHELF_SALES",
    )
    log.info("DiD on Y_ELIGIBLE_RETAILER_DISC for the discount cost...")
    did_cost = run_campaign_did(
        episodes, universal_outcomes, outcome_col="Y_ELIGIBLE_RETAILER_DISC",
        baseline_col="Y_BASELINE_ELIGIBLE_RETAILER_DISC",
    )
    log.info("DiD on Y_RIVAL_SALES for cannibalization or halo...")
    did_rival = run_campaign_did(
        episodes, universal_outcomes, outcome_col="Y_RIVAL_SALES",
        baseline_col="Y_BASELINE_RIVAL_SALES",
    )
    pooled_rival = pool_campaign_effects(did_rival, episodes)

    roi = pooled_results[["CAMPAIGN", "SHRUNK_ESTIMATE_PER_WEEK", "PLACEBO_P_VALUE", "LIFT_DETECTED",
                           "PRETREND_P_VALUE", "PASSES_PRETREND",
                           "N_TREATED", "N_CONTROL", "IS_DIRECT_ESTIMATE"]].copy()
    roi = roi.rename(columns={"SHRUNK_ESTIMATE_PER_WEEK": "SALES_LIFT_PER_WEEK"})

    roi = roi.merge(
        pooled_units[["CAMPAIGN", "SHRUNK_ESTIMATE_PER_WEEK"]].rename(
            columns={"SHRUNK_ESTIMATE_PER_WEEK": "UNITS_LIFT_PER_WEEK"}
        ),
        on="CAMPAIGN", how="left",
    )
    roi = roi.merge(
        did_shelf[["CAMPAIGN", "DID_ESTIMATE_PER_WEEK"]].rename(
            columns={"DID_ESTIMATE_PER_WEEK": "SHELF_SALES_LIFT_PER_WEEK"}
        ),
        on="CAMPAIGN", how="left",
    )
    roi = roi.merge(
        did_cost[["CAMPAIGN", "DID_ESTIMATE_PER_WEEK"]].rename(
            columns={"DID_ESTIMATE_PER_WEEK": "DISCOUNT_COST_PER_WEEK"}
        ),
        on="CAMPAIGN", how="left",
    )
    roi = roi.merge(
        pooled_rival[["CAMPAIGN", "SHRUNK_ESTIMATE_PER_WEEK"]].rename(
            columns={"SHRUNK_ESTIMATE_PER_WEEK": "RIVAL_SALES_CHANGE_PER_WEEK"}
        ),
        on="CAMPAIGN", how="left",
    )
    roi = roi.merge(
        fake_date_checks[["CAMPAIGN", "RIVAL_PASSES_FAKE_DATE", "POST_WEEKS",
                          "POST_CATEGORY_CHANGE_PER_POST_WEEK", "POST_PASSES_FAKE_DATE"]],
        on="CAMPAIGN", how="left",
    )
    roi = roi.merge(
        margin_econ[["CAMPAIGN", "DESCRIPTION", "DISCOUNT_DEPTH_D",
                     "DISCOUNT_DEPTH_PCT", "RETAILER_DEPTH_PCT", "RETAILER_PRICE_SHARE",
                     "BREAK_EVEN_KAPPA_STAR", "UNPROFITABLE_BY_DESIGN"]],
        on="CAMPAIGN", how="left",
    )

    for m in margin_scenarios:
        roi[f"INCREMENTAL_PROFIT_PER_WEEK_m{int(m*100)}"] = (
            roi["SHELF_SALES_LIFT_PER_WEEK"] * margin_on_shelf(m, roi["RETAILER_PRICE_SHARE"])
            - roi["DISCOUNT_COST_PER_WEEK"]
        )

    n_failed = int((~roi["PASSES_PRETREND"]).sum())
    n_tested = int(roi["PASSES_PRETREND"].notna().sum())
    log.warning(f"{n_failed}/{n_tested} tested campaigns fail the pre-trend test -- their figures "
                f"below (sales lift, units lift, AND profit) are not reliable, whatever their sign.")
    mid_margin = margin_scenarios[len(margin_scenarios) // 2]
    sort_col = f"INCREMENTAL_PROFIT_PER_WEEK_m{int(mid_margin*100)}"
    return roi.sort_values(sort_col, ascending=False)
