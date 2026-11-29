"""data/cars_clean.csv(매물 분석 결과)로 매물 DB(data/cars.db)를 만든다. 실행: uv run python scripts/preprocess/build.py"""

import sqlite3

import pandas as pd

from backend.config import CARS_CSV, DB_PATH
from backend.db import LISTINGS_SCHEMA

DETAIL_URLS = {
    "hyundai": "https://certified.hyundai.com/p/goods/goodsDetail.do?goodsNo={}",
    "kia": "https://cpo.kia.com/products/detail/?id={}",
    "heydealer": "https://www.heydealer.com/market/cars/{}",
    "kcar": "https://www.kcar.com/bc/detail/carInfoDtl?i_sCarCd={}",
    "encar": "https://fem.encar.com/cars/detail/{}",
}

cars = pd.read_csv(CARS_CSV, dtype={"id": str})
cars["url"] = [DETAIL_URLS[s].format(i) for s, i in zip(cars["source"], cars["id"])]
cars["usage_change"] = cars["usage_change"].map({True: 1, False: 0, "True": 1, "False": 0})
cars["first_seen_on"] = "2026-11-29"  # 첫 수집일. 다음 수집부터 매물별로 처음 본 날짜를 넣는다
cars["previous_price"] = None
cars["image_url"] = None
cars = cars.drop_duplicates(["source", "id"])

DB_PATH.unlink(missing_ok=True)
con = sqlite3.connect(DB_PATH)
con.execute(LISTINGS_SCHEMA)
columns = [c for c in pd.read_sql("SELECT * FROM listings", con).columns]
cars[columns].to_sql("listings", con, if_exists="append", index=False)
con.execute("CREATE INDEX listings_model ON listings (model_group)")
con.execute("CREATE INDEX listings_price ON listings (price)")
con.commit()
print(DB_PATH, con.execute("SELECT COUNT(*) FROM listings").fetchone()[0])
