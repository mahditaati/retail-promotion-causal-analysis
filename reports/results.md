# Results

All numbers below come from one run of `notebooks/promotion_analysis.ipynb` and the
tables it writes to `pipeline_output/`. Money is in dollars of what the retailer
receives (`SALES_VALUE`). "Per household-week" means per targeted household that was
measured, per week of the campaign. Gross margin is not in the data. It is assumed to
be 30% of what the retailer takes in on a product.

## Summary

- **13 of 30 campaigns can be estimated.** The other 17 have fewer than 10
  clean treated households. Most of their targeted households had another campaign in
  the four weeks before or during, and those households cannot be used.
- **One campaign shows a lift and a profit beyond chance: campaign 19.** Its profit is
  0.65 $ per household-week (95% CI
  0.22 to 1.16). Lift and profit both hold after a Holm
  correction over 13 campaigns (p 0.013 and 0.013).
  Verdict: confirmed profit. But it rests on 16 households: 7 of them bought
  the coupon products during the campaign, 3 in the four weeks before, and
  2 redeemed a coupon. A result on so few buyers needs a randomized
  re-test before it is rolled out.
- **No campaign shows a loss beyond chance.** 11 campaigns show no lift that the
  placebo test can tell from noise. Campaign 2 fails the pre-trend test.
- **No campaign took sales from the rest of its category beyond noise.** Pooled over the
  13 campaigns, spend on those products changed by 0.22 (SE 0.21) $
  per household-week.
- **Pooled over the 12 campaigns that pass the pre-trend test**, the lift is
  0.096 (SE 0.055) and the profit is
  0.032 (95% CI −0.004 to 0.068)
  $ per household-week: close to zero.
- **The three largest campaigns** (8, 13, 18) have profit totals of −1,074,
  −1,055 and −459 $ over the households
  measured. All three intervals include zero.
- **No kind of campaign does better than another.** Type, coupon depth, department and
  duration do not separate the campaigns.
- **Next step:** re-test campaign 19's mechanic with a randomized holdout. Stop running
  overlapping campaigns on the same households, so that campaigns can be measured.

## Campaigns with an estimate

| Campaign | Type | Households measured of targeted | Of them redeemed a coupon | Weeks | Sales lift, shrunk | Sales lift, own DiD (95% CI) | Sales lift total $ (95% CI) | Profit $/household-week (95% CI) | Profit total $ (95% CI) | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| 19 | TypeB | 16 of 130 | 2 | 4.7 | 0.16 | 2.38 (0.67 to 4.08) | 179 (51 to 308) | 0.65 (0.22 to 1.16) | 49 (17 to 88) | confirmed profit |
| 29 | TypeB | 77 of 118 | 7 | 7.7 | 0.17 | 0.27 (−0.08 to 0.63) | 163 (−46 to 372) | 0.14 (0.02 to 0.26) | 81 (14 to 152) | no detectable lift |
| 22 | TypeB | 18 of 276 | 2 | 4.7 | 0.12 | 0.41 (−0.50 to 1.32) | 35 (−42 to 112) | 0.10 (−0.05 to 0.28) | 9 (−4 to 24) | no detectable lift |
| 5 | TypeB | 68 of 166 | 1 | 5.0 | 0.12 | 0.23 (−0.26 to 0.72) | 78 (−90 to 245) | 0.07 (−0.08 to 0.21) | 22 (−28 to 71) | no detectable lift |
| 26 | TypeA | 310 of 332 | 28 | 5.9 | 0.17 | 0.33 (−0.05 to 0.71) | 597 (−98 to 1,292) | 0.06 (−0.07 to 0.19) | 104 (−135 to 343) | no detectable lift |
| 4 | TypeB | 35 of 81 | 3 | 4.7 | 0.14 | 0.17 (−0.05 to 0.39) | 28 (−8 to 65) | 0.04 (−0.03 to 0.10) | 6 (−5 to 17) | no detectable lift |
| 30 | TypeA | 260 of 361 | 27 | 6.7 | 0.07 | 0.03 (−0.35 to 0.40) | 48 (−610 to 706) | 0.03 (−0.10 to 0.16) | 54 (−169 to 288) | no detectable lift |
| 2 | TypeB | 12 of 48 | 0 | 4.7 | 0.04 | 0.02 (−0.21 to 0.25) | 1 (−12 to 14) | 0.03 (−0.04 to 0.11) | 1 (−2 to 6) | fails pre-trend test |
| 7 | TypeB | 16 of 198 | 0 | 5.0 | 0.03 | 0.02 (−0.16 to 0.20) | 1 (−13 to 16) | 0.01 (−0.06 to 0.08) | 1 (−5 to 6) | no detectable lift |
| 18 | TypeA | 489 of 1,133 | 69 | 8.0 | 0.08 | −0.18 (−1.49 to 1.13) | −695 (−5,816 to 4,426) | −0.12 (−0.55 to 0.31) | −459 (−2,146 to 1,204) | no detectable lift |
| 9 | TypeB | 33 of 176 | 2 | 4.7 | −0.07 | −0.36 (−0.80 to 0.09) | −55 (−125 to 14) | −0.14 (−0.31 to 0.02) | −21 (−48 to 4) | no detectable lift |
| 8 | TypeA | 640 of 1,076 | 74 | 7.0 | 0.06 | −0.46 (−1.52 to 0.60) | −2,070 (−6,824 to 2,683) | −0.24 (−0.58 to 0.10) | −1,074 (−2,613 to 427) | no detectable lift |
| 13 | TypeA | 597 of 1,077 | 88 | 6.9 | 0.06 | −0.84 (−2.17 to 0.50) | −3,424 (−8,892 to 2,044) | −0.26 (−0.68 to 0.16) | −1,055 (−2,767 to 673) | no detectable lift |

