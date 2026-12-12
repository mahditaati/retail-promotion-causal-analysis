# Results

All numbers below come from one run of `notebooks/promotion_analysis.ipynb` and the
tables it writes to `pipeline_output/`. Money is in dollars of what the retailer
receives (`SALES_VALUE`). "Per household-week" means per targeted household that was
measured, per week of the campaign. Gross margin is not in the data. It is assumed to
be 30% of what the retailer takes in on a product.

## Summary

- **13 of 30 campaigns can be estimated.** The other 17 have fewer than 10
  clean treated households. Most of their targeted households had another campaign in
  the baseline weeks or during, and those households cannot be used.
- **One campaign shows a lift and a profit beyond chance: campaign 19.** Its profit is
  0.58 $ per household-week (95% CI
  0.13 to 1.20). Lift and profit both hold after a Holm
  correction over 13 campaigns (p 0.013 and 0.013),
  and the lift holds with a baseline of 4, 8 or 12 weeks. Verdict: confirmed profit. But it
  rests on 13 households: 6 of them bought the coupon products during the
  campaign, 3 in its 8-week baseline, and 1 redeemed a coupon.
  A result on so few buyers needs a randomized re-test before it is rolled out.
- **No campaign shows a loss beyond chance.** 10 campaigns show no lift that the
  placebo test can tell from noise. Campaign 4's lift is beyond noise before the Holm
  correction, but its profit interval includes 0. Campaign 13 fails the pre-trend test.
- **The rest of the category.** Pooled over the 13 campaigns, spend on the other
  products in the coupon products' categories changed by −0.08 (SE 0.20) $ per
  household-week. One campaign, 7, shows a fall beyond noise, on 14 households who were
  heavy buyers of the category before it; controls who bought as much fell too.
- **Pooled over the 10 campaigns that pass the pre-trend test**, the lift is
  0.119 (SE 0.054) and the profit is
  0.034 (95% CI −0.004 to 0.072)
  $ per household-week: close to zero.
- **The three largest campaigns** (8, 13, 18) have profit totals of −1,074,
  −1,055 and −459 $ over the households
  measured. All three intervals include zero.
- **No kind of campaign does better than another.** Type, coupon depth, department,
  duration and the rise in display and mailer support do not separate the campaigns once
  the five tests are taken into account. Neither do lighter and heavier buyers of a
  campaign's products.
- **Display and mailer support does not explain the lifts.** Its change from the
  baseline differed between targeted and control households by at most 0.48
  percentage points; adjusting for it moves each lift by at most 0.10 SE.
- **Next step:** re-test campaign 19's mechanic with a randomized holdout. Stop running
  overlapping campaigns on the same households, so that campaigns can be measured.

## Campaigns with an estimate

