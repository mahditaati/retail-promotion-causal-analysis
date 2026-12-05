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
| `causal_data.csv` | 36,786,524 | In-store display and mailer flags, about 660 MB; optional: without it the notebook skips the display and mailer check and the channel pattern |

## Checking your download

The results in this repository were produced with files that have these SHA-256 checksums.
If yours differ, you have a different version of the data and the results may not match.

| File | SHA-256 |
|---|---|
| `transaction_data.csv` | `3a685c0729cef664d634486189f774518b84f53cde7cbf701a5963238692b476` |
| `campaign_desc.csv` | `632535c6bcdd97b5681e84c2c0652ddc4eaca8a0f899a3bb37dae8dbdc089684` |
| `campaign_table.csv` | `a716f88953c9ddf8847e191d862e8d022afd19cf7419f52cbe6dde950a121f21` |
| `coupon.csv` | `718f4d466df8a54bbff45f340e0b601049721b0715503394a601bac3093c727d` |
| `coupon_redempt.csv` | `70a98f3bfb28be0dd850f19c8d806d2a23e44014546651367b21538db6fba1f8` |
| `product.csv` | `7ecbcec41e0f1e5a51b43a359965cc50dc5586a2b900a378b64032750fedc949` |
| `hh_demographic.csv` | `aeb10246d0c4f3d3433d1f441265b6c7e70b0926129b834a3b589517948b9f22` |
| `causal_data.csv` | `60ed7021fefc209c0caf36fcf95d1e93693775acfdac01fc9ee38273da88937a` |

To compute them on macOS or Linux:

```bash
shasum -a 256 data/*.csv
```

Git ignores everything in this folder except this file.
