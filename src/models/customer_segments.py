from pathlib import Path

import numpy as np
import pandas as pd

DATA_PATH = Path("data/processed/member_promotion_modeling.parquet")

def load_data(path: Path = DATA_PATH) -> pd.DataFrame:
    return pd.read_parquet(path)

def frequency_segments(df: pd.DataFrame) -> pd.Series:
    return pd.cut(
        x=df["purchase_frequency"],
        bins=[0, 1, 4, np.inf],
        labels=["single", "occasional", "frequent"],
    )

def spending_segments(df: pd.DataFrame) -> pd.Series:
    members = df.drop_duplicates(subset="user_id")
    thresholds = members["avg_gross_spend"].quantile([1/3, 2/3])

    return pd.cut(
        x=df["avg_gross_spend"],
        bins=[-np.inf, thresholds.iloc[0], thresholds.iloc[1], np.inf,],
        labels=["low", "medium", "high"],
    )

def promotion_segments(df: pd.DataFrame) -> pd.Series:
    return pd.Series(
        np.where(df["promoted_transactions"] > 0, "previous user", "non-user"),
        index=df.index,
    )

def build_segments(df: pd.DataFrame) -> pd.DataFrame:
    return df.assign(
        frequency_segment=frequency_segments(df),
        spending_segment=spending_segments(df),
        promotion_segment=promotion_segments(df),
    )

def sample_members(df: pd.DataFrame, n_members: int, seed: int=42) -> pd.DataFrame:
    member_ids = df["user_id"].unique()

    rng = np.random.default_rng(seed=seed)
    sample_ids = rng.choice(member_ids, size=n_members, replace=False)

    mask = df["user_id"].isin(sample_ids)

    return df.loc[mask].copy()


if __name__ == "__main__":
    df = build_segments(load_data())

    members = df.drop_duplicates(subset="user_id")

    sample_df = sample_members(df, 10000)

    print(f"sampled members: {sample_df["user_id"].nunique():,}")
    print(f"total transactions: {len(sample_df):,}")
    print(f"promoted transactions: {sample_df["promotion_used"].sum():,}")
    print(sample_df.head(20))

    print(
        members[
            ["frequency_segment", "spending_segment", "promotion_segment",]
        ].head()
    )

    print(list(sample_df.columns))