| Campaign | Type | Households measured of targeted | Of them redeemed a coupon | Baseline weeks | Campaign weeks | Sales lift, shrunk | Sales lift, own DiD (95% CI) | Sales lift total $ (95% CI) | Profit $/household-week (95% CI) | Profit total $ (95% CI) | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 19 | TypeB | 13 of 130 | 1 | 8 | 4.7 | 0.18 | 2.00 (0.36 to 3.65) | 123 (22 to 224) | 0.58 (0.13 to 1.20) | 35 (8 to 74) | confirmed profit |
| 29 | TypeB | 77 of 118 | 7 | 8 | 7.7 | 0.18 | 0.24 (−0.08 to 0.56) | 142 (−46 to 330) | 0.10 (−0.00 to 0.23) | 60 (−3 to 135) | no detectable lift |
| 4 | TypeB | 32 of 81 | 3 | 12 | 4.7 | 0.19 | 0.22 (0.03 to 0.41) | 33 (4 to 62) | 0.07 (−0.00 to 0.14) | 10 (−0 to 21) | inconclusive |
| 2 | TypeB | 12 of 48 | 0 | 12 | 4.7 | 0.12 | 0.12 (−0.31 to 0.55) | 7 (−18 to 31) | 0.07 (−0.06 to 0.23) | 4 (−3 to 13) | no detectable lift |
| 26 | TypeA | 310 of 332 | 28 | 4 | 5.9 | 0.18 | 0.33 (−0.05 to 0.71) | 597 (−98 to 1,292) | 0.06 (−0.07 to 0.19) | 104 (−135 to 343) | no detectable lift |
| 30 | TypeA | 260 of 361 | 27 | 8 | 6.7 | 0.13 | 0.13 (−0.19 to 0.44) | 224 (−328 to 776) | 0.05 (−0.05 to 0.15) | 89 (−93 to 267) | no detectable lift |
| 22 | TypeB | 18 of 276 | 2 | 8 | 4.7 | 0.16 | 0.39 (−0.31 to 1.10) | 33 (−26 to 93) | 0.04 (−0.07 to 0.16) | 4 (−6 to 14) | no detectable lift |
| 5 | TypeB | 66 of 166 | 1 | 8 | 5.0 | 0.12 | 0.13 (−0.29 to 0.56) | 44 (−97 to 184) | 0.03 (−0.11 to 0.16) | 11 (−38 to 53) | no detectable lift |
| 7 | TypeB | 14 of 198 | 0 | 12 | 5.0 | 0.02 | −0.03 (−0.24 to 0.19) | −2 (−17 to 13) | −0.01 (−0.08 to 0.08) | −1 (−6 to 5) | no detectable lift |
| 18 | TypeA | 489 of 1,133 | 69 | 4 | 8.0 | 0.13 | −0.18 (−1.49 to 1.13) | −695 (−5,816 to 4,426) | −0.12 (−0.55 to 0.28) | −459 (−2,155 to 1,105) | no detectable lift |
| 9 | TypeB | 32 of 176 | 2 | 8 | 4.7 | −0.03 | −0.32 (−0.76 to 0.12) | −49 (−115 to 17) | −0.12 (−0.28 to 0.04) | −18 (−42 to 6) | no detectable lift |
| 8 | TypeA | 640 of 1,076 | 74 | 4 | 7.0 | 0.11 | −0.46 (−1.52 to 0.60) | −2,070 (−6,824 to 2,683) | −0.24 (−0.57 to 0.09) | −1,074 (−2,548 to 381) | no detectable lift |
| 13 | TypeA | 597 of 1,077 | 88 | 4 | 6.9 | 0.11 | −0.84 (−2.17 to 0.50) | −3,424 (−8,892 to 2,044) | −0.26 (−0.70 to 0.16) | −1,055 (−2,878 to 675) | fails pre-trend test |

How to read the table:

- **Baseline weeks** is the stretch before the start that each household's change is
  measured from. It covers the 75th-percentile gap between purchases of any of the
  campaign's coupon products, in whole 4-week windows between 4 and 12 weeks, so that it
  shows the household's normal rate of buying them.
- **Sales lift, shrunk** is the campaign's own DiD pulled toward the mean of its
  campaign type. The pull is strongest for small, noisy campaigns. For example,
  campaign 19's own estimate of 2.00 becomes 0.18.
- **Redeemed a coupon** counts the households measured that used one of the
  campaign's coupons. The sales lift is the change in all their spend on the coupon
  products, with or without a coupon. In campaign 19, 1 of the
  13 households redeemed one, so its lift does not come from coupon use.
- **Sales lift** is extra revenue: what the retailer receives. **Profit** is the
  retailer's margin on it minus the extra discounts it pays. Both come from each
  campaign's own households, not shrunk.
- **Totals** are per-week numbers times the households measured and the weeks of the
  campaign. Targeted households that had another campaign in the same weeks are not
  measured, so they are not in the totals.
- **Verdict:** a profit or loss is *confirmed* only if it holds after a Holm correction
  over the 13 campaigns. Otherwise it is *likely*. Lift and profit p-values come
  from the same placebo test.
- **Campaign 4 is inconclusive.** Its lift is beyond noise (p 0.010, Holm
  0.12), but its profit interval (−0.00 to 0.14) includes 0.

