# Data

The analysis uses **The Complete Journey** from Dunnhumby: two years of purchases by
2,500 households, with demographics, campaigns and coupons.

The dataset is not included in this repository. Download it from Dunnhumby and put the CSV
files directly in this folder:

https://www.dunnhumby.com/source-files/

## Files

| File | Rows | Contents |
|---|---:|---|
| `transaction_data.csv` | 2,595,732 | Purchases: household, day, product, quantity, sales value, discounts |
| `campaign_desc.csv` | 30 | Campaign type (A, B, C) and start and end day |
| `campaign_table.csv` | 7,208 | Households targeted by each campaign |
| `coupon.csv` | 124,548 | Products covered by each campaign's coupons |
| `coupon_redempt.csv` | 2,318 | Coupon redemptions |
| `product.csv` | 92,353 | Department, commodity and brand of each product |
| `hh_demographic.csv` | 801 | Demographics for a subset of households |
| `causal_data.csv` | 36,786,524 | In-store display and mailer flags (not used by the notebook, about 660 MB) |

Git ignores everything in this folder except this file.
