"""Paths of the data files and the analysis settings."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Config:
    data_dir: Path
    campaign_desc_file: str = "campaign_desc.csv"
    campaign_table_file: str = "campaign_table.csv"
    coupon_file: str = "coupon.csv"
    coupon_redempt_file: str = "coupon_redempt.csv"
    product_file: str = "product.csv"
    hh_demographic_file: str = "hh_demographic.csv"
    transaction_file: str = "transaction_data.csv"
    causal_file: str = "causal_data.csv"

    # Analysis parameters -- these are choices, not facts from the files.
    # State them explicitly so they're easy to challenge/change.
    # Windows before a campaign are counted in blocks of pre_window_weeks. The
    # baseline is one or more of them (build_campaign_baseline_windows), at most
    # max_baseline_weeks; the pre-trend test compares the earlier ones with it.
    pre_window_weeks: int = 4
    max_baseline_weeks: int = 12
    transaction_chunksize: int = 1_000_000  # the file has about 2.6M rows

    paths: dict = field(init=False)

    def __post_init__(self):
        self.paths = {
            "campaign_desc": self.data_dir / self.campaign_desc_file,
            "campaign_table": self.data_dir / self.campaign_table_file,
            "coupon": self.data_dir / self.coupon_file,
            "coupon_redempt": self.data_dir / self.coupon_redempt_file,
            "product": self.data_dir / self.product_file,
            "hh_demographic": self.data_dir / self.hh_demographic_file,
            "transaction": self.data_dir / self.transaction_file,
            "causal": self.data_dir / self.causal_file,
        }