Campaigns that cannot be estimated (clean treated households of targeted): 1 (2 of 13), 3 (0 of 12), 6 (1 of 65), 10 (6 of 123), 11 (4 of 214), 12 (5 of 170), 14 (2 of 224), 15 (0 of 17), 16 (9 of 188), 17 (0 of 202), 20 (7 of 244), 21 (1 of 65), 23 (7 of 183), 24 (6 of 100), 25 (5 of 187), 27 (1 of 12), 28 (2 of 17).

## How precise each comparison is

The smallest lift and profit each comparison detects with 80% power (two-sided 5%
test), and the profit if the retailer also paid the manufacturer coupons. "No
detectable lift" says little where the smallest detectable lift is a large share of
the baseline: the comparison could not have seen a lift of that size.

| Campaign | Smallest detectable lift $/household-week | As a share of baseline spend | Smallest detectable profit $/household-week | Profit if the retailer paid all coupons (95% CI) |
|---|---|---|---|---|
| 19 | 2.35 | 306% | 0.76 | 0.55 (0.10 to 1.18) |
| 29 | 0.45 | 45% | 0.17 | 0.09 (−0.02 to 0.22) |
| 4 | 0.28 | 110% | 0.10 | 0.05 (−0.03 to 0.14) |
| 2 | 0.62 | 221% | 0.21 | 0.07 (−0.06 to 0.23) |
| 26 | 0.55 | 20% | 0.19 | 0.05 (−0.09 to 0.20) |
| 30 | 0.45 | 17% | 0.15 | 0.07 (−0.03 to 0.17) |
| 22 | 1.01 | 119% | 0.16 | −0.03 (−0.16 to 0.10) |
| 5 | 0.61 | 62% | 0.19 | 0.04 (−0.10 to 0.16) |
| 7 | 0.30 | 261% | 0.11 | −0.01 (−0.08 to 0.08) |
| 18 | 1.87 | 11% | 0.61 | −0.11 (−0.54 to 0.29) |
| 9 | 0.63 | 63% | 0.23 | −0.12 (−0.28 to 0.03) |
| 8 | 1.52 | 9% | 0.47 | −0.26 (−0.59 to 0.07) |
| 13 | 1.91 | 9% | 0.63 | −0.30 (−0.73 to 0.13) |

- In 7 of the 13 campaigns the smallest detectable lift is half the
  baseline spend or more; only the large TypeA campaigns (8, 13, 18, 26, 30)
  could detect a lift of 20% of baseline or less.
- Campaign 19's coupons are all paid back by manufacturers; the retailer pays only its
  loyalty discounts. If it had paid the coupons too, the profit would be 0.55
  (95% CI 0.10 to 1.18).

![Campaigns by profit](figures/fig_leaderboard_top_bottom.png)

## Checks

- **Placebo test.** The same DiD runs 2,000 times per campaign on fake treated groups
  drawn from the controls. It compares estimate / SE, for the lift and for the profit.
  Lift beyond noise: campaigns 4 and 19; only campaign 19's holds after the
  Holm correction.

  ![Placebo null](figures/fig_placebo_distribution.png)

- **Pre-trend test.** Asks whether the treated-control gap stayed where it was in the
  baseline over the 4-week windows before it, as many as cover the campaign's own length
  (two for every campaign tested here). Each window uses the households with no other campaign
  of their own back to it; the windows are tested together against the same kind of
  placebo null. Campaign 13 fails (p 0.03) and is not trusted.
  Campaigns 2 and 22 cannot be tested: fewer than 10 of their targeted households
  have no other campaign back to those windows. Both are left out of the pooled numbers.

  ![Pre-trend windows and lift](figures/fig_pretrend_event_study.png)