How to read the table:

- **Sales lift, shrunk** is the campaign's own DiD pulled toward the mean of its
  campaign type. The pull is strongest for small, noisy campaigns. For example,
  campaign 19's own estimate of 2.38 becomes 0.16.
- **Redeemed a coupon** counts the households measured that used one of the
  campaign's coupons. The sales lift is the change in all their spend on the coupon
  products, with or without a coupon. In campaign 19, 2 of the
  16 households redeemed one, so its lift does not come from coupon use
  alone.
- **Sales lift** is extra revenue: what the retailer receives. **Profit** is the
  retailer's margin on it minus the extra discounts it pays. Both come from each
  campaign's own households, not shrunk.
- **Totals** are per-week numbers times the households measured and the weeks of the
  campaign. Targeted households that had another campaign in the same weeks are not
  measured, so they are not in the totals.
- **Verdict:** a profit or loss is *confirmed* only if it holds after a Holm correction
  over the 13 campaigns. Otherwise it is *likely*. Lift and profit p-values come
  from the same placebo test.
- **Campaign 29's profit interval is above 0, but its lift is not beyond noise** (lift
  p 0.11, profit p 0.011, Holm-adjusted
  0.13). A profit claim needs a lift beyond noise, so it is not counted.

Campaigns that cannot be estimated (clean treated households of targeted): 1 (2 of 13), 3 (0 of 12), 6 (1 of 65), 10 (8 of 123), 11 (4 of 214), 12 (6 of 170), 14 (4 of 224), 15 (0 of 17), 16 (9 of 188), 17 (0 of 202), 20 (9 of 244), 21 (6 of 65), 23 (8 of 183), 24 (6 of 100), 25 (5 of 187), 27 (1 of 12), 28 (2 of 17).

## How precise each comparison is

The smallest lift and profit each comparison detects with 80% power (two-sided 5%
test), and the profit if the retailer also paid the manufacturer coupons. "No
detectable lift" says little where the smallest detectable lift is a large share of
the baseline: the comparison could not have seen a lift of that size.

