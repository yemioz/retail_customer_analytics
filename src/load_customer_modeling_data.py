import os
from pathlib import Path

import pandas as pd
from sqlalchemy import URL, create_engine

DB_NAME = os.getenv("POSTGRES_DB", "retail_store")
DB_USER = os.getenv("POSTGRES_USER", "postgres")
DB_PASSWORD = os.getenv("POSTGRES_PASSWORD")
DB_HOST = os.getenv("POSTGRES_HOST", "localhost")
DB_PORT = os.getenv("POSTGRES_PORT", "5432")

if DB_PASSWORD is None:
    raise RuntimeError("POSTGRES_PASSWORD is not set.")

OUTPUT_PATH = Path("data/processed/member_promotion_modeling.parquet")

url = URL.create(
    drivername="postgresql+psycopg2",
    username=DB_USER,
    password=DB_PASSWORD,
    host=DB_HOST,
    port=DB_PORT,
    database=DB_NAME,
)

engine = create_engine(url)

query = "SELECT * FROM analytics.member_promotion_modeling;"

try:
    with engine.connect() as conn:
        df = pd.read_sql(query, conn)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    df.to_parquet(OUTPUT_PATH, engine="pyarrow", compression="snappy", index=False,)

    print(f"transactions: {len(df)}")
    print(f"saved to {OUTPUT_PATH}")

finally:
    engine.dispose()