- **Baseline length.** Each lift is rerun with baselines of 4, 8 and 12 weeks (estimate,
  Holm p, treated households; the main baseline in bold):

  | Campaign | 4 weeks | 8 weeks | 12 weeks |
  |---|---|---|---|
  | 19 | 2.38 (Holm 0.01, 16) | **2.00 (Holm 0.01, 13)** | 1.94 (Holm 0.01, 13) |
  | 29 | 0.27 (Holm 1.00, 77) | **0.24 (Holm 0.93, 77)** | 0.28 (Holm 0.21, 77) |
  | 4 | 0.17 (Holm 1.00, 35) | 0.21 (Holm 0.01, 32) | **0.22 (Holm 0.07, 32)** |
  | 2 | 0.02 (Holm 1.00, 12) | 0.19 (Holm 1.00, 12) | **0.12 (Holm 1.00, 12)** |
  | 26 | **0.33 (Holm 0.98, 310)** | 0.38 (Holm 0.22, 310) | 0.45 (Holm 0.04, 310) |
  | 30 | 0.03 (Holm 1.00, 260) | **0.13 (Holm 1.00, 260)** | 0.23 (Holm 1.00, 96) |
  | 22 | 0.41 (Holm 1.00, 18) | **0.39 (Holm 1.00, 18)** | not estimable (9) |
  | 5 | 0.23 (Holm 1.00, 68) | **0.13 (Holm 1.00, 66)** | 0.07 (Holm 1.00, 66) |
  | 7 | 0.02 (Holm 1.00, 16) | 0.06 (Holm 1.00, 15) | **−0.03 (Holm 1.00, 14)** |
  | 18 | **−0.18 (Holm 1.00, 489)** | −0.31 (Holm 1.00, 155) | −0.19 (Holm 1.00, 149) |
  | 9 | −0.36 (Holm 1.00, 33) | **−0.32 (Holm 1.00, 32)** | −0.47 (Holm 1.00, 27) |
  | 8 | **−0.46 (Holm 1.00, 640)** | −0.33 (Holm 1.00, 484) | −0.50 (Holm 1.00, 461) |
  | 13 | **−0.84 (Holm 1.00, 597)** | 1.15 (Holm 1.00, 129) | −0.07 (Holm 1.00, 125) |

  Campaign 19's lift holds at all three. Two lifts clear the Holm line only at a
  baseline other than their own: campaign 4 at 8 weeks (0.21, Holm 0.013); campaign 26 at 12 weeks (0.45, Holm 0.044). Their own baselines are
  12 and 4 weeks, fixed from the purchase cycle before any result was seen, so
  they are not counted. They suggest small lifts that these comparisons are too noisy to
  confirm.
- **Level-adjusted DiD.** The DiD is adjusted for each household's earlier spend
  level. It correlates 0.990 with the plain DiD. Campaign 5 moves most: from
  0.13 to −0.12 (1.18 SE), both inside the noise. Each other campaign
  moves by at most 0.62 SE.