| Campaign | Smallest detectable lift $/household-week | As a share of baseline spend | Smallest detectable profit $/household-week | Profit if the retailer paid all coupons (95% CI) |
|---|---|---|---|---|
| 19 | 2.44 | 809% | 0.68 | 0.55 (0.18 to 1.07) |
| 29 | 0.50 | 52% | 0.17 | 0.12 (0.01 to 0.24) |
| 22 | 1.30 | 152% | 0.23 | 0.04 (−0.06 to 0.14) |
| 5 | 0.70 | 81% | 0.21 | 0.07 (−0.08 to 0.21) |
| 26 | 0.55 | 20% | 0.19 | 0.05 (−0.09 to 0.20) |
| 4 | 0.32 | 99% | 0.10 | 0.02 (−0.06 to 0.09) |
| 30 | 0.54 | 20% | 0.19 | 0.06 (−0.07 to 0.19) |
| 2 | 0.33 | 88% | 0.11 | 0.03 (−0.04 to 0.12) |
| 7 | 0.26 | 439% | 0.10 | 0.01 (−0.06 to 0.08) |
| 18 | 1.87 | 11% | 0.60 | −0.11 (−0.53 to 0.31) |
| 9 | 0.64 | 63% | 0.24 | −0.14 (−0.31 to 0.02) |
| 8 | 1.52 | 9% | 0.48 | −0.26 (−0.60 to 0.07) |
| 13 | 1.91 | 9% | 0.62 | −0.30 (−0.72 to 0.13) |

- In 8 of the 13 campaigns the smallest detectable lift is half the
  baseline spend or more; only the large TypeA campaigns (8, 13, 18, 26, 30)
  could detect a lift of 20% of baseline or less.
- Campaign 19's coupons are all paid back by manufacturers; the retailer pays only its
  loyalty discounts. If it had paid the coupons too, the profit would be 0.55
  (95% CI 0.18 to 1.07).

![Campaigns by profit](figures/fig_leaderboard_top_bottom.png)

## Checks

- **Placebo test.** The same DiD runs 2,000 times per campaign on fake treated groups
  drawn from the controls. It compares estimate / SE, for the lift and for the profit.
  Lift detected: campaign 19 only.

  ![Placebo null](figures/fig_placebo_distribution.png)

- **Pre-trend test.** The design is rerun with a start date four weeks earlier, on the
  households that also had no other campaign of their own in those earlier weeks.
  Campaign 2 fails.
- **Level-adjusted DiD.** The DiD is adjusted for each household's earlier spend
  level. It correlates 0.996 with the plain DiD. The largest shift is
  0.38 SE.
