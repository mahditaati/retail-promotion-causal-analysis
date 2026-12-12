# Changes since the hackathon submission

The notebook as submitted is kept under the tag
[`v0.1-hackathon-submission`](https://github.com/mahditaati/retail-promotion-causal-analysis/tree/v0.1-hackathon-submission).
Since then the notebook has been re-run and each step checked against the data and against the
method it was meant to apply. This file lists what was wrong, what changed and how much it moved
the results. Commit hashes are given for each change; the commit messages have the details and
the checks.

## Headline numbers

| | Submitted | Now |
|---|---|---|
| Campaigns with an estimate of their own | 28 of 30 | 13 of 30 |
| Verdicts | 11 confirmed loss, 9 unreliable, 7 inconclusive, 2 not bootstrapped, 1 false positive (winner's curse) | 1 confirmed profit (on 13 households), 10 no detectable lift, 1 inconclusive, 1 fails the pre-trend test, 17 not estimable |
| Campaign 18, sales lift ($ per household-week) | 15.15 | 0.13 (shrunk); its own DiD is -0.18 |
| Campaign 13, sales lift | 10.60 | 0.11 (shrunk); its own DiD is -0.84 |
| Campaign 8, sales lift | 7.26 | 0.11 (shrunk); its own DiD is -0.46 |

The large lifts of the submission came from overlapping campaigns, from comparing unlike
quantities and from the choice of control households, not from the campaigns. With those fixed,
one campaign out of thirteen shows a lift and a profit that hold after a correction for testing
thirteen campaigns, on 13 households, of which 6 bought the coupon products during the
campaign. None shows a loss beyond chance.

## Baseline and estimation

- **The DiD compared unlike quantities.** Spend during the campaign was spend on the coupon
  products; the baseline before it was spend on the whole basket. Both now measure spend on the
  coupon products, as a weekly rate scaled to the same length. Campaign 18: 8.30 to 1.32.
  (`8a6e54e`)
- **Treated households included overlaps.** A household counted as free of overlapping campaigns
  if any one of its campaigns was free of overlap, not this one. Campaign 18: treated households
  1,017 to 501, lift 15.15 to 8.30. (`8a7ab15`)
- **Matching on past spend made lifts out of regression to the mean.** Controls matched on a high
  pre-period spend fell back afterwards, and the fall showed up as a lift (campaign 13: 4.38 with
  matching, -0.72 without). Treated households differ from the others in level but move in
  parallel before the campaigns, which is what a DiD needs, so the comparison is now against all
  clean control households, without matching. (`a5f6466`)
- **Other campaigns in the baseline window.** Households with another campaign of their own in
  the four weeks before the start are now left out of both groups, as those with one during it
  already were. Campaigns with an estimate of their own: 21 to 14. (`41a67f5`)
- **Other campaigns in the windows of the checks.** The pre-trend test, the post-window
  comparison and the fake-date checks use weeks before the baseline or after the campaign, and
  households with another campaign in those weeks were still in them. Each now leaves those
  households out for the weeks it compares, and a check with fewer than 10 left is not run.
  The estimates and verdicts do not change. Of the 13 campaigns, the post-window comparison is
  no longer run for 4, its fake-date check for 6, and the rest-of-category fake-date check for 2.
  (`74ed13b`)
- **The baseline was shorter than the products' repurchase cycle.** It was a fixed 4 weeks, while
  a household buys most TypeB baskets every 5 to 11 weeks; such a baseline mostly records whether
  a purchase fell inside it, and catches any dip that led to the targeting. Each baseline now
  covers the 75th-percentile gap between purchases of the campaign's coupon products, in 4-week
  windows from 4 to 12 weeks; four of the five TypeA baskets, bought every 2 to 4 weeks, keep 4
  weeks and their households. A table reruns the lift with 4, 8 and 12 weeks. Campaign 19 (8 weeks): lift 2.38 to
  2.00 on 13 households instead of 16, still a confirmed profit with any of the three lengths.
  (`2ac8cc9`)
- **Samples depended on shopping after the campaign.** A household was compared if it shopped at
  all in the post window, and households that had left the panel were kept as zero spend. Now the
  sample is the households in the panel over the weeks compared, whatever they bought. (`27f3ddd`)
- **A campaign window ran past the data.** Campaign 24 is listed until day 719; transactions end
  on day 711. Windows are cut at the last day of data. (`76ea30a`)
- **Estimates from two to nine households.** A fallback estimated small campaigns from a handful of
  matched households, and a doubly robust estimate had its own treated set with no overlap filter;
  neither was used in the results. Both were removed, and campaigns with fewer than 10 clean
  treated or control households are reported as not estimable. (`a6825e5`)
- Added a robustness check: the same DiD adjusted for each household's earlier spend level, in
  case heavy and light shoppers trend differently. It agrees with the plain DiD (correlation
  0.996). (`36a5d02`)

## Checks

- **The placebo verdict was inverted.** A campaign was labelled reliable when its estimate sat
  inside the placebo distribution, which means the comparison measured nothing. The placebo is now
  a significance test, and a separate pre-trend test reruns the design with a fake start date four
  weeks earlier. (`3b751f0`)
- **The pre-trend test looked at one window.** It now compares every 4-week window before the
  baseline, as many as cover the campaign's length, with one joint test against its placebo
  null, and a figure shows the gap in each window. Campaign 13 now fails it (its gap moved by
  about $3.4 a week between two earlier windows); campaign 2, which failed, has too few clean
  households that far back and is not tested. A failed test is not corrected with a trend line:
  targeted households drift back towards the others at a pace that slows and stops. (`2ac8cc9`)
- **The placebo null was too narrow.** Fake treated groups drawn from control households carry
  only the controls' spread; targeted households vary more. The test now compares estimate / SE,
  over 2,000 draws per campaign. Campaigns with a detected lift: five to one. (`44ad3be`)
- **The winner's-curse check compared type averages.** The held-out half re-estimated each winner
  with shrinkage that often returned its campaign type's mean. Each winner is now re-estimated on
  its own held-out households. (`7bcb07f`)
- **A single interval above 0 was called confirmed.** With thirteen campaigns tested, one
  can clear 0 by chance. A profit or loss is now confirmed only after a Holm correction, and
  called likely otherwise; campaign 19 becomes a likely profit. (`6d7bae4`)
- **Lift and profit were tested differently.** The lift had the placebo test, the profit a normal
  approximation with the bootstrap SE, which is weakest in campaigns with few, skewed households.
  Both now use the placebo test. Campaign 19's lift and profit agree (Holm p 0.013), and it
  becomes a confirmed profit, on 16 households of which 7 bought the products. (`b8016d7`)
- **"No detectable lift" did not say how much could be detected.** Each verdict now has the
  smallest lift and profit its comparison detects with 80% power; in 8 of 13 campaigns that lift
  is half the baseline spend or more. (`b8016d7`)
- **In-store display and mailer were not looked at.** They are store-wide, and their
  change from the baseline to the campaign weeks was the same for targeted and control
  households (within half a percentage point of the coupon products); adjusting the lifts
  for it moves each by at most 0.1 standard errors. (`4481d90`)

## Cannibalization and pulled-forward demand

- **The cannibalization cost had the wrong sign** (a rise in other products of the category was
  charged as a cost), and neither it nor the post-window term had a baseline. Both are now DiDs
  with their own baselines, and the post-window chart shows treated against control households
  instead of all households together. (`76ea30a`)
- **Both terms drift at fake dates.** Rerun at dates before the campaign, when nothing ran, they
  move about as much as after the real start, or more: heavy and light shoppers drift apart on the
  category over a few months. They are reported with that check and not added to profit: the
  post-window term from `76ea30a`, the rest-of-category term from `266caf3`.
- The post window was lengthened by a "discount depth proxy" that was really the number of
  products a campaign covered; it is now set by the products' repurchase cycle only (`7f4c55d`).
  Commodity labels that are not product groups (a placeholder, unknown and coupon entries) are no
  longer used as categories (`33f5c3f`).
- **The repurchase cycle needed a campaign-free period.** It was measured on days outside every
  campaign, which here meant the first 223 days only and favoured frequent buyers. It now uses
  the gaps that none of the household's own campaigns overlaps, over the whole history, and a
  commodity counts only with 30 households or more (3 households had set two campaigns' post
  windows). Post windows go from 5-10 to 7-16 weeks; both terms still move more at fake dates
  than at the real ones. (`b8016d7`)

## Cost and profit

- **The discount was charged on extra units only**, through a units lift that subtracted dollars
  from units. The cost now covers every discounted unit, measured as a DiD on the discounts
  households received. (`941a93d`)
- **Manufacturer coupons were charged to the retailer.** The dataset's `SALES_VALUE` is what the
  retailer receives, and manufacturers pay their coupons back. The cost is now the discounts the
  retailer pays itself (loyalty discount, its match on coupons, coupons on its own brand), and the
  margin is applied at shelf price. (`ed436d8`) The profit if the retailer paid the manufacturer
  coupons too is shown next to it, as a sensitivity (`b8016d7`).
- **Two profits and two ROIs.** One table showed a profit built from separately shrunk parts,
  another the bootstrap profit; the ROI point was profit / cost while its interval was for
  return / cost. There is now one profit, and ROI is given only where the retailer's cost is
  clearly above zero, with its interval on the same ratio. (`65e0e52`)
- A price-recovery step filled prices across products and fed only reported columns; it was
  removed, since shelf price follows from the discounts recorded on each purchase. (`75c6e92`)

## Recommendation

- **The recommended segment was the best of losing segments**, and the same segment was also on
  the stop list. Patterns are now pooled over the campaigns that pass the pre-trend test, with a test of
  whether the segments differ at all; none do. The recommendation is a randomized test of the one
  campaign with a lift and a profit interval above 0, with expected numbers from the held-out half and a holdout
  sized from the data. (`94ef1b5`)
- **Five pattern dimensions were each tested at 5%.** One of them would fall below that by
  chance about one time in four; the dimensions now get a Holm correction. No result changes.
  (`1e41ad1`)
- **No channel in the patterns.** Campaigns are now also grouped by how much the retailer
  raised display and mailer support of the coupon products during the campaign. Those that
  raised it more pooled a profit interval above zero, but the two groups do not differ
  (p 0.10), so it is not recommended. (`4481d90`)
- **No answer on which customers to target.** Within each campaign, lighter and heavier buyers
  of its coupon products (split on their spend before the baseline) now get their own lift,
  profit and pre-trend test, and the profit difference between them is tested. It could be
  tested in 6 of 13 campaigns; none differs, and pooled the difference is 0.025 $ per
  household-week (SE 0.048), so no group is recommended. (`6557847`)
- **Results were per household-week only.** The leaderboard now also gives totals per
  campaign over the households measured, with intervals. (`6d7bae4`)

## Running and code

- Paths resolve from the repository root; outputs folder created before use (`16e3501`).
- A deprecated argument printed 6,000 warnings into the notebook (`fd09ed8`).
- One function builds the treated and control groups for the estimate, the checks and the
  bootstrap, instead of separate copies (`ec1655e`).
- Dead code, repeated work and stale comments removed; the outcome table is built once
  (`0ef0195`, `75c6e92`). Campaigns without a profit no longer get a profit sign (`51b96e8`).
- Markdown narrative added (`ba7f58a`).
- The comparison groups and the profit formula are built in one place each, instead of being
  rewritten in every module that uses them (`aead685`).
- The functions moved into a package, `src/promotion_analysis/`, with tests, including a DiD
  run on synthetic households whose effect is known (`f3a8f3e`).
- A results page with figures, `reports/results.md` (`3cf11f3`).
- The slides rebuilt on the corrected results, `reports/presentation.pdf` (`7b81215`).
- The scripts that write the results page and the slides are in `scripts/`, so both can be
  rebuilt from a new run; `docs/DEVELOPMENT.md` describes the parts and how to change them.
