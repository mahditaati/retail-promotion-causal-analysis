"""Spend per household and campaign before, during and after each campaign."""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from .config import Config

log = logging.getLogger(__name__)


def observed_post_days(campaign_desc, post_windows_by_campaign, last_data_day, default_post_weeks=4):
    """
    Days of each campaign's post window that fall inside the data: the planned
    post window (weeks from post_windows_by_campaign) cut at last_data_day.
    0 for a campaign that ends on the last day of data.
    """
    ends = campaign_desc.set_index("CAMPAIGN")["END_DAY"]
    return {
        camp_id: int(max(0, min(end + int(post_windows_by_campaign.get(camp_id, default_post_weeks)) * 7,
                                last_data_day) - end))
        for camp_id, end in ends.items()
    }


def pretrend_window_count(duration_days, window_weeks=Config.pre_window_weeks):
    """
    How many windows of window_weeks before the baseline the pre-trend test
    compares with it: enough to cover the campaign's own length. The DiD assumes
    the treated-control gap of the baseline holds over the campaign weeks, so the
    test checks that it held over as long a stretch before the baseline.
    """
    return max(1, int(np.ceil(duration_days / (7 * window_weeks))))


def pre_window_column(k):
    """Column of eligible spend in the k-th window before the start (k = 1 is the nearest)."""
    return f"Y_PRE_WINDOW_{k}_ELIGIBLE_SALES"


def fake_date_windows(start, end, post_days, pre_days):
    """
    The fake-date windows of a campaign: its pre, campaign and post windows
    moved back by their total length, so that the fake post window ends the day
    before the real pre window starts. Keys pre_start, start, end, post_end.
    """
    shift = (end - start + 1) + post_days + pre_days
    return {
        "pre_start": start - shift - pre_days,
        "start": start - shift,
        "end": end - shift,
        "post_end": end - shift + post_days,
    }