- **Winner's curse.** Campaigns are ranked on a random half of the households. The
  top three (29, 5, 4) promised a lift of 0.249. On the other half they gave
  0.140 (SE 0.175) and a profit of 0.070
  (SE 0.056) $ per household-week. That is what to expect from a
  campaign picked as best.

  ![Winner's curse](figures/fig_winners_curse.png)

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
| 19 | 0.71 (−1.84 to 3.26) | 3.97 (−2.33 to 10.26) | 10.9 | 1.81 (−1.17 to 4.80) | 1.88 (−3.17 to 6.92) |
| 29 | 2.03 (0.05 to 4.00) | −0.08 (−2.73 to 2.58) | 11.0 | 1.57 (−0.31 to 3.45) | 0.92 (−3.01 to 4.85) |
| 22 | 2.22 (−1.36 to 5.79) | not tested (9 households) | 7.9 | 2.47 (−1.04 to 5.97) | not tested (6 households) |
| 5 | 0.38 (−0.78 to 1.54) | 2.30 (−0.22 to 4.81) | 14.0 | not tested (3 households) | not tested (3 households) |
| 26 | 0.64 (−1.10 to 2.37) | 2.03 (−0.52 to 4.58) | 14.0 | −0.87 (−5.09 to 3.36) | −4.92 (−10.47 to 0.64) |
| 4 | 0.71 (−0.28 to 1.71) | 2.14 (0.57 to 3.71) | 11.0 | not tested (1 household) | not tested (1 household) |
| 30 | −0.57 (−2.91 to 1.78) | −3.24 (−6.74 to 0.26) | 14.0 | −1.18 (−5.46 to 3.09) | −6.50 (−11.19 to −1.81) |
| 2 | 2.16 (−1.52 to 5.84) | not tested (8 households) | 10.0 | not tested (2 households) | not tested (2 households) |
| 7 | 0.06 (−3.66 to 3.78) | 0.03 (−2.37 to 2.43) | 15.0 | not tested (6 households) | not tested (5 households) |
| 18 | −0.06 (−1.01 to 0.90) | 0.53 (−1.36 to 2.41) | 9.9 | −2.17 (−4.64 to 0.30) | −6.78 (−10.95 to −2.61) |
| 9 | −1.09 (−3.00 to 0.82) | 2.80 (0.04 to 5.55) | 11.0 | −0.03 (−1.56 to 1.50) | not tested (7 households) |
| 8 | −0.42 (−1.60 to 0.76) | 3.02 (1.68 to 4.36) | 15.0 | −2.80 (−6.08 to 0.49) | 0.24 (−3.20 to 3.68) |
| 13 | −0.12 (−1.15 to 0.92) | 2.08 (0.12 to 4.03) | 16.0 | −3.83 (−8.14 to 0.48) | −1.49 (−7.48 to 4.50) |

- **Cannibalization.** No campaign shows a fall in the rest of the category beyond
  noise. Pooled over the 13 campaigns, the change is 0.22
  (SE 0.21) $ per household-week. Only campaign 29 moves beyond 1.96 SE, and upward.
- **Fake dates.** The rest-of-category change fails the fake-date test in
  4 of the 11 campaigns tested (8, 13, 4, 9), the
  post-window change in 2 of 7 (30, 18).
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
That holds for campaign 19 only: ROI 2.10 (Fieller 95% CI
0.78 to 11.89). Its cost is the
change in the discounts the retailer pays itself on these products; its coupons cost
the retailer nothing, since manufacturers pay them back. For
the other 12 campaigns the cost may be 0 or negative, a ratio over it means
nothing, and profit in dollars is the number to read.

![Break-even share](figures/fig_breakeven_kappa.png)

![Coupon depth and profit](figures/fig_discount_depth_scatter.png)

## Patterns

Do the segments of a dimension differ? Cochran's Q over the campaigns that pass the
pre-trend test:

| Dimension | Segments | p, lift | p, profit |
|---|---|---|---|
| campaign type | 2 | 0.97 | 0.51 |
| discount depth bin | 2 | 0.66 | 0.82 |
| dominant department | 2 | 0.57 | 0.86 |
| duration bin | 2 | 0.52 | 0.52 |

None does, so no segment is recommended.

![Pooled profit by segment](figures/fig_pattern_segments.png)

## Recommendation

**Re-test campaign 19's mechanic, with a randomized holdout.** Do not roll it out yet.
The mechanic:

- TypeB, coupons mostly on DRUG GM
- customers save 15% of the shelf price on redeemed units
- the retailer pays 0% of that discount
- 33 days

**Expected profit:** 0.070 $ per household-week
(SE 0.056). This is the held-out figure for a campaign picked
as best, not campaign 19's own estimate.

**Holdout size.** Hold out 20% of targeted households at random. Neither group gets
another campaign in the four weeks before or during. To detect that profit with 80%
power at the 5% level:

| Spread taken from | SD of weekly profit change | Targeted households | Held out |
|---|---|---|---|
| campaign 19 | 1.00 | 9,994 | 1,999 |
| TypeA (median of 5) | 3.99 | 158,728 | 31,746 |
| TypeB (median of 8) | 0.43 | 1,819 | 364 |

Campaign 19 targeted 130 households, so a test on its spread needs a
far larger audience.

**Stop:** 17 of 30 campaigns cannot be evaluated because their households
overlapped with other campaigns. Stop running overlapping campaigns on the same
households.