- **Winner's curse.** Campaigns are ranked on a random half of the households. The
  top three (4, 29, 5) promised a lift of 0.207. On the other half they gave
  0.130 (SE 0.153) and a profit of 0.063
  (SE 0.053) $ per household-week. That is what to expect from a
  campaign picked as best.

  ![Winner's curse](figures/fig_winners_curse.png)

## Display and mailer support

`causal_data.csv` records, per product, store and week, whether a product was on
display or in the weekly mailer. Both are store-wide, so targeted and control
households in the same store see them alike. If the coupon products got more of this
support in the targeted households' stores, part of the lift would come from it.

Each household's exposure is its share of baskets in each store before the campaign,
times the share of the coupon products and weeks with support in that store. The table
gives the change in exposure from the baseline to the campaign weeks, targeted minus
control, in percentage points (SE), and the lift with and without those changes as
covariates, on the same households.

| Campaign | Display, change gap | Mailer, change gap | Lift | Lift adjusted for both | Shift in SE |
|---|---|---|---|---|---|
| 19 | 0.02 (0.20) | 0.18 (0.07) | 2.00 | 2.01 | 0.01 |
| 29 | 0.28 (0.11) | 0.11 (0.03) | 0.24 | 0.22 | −0.10 |
| 4 | −0.17 (0.69) | −0.11 (0.30) | 0.22 | 0.22 | 0.00 |
| 2 | −0.48 (0.37) | −0.12 (0.36) | 0.12 | 0.13 | 0.03 |
| 26 | −0.09 (0.05) | −0.03 (0.03) | 0.33 | 0.34 | 0.06 |
| 30 | 0.05 (0.04) | 0.00 (0.01) | 0.13 | 0.13 | −0.00 |
| 22 | 0.27 (0.14) | 0.09 (0.07) | 0.39 | 0.40 | 0.02 |
| 5 | 0.12 (0.04) | 0.01 (0.01) | 0.13 | 0.13 | −0.03 |
| 7 | 0.25 (0.38) | −0.07 (0.09) | −0.03 | −0.03 | −0.01 |
| 18 | −0.02 (0.02) | −0.01 (0.02) | −0.18 | −0.14 | 0.06 |
| 9 | −0.17 (0.16) | 0.24 (0.10) | −0.32 | −0.33 | −0.04 |
| 8 | −0.04 (0.02) | 0.02 (0.01) | −0.46 | −0.50 | −0.07 |
| 13 | −0.03 (0.01) | 0.01 (0.01) | −0.84 | −0.78 | 0.08 |

The largest gap is 0.48 percentage points. A few gaps are beyond their noise,
but all are too small to matter: each lift moves by at most 0.10 SE. The lifts
are not support in disguise.

## Rest of the category and the weeks after

Both are measured with their own DiD. The first is the change in spend on the other
products in the coupon products' categories during the campaign: a fall would be
cannibalization, a rise a halo. The second is the change in category spend after the
campaign: a fall would be demand pulled forward. Both are in $ per household-week of
the window concerned, and both are rerun at fake dates before the campaign, when
nothing ran. Each comparison uses only households with no other campaign of their own
in the windows it compares. Where fewer than 10 targeted households are left, it is
not run ("not tested", with the number left).

| Campaign | Rest of category (95% CI) | Same at fake dates | Weeks after | After the campaign (95% CI) | Same at fake dates |
|---|---|---|---|---|---|
| 19 | −0.25 (−3.95 to 3.44) | 1.58 (−0.55 to 3.70) | 10.9 | 0.74 (−2.49 to 3.97) | 3.87 (0.39 to 7.34) |
| 29 | 1.79 (0.09 to 3.49) | not tested (2 households) | 11.0 | 0.68 (−0.81 to 2.16) | not tested (2 households) |
| 4 | 0.46 (−0.47 to 1.39) | −0.37 (−1.49 to 0.75) | 11.0 | not tested (1 household) | not tested (0 households) |
| 2 | 1.10 (−0.99 to 3.20) | not tested (7 households) | 10.0 | not tested (2 households) | not tested (2 households) |
| 26 | 0.64 (−1.10 to 2.37) | 2.03 (−0.52 to 4.58) | 14.0 | −0.87 (−5.09 to 3.36) | −4.92 (−10.47 to 0.64) |
| 30 | −0.50 (−2.56 to 1.55) | 6.60 (3.43 to 9.77) | 14.0 | −0.48 (−3.95 to 3.00) | −1.02 (−4.73 to 2.68) |
| 22 | 2.56 (−0.84 to 5.97) | not tested (5 households) | 7.9 | 2.74 (−0.17 to 5.65) | not tested (3 households) |
| 5 | −0.59 (−1.77 to 0.59) | −2.08 (−3.54 to −0.63) | 14.0 | not tested (3 households) | not tested (3 households) |
| 7 | −3.44 (−5.25 to −1.63) | not tested (8 households) | 15.0 | not tested (5 households) | not tested (3 households) |
| 18 | −0.06 (−1.01 to 0.90) | 0.53 (−1.36 to 2.41) | 9.9 | −2.17 (−4.64 to 0.30) | −6.78 (−10.95 to −2.61) |
| 9 | −0.70 (−2.39 to 1.00) | −0.22 (−2.49 to 2.05) | 11.0 | −0.10 (−1.73 to 1.53) | not tested (7 households) |
| 8 | −0.42 (−1.60 to 0.76) | 3.02 (1.68 to 4.36) | 15.0 | −2.80 (−6.08 to 0.49) | 0.24 (−3.20 to 3.68) |
| 13 | −0.12 (−1.15 to 0.92) | 2.08 (0.12 to 4.03) | 16.0 | −3.83 (−8.14 to 0.48) | −1.49 (−7.48 to 4.50) |

- **Cannibalization.** Pooled over the 13 campaigns, the change is −0.08
  (SE 0.20) $ per household-week. Only campaign 7 moves beyond 1.96 SE:
  −3.44 (SE 0.92), with 12 of its 14 households spending less.
  It is not cannibalization: its coupon products did not gain (−0.03 $ per
  household-week). Its targeted households were heavy buyers of the category in the
  baseline (6.31 $ a week, against 1.08 for the controls), and controls
  who bought at least the targeted households' median changed by −2.36
  (SE 0.66): heavy weeks are followed by lighter ones. Its fake-date check
  cannot run (8 households left). Counted in profit, the fall would take
  1.03 $ per household-week off campaign 7's profit of −0.01. Campaign 29 rises
  beyond 1.96 SE (1.79, SE 0.87); its fake-date check cannot run either.
- **Fake dates.** The rest-of-category change fails the fake-date test in
  4 of the 9 campaigns tested (30, 8, 13, 5), the
  post-window change in 2 of 6 (18, 19).
  Heavy and light shoppers drift apart on the category over a few months. So these
  changes are reported in `fake_date_checks.csv` but not counted in profit.
- **Campaign 8** is the largest with a full post window. Its treated households show no
  clear dip after the campaign, compared with the controls:

  ![Category spend around campaign 8](figures/fig_post_window_campaign_8.png)

## Cost

**Break-even share.** This is the share of coupon units that must be extra purchases
for the retailer's margin to cover the discount it pays. It needs no estimate.

- For 8 campaigns (1, 5, 6, 7, 10, 15, 16, 19) the retailer pays
  none of the coupon discount: manufacturers pay all of it back. Campaign 19 is one of
  them, so any extra sale it makes adds margin.
- Campaigns 2 and 28 could not earn their discount back
  even if every unit were extra. But this rests on
  7 and 1 redeemed coupon units,
  too few to act on.

**ROI.** Profit per dollar of discount the retailer pays. A ratio needs a cost that is
clearly above 0, so ROI is given only where the cost is above 0 by more than 1.96 SE.
That holds for campaign 19 only: ROI 2.83 (Fieller 95% CI
0.28 to 13.65). Its cost is the
change in the discounts the retailer pays itself on these products; its coupons cost
the retailer nothing, since manufacturers pay them back. For
the other 12 campaigns the cost may be 0 or negative, a ratio over it means
nothing, and profit in dollars is the number to read.

![Break-even share](figures/fig_breakeven_kappa.png)

![Coupon depth and profit](figures/fig_discount_depth_scatter.png)

## Patterns

Do the segments of a dimension differ? Cochran's Q over the 10 campaigns that pass the
pre-trend test, with a Holm correction over the five dimensions: with five tests, one
p below 0.05 by chance is common.

| Dimension | Segments | p, lift | Holm | p, profit | Holm |
|---|---|---|---|---|---|
| campaign type | 2 | 0.66 | 0.98 | 0.93 | 1.00 |
| coupon depth | 2 | 0.28 | 0.98 | 0.40 | 1.00 |
| department | 2 | 0.25 | 0.98 | 0.33 | 1.00 |
| duration | 2 | 0.36 | 0.98 | 0.48 | 1.00 |
| rise in display and mailer support | 2 | 0.09 | 0.45 | 0.10 | 0.49 |

None does, so no segment is recommended. The closest is the channel: campaigns whose
coupon products got a larger rise in display and mailer support (above the median of
the 30 campaigns) pooled a profit of 0.057 (95% CI
0.010 to 0.103), the others −0.011. But the difference
(p 0.10, Holm 0.49) can be chance. Calendar timing is not tested: the
data numbers days but gives no dates.

![Pooled profit by segment](figures/fig_pattern_segments.png)

## Lighter and heavier buyers

Within each campaign, households are split at the targeted households' median spend on
the coupon products in the stretch right before the baseline, as long as the baseline
(split line in $ per week below). The split does not use the baseline itself: the change
is measured from it, and households picked on a window fall back from it by chance. Each
half gets the campaign's DiD and its own pre-trend test, on the windows before the
split. The difference in profit, heavier minus lighter, is tested against fake treated
groups, with a Holm correction over the campaigns. Profit in $ per household-week
(targeted households):

| Campaign | Split line | Lighter buyers | Heavier buyers | Heavier minus lighter |
|---|---|---|---|---|
| 19 | 0.42 | 7 households | 6 households | not tested: fewer than 10 treated or control households in a segment |
| 29 | 0.52 | 0.11 (39) | 0.06 (38) | −0.06 (SE 0.12), p 0.68, Holm 1.00 |
| 4 | 0.32 | 0.01 (17) | 0.16 (15) | 0.15 (SE 0.08), p 0.08, Holm 0.48 |
| 2 | 0.15 | 6 households | 6 households | not tested: fewer than 10 treated or control households in a segment |
| 26 | 1.66 | 0.08 (155) | 0.03 (155) | −0.04 (SE 0.14), p 0.75, Holm 1.00 |
| 30 | 1.59 | 0.02 (130) | 0.10 (130) | 0.08 (SE 0.11), p 0.50, Holm 1.00 |
| 22 | 0.54 | 9 households | 9 households | not tested: fewer than 10 treated or control households in a segment |
| 5 | 0.24 | 0.08 (33) | −0.08 (33) | −0.16 (SE 0.16), p 0.33, Holm 1.00 |
| 7 | 0.00 | 8 households | 6 households | not tested: fewer than 10 treated or control households in a segment |
| 18 | 12.72 | −0.09 (245, fails pre-trend) | −0.15 (244) | not tested: a segment fails its pre-trend test |
| 9 | 0.70 | 0.01 (16) | −0.23 (16) | −0.23 (SE 0.17), p 0.24, Holm 1.00 |
| 8 | 12.34 | 0.33 (320, fails pre-trend) | −0.87 (320) | not tested: a segment fails its pre-trend test |
| 13 | 16.91 | −0.22 (299) | 0.13 (298, fails pre-trend) | not tested: a segment fails its pre-trend test |

- Tested in 6 campaigns; none differs (smallest Holm p 0.48).
  Campaigns 8, 13, 18 are not tested because one half fails its
  pre-trend test, and 2, 7, 19, 22 because a half has fewer than 10 households.
- Pooled over the 6, heavier buyers earned 0.025
  (SE 0.048, p 0.61) $ per household-week more than lighter
  ones, and the campaigns do not differ in this (Cochran's Q p 0.20). So no group of
  buyers is recommended. Demographics are not used: only about half of the targeted
  households have them.

## Recommendation

**Re-test campaign 19's mechanic, with a randomized holdout.** Do not roll it out yet.
The mechanic:

- TypeB, coupons mostly on DRUG GM
- customers save 15% of the shelf price on redeemed units
- the retailer pays 0% of that discount
- 33 days

**Expected profit:** 0.063 $ per household-week
(SE 0.053). This is the held-out figure for a campaign picked
as best, not campaign 19's own estimate.

**Holdout size.** Hold out 20% of targeted households at random. Neither group gets
another campaign in the baseline weeks or during. To detect that profit with 80%
power at the 5% level:

| Spread taken from | SD of weekly profit change | Targeted households | Held out |
|---|---|---|---|
| campaign 19 | 1.01 | 12,472 | 2,494 |
| TypeA (median of 5) | 3.99 | 196,592 | 39,318 |
| TypeB (median of 8) | 0.36 | 1,631 | 326 |

Campaign 19 targeted 130 households, so a test on its spread needs a
far larger audience.

**Stop:** 17 of 30 campaigns cannot be evaluated because their households
overlapped with other campaigns. Stop running overlapping campaigns on the same
households.
