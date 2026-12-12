"""data/cars_clean.csv(매물 분석 결과)로 매물 DB(data/cars.db)를 만든다. 실행: uv run python scripts/preprocess/build.py

모델 사전(car_models.py)으로 국산·수입과 비어 있는 차종을 채우고, 모델 표(models)도 함께 만든다.
"""

import gzip
import json
import re
import sqlite3
import sys
from pathlib import Path

import pandas as pd

from backend.config import CARS_CSV, DB_PATH, ROOT
from backend.db import LISTINGS_SCHEMA, MODELS_SCHEMA

sys.path.insert(0, str(Path(__file__).resolve().parent))
import car_models  # noqa: E402

DETAIL_URLS = {
    "hyundai": "https://certified.hyundai.com/p/goods/goodsDetail.do?goodsNo={}",
    "kia": "https://cpo.kia.com/products/detail/?id={}",
    "heydealer": "https://www.heydealer.com/market/cars/{}",
    "kcar": "https://www.kcar.com/bc/detail/carInfoDtl?i_sCarCd={}",
    "encar": "https://fem.encar.com/cars/detail/{}",
}



ENCAR_SIZE = "?impolicy=heightRate&rh=384&cw=640&ch=384&cg=Center"  # 카드에 맞게 줄인 사진


def latest(source, pattern):
    """수집 원본의 가장 최근 날짜 경로."""
    return sorted((ROOT / "data" / pattern.split("/")[0] / source).glob("/".join(pattern.split("/")[1:])))[-1]


def raw_photo(source, listing_id, text):
    """상세 페이지 원본에서 그 매물의 대표 사진 주소를 찾는다."""
    if source == "hyundai":  # 인증중고차가 찍은 외관 사진
        match = re.search(rf"https://certified-static\.hyundai\.com/contents/goods/shootConts/tobepic/\d+/exterior/{listing_id}/[^\"' )]+", text)
        match = match or re.search(rf"https://certified-static\.hyundai\.com/contents/goods/shootConts/[^\"' )]*/{listing_id}/[^\"' )]+", text)
        return match.group(0) if match else None
    match = re.search(r"https://ci\.encar\.com/carpicture/[^\"'?]+\.jpg", text)  # 엔카 상세 조각의 첫 사진이 그 매물 사진
    return match.group(0) + ENCAR_SIZE if match else None


def photo_urls():
    """수집 원본에서 매물 사진 주소를 꺼낸다. {(source, id): 주소}
    케이카·헤이딜러는 정리된 수집 결과에, 현대·엔카는 상세 페이지 원본에 있다.
    기아는 사진이 장당 4MB라 쓰지 않고 모델 대표 이미지(scripts/preprocess/model_images.py)를 쓴다.
    """
    photos = {}
    for source in ["kcar", "heydealer"]:
        for line in open(latest(source, "processed/*.jsonl"), encoding="utf-8"):
            item = json.loads(line)
            if source == "kcar":
                url = item.get("lsizeImgPath") or item.get("msizeImgPath")
            else:
                detail = item.get("detail_info") or {}
                images = detail.get("preview_images") or detail.get("images") or []
                url = images[0].get("url") if images else None
            if url:
                photos[(source, str(item["id"]))] = url
    for source in ["hyundai", "encar"]:
        for path in (latest(source, "raw/*") / "detail").glob("*.html.gz"):
            listing_id = path.name.split(".")[0]
            if url := raw_photo(source, listing_id, gzip.open(path, "rt", encoding="utf-8", errors="ignore").read()):
                photos[(source, listing_id)] = url
    return photos


cars = pd.read_csv(CARS_CSV, dtype={"id": str})
cars["url"] = [DETAIL_URLS[s].format(i) for s, i in zip(cars["source"], cars["id"])]
cars["usage_change"] = cars["usage_change"].map({True: 1, False: 0, "True": 1, "False": 0})
cars["first_seen_on"] = "2026-11-29"  # 첫 수집일. 다음 수집부터 매물별로 처음 본 날짜를 넣는다
cars["previous_price"] = None
photos = photo_urls()
cars["image_url"] = [photos.get((s, i)) for s, i in zip(cars["source"], cars["id"])]
cars = cars.drop_duplicates(["source", "id"])
cars = car_models.apply(cars)
models = car_models.catalog(cars)

DB_PATH.unlink(missing_ok=True)
con = sqlite3.connect(DB_PATH)
con.execute(LISTINGS_SCHEMA)
con.execute(MODELS_SCHEMA)
columns = [c for c in pd.read_sql("SELECT * FROM listings", con).columns]
cars[columns].to_sql("listings", con, if_exists="append", index=False)
models.assign(aliases=models["aliases"].map(lambda a: json.dumps(a, ensure_ascii=False)))[
    ["model_group", "brand", "origin", "body", "n", "aliases"]].to_sql("models", con, if_exists="append", index=False)
con.execute("CREATE INDEX listings_model ON listings (model_group)")
con.execute("CREATE INDEX listings_price ON listings (price)")
con.commit()
print(DB_PATH, con.execute("SELECT COUNT(*) FROM listings").fetchone()[0], "대,",
      con.execute("SELECT COUNT(*) FROM models").fetchone()[0], "개 모델, 차종 빈 매물",
      con.execute("SELECT COUNT(*) FROM listings WHERE body IS NULL").fetchone()[0], "대")