def build_universal_outcomes(
    cfg,
    tables,
    post_windows_by_campaign: dict | None = None,   # {CAMPAIGN: weeks}, e.g. campaign_post_windows
    baseline_weeks_by_campaign: dict | None = None,  # {CAMPAIGN: weeks}, e.g. campaign_baseline_weeks
    window_weeks: int = Config.pre_window_weeks,
    default_post_weeks: int = 4,
    exit_unseen_days: int = 28,
) -> pd.DataFrame:
    """
    Aggregates household-level transactions across pre / during / post windows
    into one row per household and campaign. "Eligible" products are the
    campaign's coupon products; the "category" is the eligible products and every
    product in their commodities (labels that are not categories, such as a
    placeholder, are left out: NON_CATEGORY_COMMODITIES); "rival" products are the
    category minus the eligible products.

    Rows: a household has a row for a campaign if it was in the panel over the
    windows the sales lift uses, from the start of the pre window (the baseline)
    to the end of the campaign. Columns of a window outside that span (the
    windows before the baseline, the post window, the fake-date windows) are NaN
    for a household not in the panel over it, so each check drops only the
    households it cannot use, and the sales lift keeps them. A household is in the panel from
    its first purchase to its last; one whose last purchase falls in the final
    exit_unseen_days of data may still be in it at the end, so it is taken to be.
    Spend a household in the panel did not have counts as zero. So the rows do not
    depend on what a household bought in these windows or after them: households
    that bought none of the campaign's products are compared too, and households
    that joined late or left the panel during the windows are not.

    Campaign window:
      Y_ELIGIBLE_SALES, Y_ELIGIBLE_UNITS : spend and units on eligible products.
                                  SALES_VALUE is what the retailer receives: net of
                                  the loyalty discount (RETAIL_DISC) and of its own
                                  match on coupons (COUPON_MATCH_DISC), but not of
                                  manufacturer coupons (COUPON_DISC), which the
                                  manufacturer pays back.
      Y_ELIGIBLE_SHELF_SALES    : the same purchases at shelf price, SALES_VALUE +
                                  |RETAIL_DISC| + |COUPON_MATCH_DISC|; the base the
                                  margin is earned on.
      Y_ELIGIBLE_RETAILER_DISC  : discounts the retailer pays itself on eligible
                                  products: |RETAIL_DISC| + |COUPON_MATCH_DISC|, plus
                                  |COUPON_DISC| on its own brand (BRAND "Private"),
                                  where no manufacturer pays the coupon back.
      Y_ELIGIBLE_MANUF_COUPON   : the other coupon discounts on eligible products,
                                  |COUPON_DISC| on other brands, which manufacturers
                                  pay back. Not a cost to the retailer; used for the
                                  profit if the retailer funded them as well.
      Y_CATEGORY_SALES          : spend on the category.
      Y_RIVAL_SALES             : spend on rival products; its change is the
                                  cannibalization (a fall) or halo (a rise).

    BASELINE_WEEKS: the campaign's baseline length (baseline_weeks_by_campaign,
    one window of window_weeks if not given), the same on every row of the campaign.

    Pre window (the BASELINE_WEEKS before the start). Baselines are converted to a
    weekly rate and scaled to the length of the window they are compared with,
    so outcome - baseline is a like-for-like change:
      Y_BASELINE_ELIGIBLE_SALES, Y_BASELINE_ELIGIBLE_UNITS,
      Y_BASELINE_ELIGIBLE_SHELF_SALES, Y_BASELINE_ELIGIBLE_RETAILER_DISC,
      Y_BASELINE_ELIGIBLE_MANUF_COUPON,
      Y_BASELINE_RIVAL_SALES    : baselines of the campaign-window outcomes above.
      Y_BASELINE_POST_CATEGORY_SALES : category spend, scaled to the post window.

    Windows of window_weeks before the start, for the pre-trend test of the sales
    lift (run_pretrend_test), the split of buyers by level (segments.py) and the
    baseline-length sensitivity, each scaled like
    the baselines (NaN for a household not in the panel from the window's start):
      Y_PRE_WINDOW_k_ELIGIBLE_SALES (pre_window_column(k); k = 1 is the nearest),
                                  for k up to what any campaign's baseline, the
                                  stretch of baseline length before it, the pre-trend
                                  windows (pretrend_window_count) after that stretch,
                                  and the longest baseline the sensitivity uses need.
      Y_EARLY_BASELINE_ELIGIBLE_SALES : eligible spend in the stretch of baseline
                                  length right before the baseline, the spend level of
                                  the level-adjusted DiD (NaN if not in the panel then).

    Post window (from post_windows_by_campaign, cut at the last day of data):
      Y_POST_CATEGORY_SALES     : category spend after the campaign. A fall
                                  against Y_BASELINE_POST_CATEGORY_SALES, beyond the
                                  controls' change, is demand pulled forward.
      Both post-window columns are NaN for households not in the panel to the end
      of the post window.

    Fake-date test of the rival and post-window DiDs: the pre, campaign and post
    windows moved back so that the fake post window ends just before the real pre
    window. Same window lengths, same scaling:
      Y_FAKE_RIVAL_SALES, Y_FAKE_BASELINE_RIVAL_SALES,
      Y_FAKE_POST_CATEGORY_SALES, Y_FAKE_BASELINE_POST_CATEGORY_SALES.
      NaN for households not in the panel over the fake windows.
    """
    log.info("Constructing universal outcome matrix across household-campaign windows...")

    campaign_desc = tables["campaign_desc"]
    coupon = tables["coupon"]
    product = tables["product"]

    coupon_dedup = coupon.drop_duplicates(subset=["CAMPAIGN", "COUPON_UPC", "PRODUCT_ID"])
    product_commodity = product.set_index("PRODUCT_ID")["COMMODITY_DESC"]
    own_brand_products = set(product.loc[product["BRAND"] == "Private", "PRODUCT_ID"])

    elig = coupon_dedup[["CAMPAIGN", "PRODUCT_ID"]].drop_duplicates()
    elig["COMMODITY_DESC"] = elig["PRODUCT_ID"].map(product_commodity)
    elig_map = elig.groupby("CAMPAIGN")["PRODUCT_ID"].apply(set).to_dict()
    elig_commodity_map = elig.groupby("CAMPAIGN")["COMMODITY_DESC"].apply(lambda s: set(s.dropna())).to_dict()

    windows = campaign_desc.set_index("CAMPAIGN")[["START_DAY", "END_DAY"]].to_dict("index")

    if post_windows_by_campaign is None:
        post_windows_by_campaign = {}
    post_days = observed_post_days(campaign_desc, post_windows_by_campaign, tables["last_data_day"],
                                   default_post_weeks)
    baseline_weeks = {c: int((baseline_weeks_by_campaign or {}).get(c, window_weeks)) for c in windows}
    pre_days = {c: 7 * baseline_weeks[c] for c in windows}
    window_days = 7 * window_weeks
    n_windows = max(
        max(2 * (baseline_weeks[c] // window_weeks)
            + pretrend_window_count(b["END_DAY"] - b["START_DAY"] + 1, window_weeks)
            for c, b in windows.items()),
        Config.max_baseline_weeks // window_weeks,
    )
    PRE_WINDOW_KEYS = [pre_window_column(k) for k in range(1, n_windows + 1)]

    fake_windows = {camp_id: fake_date_windows(b["START_DAY"], b["END_DAY"], post_days[camp_id], pre_days[camp_id])
                    for camp_id, b in windows.items()}

    outcomes = {}
    pre_window_outcomes = {}
    fake_outcomes = {}
    first_purchase_day, last_purchase_day = {}, {}
    FAKE_KEYS = ["Y_FAKE_RIVAL_SALES", "Y_FAKE_BASELINE_RIVAL_SALES",
                 "Y_FAKE_POST_CATEGORY_SALES", "Y_FAKE_BASELINE_POST_CATEGORY_SALES"]
    BASELINE_KEYS = {
        "Y_BASELINE_ELIGIBLE_SALES": "SALES_VALUE",
        "Y_BASELINE_ELIGIBLE_UNITS": "QUANTITY",
        "Y_BASELINE_ELIGIBLE_SHELF_SALES": "SHELF_VALUE",
        "Y_BASELINE_ELIGIBLE_RETAILER_DISC": "RETAILER_DISC",
        "Y_BASELINE_ELIGIBLE_MANUF_COUPON": "MANUF_COUPON",
    }
    METRIC_KEYS = [
        "Y_ELIGIBLE_SALES", "Y_ELIGIBLE_UNITS", "Y_ELIGIBLE_SHELF_SALES", "Y_ELIGIBLE_RETAILER_DISC",
        "Y_ELIGIBLE_MANUF_COUPON",
        "Y_CATEGORY_SALES",
        "Y_RIVAL_SALES", *BASELINE_KEYS, "Y_BASELINE_RIVAL_SALES",
        "Y_POST_CATEGORY_SALES", "Y_BASELINE_POST_CATEGORY_SALES",
    ]

    def _init(key):
        if key not in outcomes:
            outcomes[key] = {k: 0.0 for k in METRIC_KEYS}
        return outcomes[key]

    def _init_pre_window(key):
        if key not in pre_window_outcomes:
            pre_window_outcomes[key] = dict.fromkeys(PRE_WINDOW_KEYS, 0.0)
        return pre_window_outcomes[key]

    def _init_fake(key):
        if key not in fake_outcomes:
            fake_outcomes[key] = dict.fromkeys(FAKE_KEYS, 0.0)
        return fake_outcomes[key]

    def _add(init, camp_id, rows, key):
        for hh, val in rows.groupby("household_key")["SALES_VALUE"].sum().items():
            init((hh, camp_id))[key] += val

    for chunk in pd.read_csv(cfg.paths["transaction"], chunksize=cfg.transaction_chunksize):
        chunk.columns = [c.strip() for c in chunk.columns]
        chunk = chunk[chunk["QUANTITY"] > 0].copy()
        chunk["COMMODITY_DESC"] = chunk["PRODUCT_ID"].map(product_commodity)
        markdown = chunk["RETAIL_DISC"].abs() + chunk["COUPON_MATCH_DISC"].abs()
        is_own_brand = chunk["PRODUCT_ID"].isin(own_brand_products)
        chunk["SHELF_VALUE"] = chunk["SALES_VALUE"] + markdown
        chunk["RETAILER_DISC"] = markdown + chunk["COUPON_DISC"].abs().where(is_own_brand, 0.0)
        chunk["MANUF_COUPON"] = chunk["COUPON_DISC"].abs().where(~is_own_brand, 0.0)

        days = chunk.groupby("household_key")["DAY"].agg(["min", "max"])
        for hh, (first, last) in days.iterrows():
            first_purchase_day[hh] = min(first, first_purchase_day.get(hh, first))
            last_purchase_day[hh] = max(last, last_purchase_day.get(hh, last))

        for camp_id, bounds in windows.items():
            start, end = bounds["START_DAY"], bounds["END_DAY"]
            pre_start = start - pre_days[camp_id]
            post_end = end + post_days[camp_id]
            fake = fake_windows[camp_id]

            sub = chunk[(chunk["DAY"] >= min(start - n_windows * window_days, fake["pre_start"]))
                        & (chunk["DAY"] <= post_end)]
            if sub.empty:
                continue

            elig_skus = elig_map.get(camp_id, set())
            elig_commodities = elig_commodity_map.get(camp_id, set())
            is_elig = sub["PRODUCT_ID"].isin(elig_skus)
            in_category = is_elig | sub["COMMODITY_DESC"].isin(elig_commodities)
            is_rival = in_category & ~is_elig

            # --- Windows before the start, for the pre-trend test and the level ---
            window_no = (start - 1 - sub["DAY"]) // window_days + 1
            for k, key in enumerate(PRE_WINDOW_KEYS, start=1):
                _add(_init_pre_window, camp_id, sub[(window_no == k) & is_elig], key)

            # --- Pre-campaign window (totals here, rescaled after the loop) ---
            in_pre = (sub["DAY"] >= pre_start) & (sub["DAY"] < start)
            pre_sums = sub[in_pre & is_elig].groupby("household_key")[list(BASELINE_KEYS.values())].sum()
            for hh, row in pre_sums.iterrows():
                m = _init((hh, camp_id))
                for key, col in BASELINE_KEYS.items():
                    m[key] += row[col]
            _add(_init, camp_id, sub[in_pre & is_rival], "Y_BASELINE_RIVAL_SALES")
            _add(_init, camp_id, sub[in_pre & in_category], "Y_BASELINE_POST_CATEGORY_SALES")

            # --- Campaign window (during) ---
            in_during = (sub["DAY"] >= start) & (sub["DAY"] <= end)
            for hh, g in sub[in_during & is_elig].groupby("household_key"):
                m = _init((hh, camp_id))
                m["Y_ELIGIBLE_SALES"] += g["SALES_VALUE"].sum()
                m["Y_ELIGIBLE_UNITS"] += g["QUANTITY"].sum()
                m["Y_ELIGIBLE_SHELF_SALES"] += g["SHELF_VALUE"].sum()
                m["Y_ELIGIBLE_RETAILER_DISC"] += g["RETAILER_DISC"].sum()
                m["Y_ELIGIBLE_MANUF_COUPON"] += g["MANUF_COUPON"].sum()
            for key, mask in (("Y_CATEGORY_SALES", in_category), ("Y_RIVAL_SALES", is_rival)):
                for hh, g in sub[in_during & mask].groupby("household_key"):
                    _init((hh, camp_id))[key] += g["SALES_VALUE"].sum()

            # --- Post-campaign window ---
            in_post = (sub["DAY"] > end) & (sub["DAY"] <= post_end)
            _add(_init, camp_id, sub[in_post & in_category], "Y_POST_CATEGORY_SALES")

            # --- Fake-date windows ---
            in_fake_pre = (sub["DAY"] >= fake["pre_start"]) & (sub["DAY"] < fake["start"])
            in_fake_during = (sub["DAY"] >= fake["start"]) & (sub["DAY"] <= fake["end"])
            in_fake_post = (sub["DAY"] > fake["end"]) & (sub["DAY"] <= fake["post_end"])
            _add(_init_fake, camp_id, sub[in_fake_pre & is_rival], "Y_FAKE_BASELINE_RIVAL_SALES")
            _add(_init_fake, camp_id, sub[in_fake_during & is_rival], "Y_FAKE_RIVAL_SALES")
            _add(_init_fake, camp_id, sub[in_fake_pre & in_category], "Y_FAKE_BASELINE_POST_CATEGORY_SALES")
            _add(_init_fake, camp_id, sub[in_fake_post & in_category], "Y_FAKE_POST_CATEGORY_SALES")

    # In the panel from the first purchase to the last. 95% of the gaps between a
    # household's shopping days are 22 days or less, so one that shopped in the
    # last exit_unseen_days of data may still be in it: its exit is not observed.
    last_data_day = tables["last_data_day"]
    panel_end = {hh: np.inf if last >= last_data_day - exit_unseen_days else last
                 for hh, last in last_purchase_day.items()}

    def _in_panel(hh, first_day, last_day):
        return first_purchase_day[hh] <= first_day and panel_end[hh] >= last_day

    # Pre-window totals -> weekly rate -> length of the window they are compared with.
    campaign_weeks = {c: (b["END_DAY"] - b["START_DAY"] + 1) / 7 for c, b in windows.items()}
    to_campaign_scale = [*BASELINE_KEYS, "Y_BASELINE_RIVAL_SALES"]
    POST_KEYS = ["Y_POST_CATEGORY_SALES", "Y_BASELINE_POST_CATEGORY_SALES"]
    records = []
    for camp_id, b in windows.items():
        pre_start = b["START_DAY"] - pre_days[camp_id]
        post_end = b["END_DAY"] + post_days[camp_id]
        post_weeks = post_days[camp_id] / 7
        n_baseline = baseline_weeks[camp_id] // window_weeks
        fake = fake_windows[camp_id]
        for hh in sorted(first_purchase_day):
            if not _in_panel(hh, pre_start, b["END_DAY"]):
                continue
            metrics = {"BASELINE_WEEKS": baseline_weeks[camp_id]}
            metrics.update(outcomes.get((hh, camp_id), dict.fromkeys(METRIC_KEYS, 0.0)))
            for key in to_campaign_scale:
                metrics[key] *= campaign_weeks[camp_id] / baseline_weeks[camp_id]
            metrics["Y_BASELINE_POST_CATEGORY_SALES"] *= post_weeks / baseline_weeks[camp_id]
            pre_window = pre_window_outcomes.get((hh, camp_id), dict.fromkeys(PRE_WINDOW_KEYS, 0.0))
            for k, key in enumerate(PRE_WINDOW_KEYS, start=1):
                in_panel = _in_panel(hh, b["START_DAY"] - k * window_days, b["END_DAY"])
                metrics[key] = pre_window[key] * campaign_weeks[camp_id] / window_weeks if in_panel else np.nan
            metrics["Y_EARLY_BASELINE_ELIGIBLE_SALES"] = np.mean(
                [metrics[key] for key in PRE_WINDOW_KEYS[n_baseline:2 * n_baseline]])
            if not _in_panel(hh, pre_start, post_end):
                metrics.update(dict.fromkeys(POST_KEYS, np.nan))

            if _in_panel(hh, fake["pre_start"], fake["post_end"]):
                fake_metrics = dict(fake_outcomes.get((hh, camp_id), dict.fromkeys(FAKE_KEYS, 0.0)))
                fake_metrics["Y_FAKE_BASELINE_RIVAL_SALES"] *= campaign_weeks[camp_id] / baseline_weeks[camp_id]
                fake_metrics["Y_FAKE_BASELINE_POST_CATEGORY_SALES"] *= post_weeks / baseline_weeks[camp_id]
                metrics.update(fake_metrics)
            else:
                metrics.update(dict.fromkeys(FAKE_KEYS, np.nan))
            records.append({"household_key": hh, "CAMPAIGN": camp_id, **metrics})

    df_outcomes = pd.DataFrame(records)
    log.info(f"Universal outcomes table created with {len(df_outcomes):,} household-campaign records.")
    return df_outcomes
