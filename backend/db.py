"""매물 DB와 제원 DB의 표·열 정의와 조회. SELECT만 실행한다."""

import re
import sqlite3
from functools import cache
from urllib.parse import quote

from backend.config import DB_PATH, MODEL_IMAGE_DIR

# 매물 표. scripts/preprocess/build.py가 data/cars_clean.csv로 만든다
LISTINGS_SCHEMA = """
CREATE TABLE listings (
    source TEXT NOT NULL,          -- hyundai, kia, heydealer, encar, kcar
    id TEXT NOT NULL,              -- 판매처 매물 ID
    brand TEXT, model TEXT,
    trim TEXT,                     -- 판매처마다 다름. 엔진(1.6 터보)만 있는 매물이 많고 등급(익스클루시브 등)은 name에 있음
    name TEXT,                     -- 판매처 표시 이름: 세대, 연료, 엔진, 트림 등급이 들어 있음
    model_group TEXT,              -- 모델 (쏘렌토, 그랜저 등)
    generation TEXT,               -- 세대+페이스리프트 (더 뉴 쏘렌토 (MQ4) 등)
    body TEXT,                     -- 경차, 소형차, 준중형차, 중형차, 대형차, SUV, RV, 스포츠카
    year INTEGER, first_reg TEXT, age REAL,
    mileage INTEGER,               -- km
    price REAL,                    -- 만원
    fair_price REAL,               -- 적정가(만원). 비슷한 차 기준 예측값
    price_ratio REAL,              -- price / fair_price
    fuel TEXT, transmission TEXT, displacement REAL, color TEXT,
    accident TEXT,                 -- 완전무사고, 단순교환무사고, 사고, NULL(정보 없음)
    my_damage REAL,                -- 내차 피해 보험 처리 횟수
    owner_changes REAL,            -- 소유자 수(1이면 1인 소유)
    usage_change INTEGER,          -- 렌트·영업 용도 이력 1/0, NULL(정보 없음)
    plate TEXT,
    previous_price REAL, first_seen_on TEXT, url TEXT, image_url TEXT,
    PRIMARY KEY (source, id)
)
"""

ACCIDENT_CODES = {"완전무사고": "no_accident", "단순교환무사고": "simple_repair", "사고": "accident"}
ACCIDENT_NAMES = {code: name for name, code in ACCIDENT_CODES.items()}

SORTS = {
    "recent": "first_seen_on IS NULL, first_seen_on DESC, image_url IS NULL",  # 같은 날 들어온 매물은 사진 있는 것부터
    "price_asc": "price IS NULL, price ASC",
    "price_desc": "price IS NULL, price DESC",
    "year_desc": "year IS NULL, year DESC, mileage ASC",
    "mileage_asc": "mileage IS NULL, mileage ASC",
}


def connect():
    """읽기 전용 연결."""
    con = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


def select(sql, params=()):
    """SELECT 한 문장만 실행한다. SQL 에이전트가 쓴 SQL도 이 함수로만 실행한다."""
    sql = sql.strip().rstrip(";")
    if not re.match(r"(?is)^\s*(select|with)\b", sql) or ";" in sql:
        raise ValueError("SELECT 한 문장만 실행할 수 있습니다.")
    with connect() as con:
        return [dict(row) for row in con.execute(sql, params)]


# 색상 이름 → 대표 색. 화면의 차 그림 색과 모델 대표 이미지를 고를 때 쓴다. 앞에서부터 찾는다
COLOR_GROUPS = [
    ("검정", ["검정", "블랙", "흑"]),
    ("회색", ["쥐색", "회색", "그레이", "그라파이트", "건메탈"]),
    ("은색", ["은색", "실버"]),
    ("남색", ["남색", "네이비"]),
    ("파랑", ["청색", "블루", "파랑", "하늘"]),
    ("빨강", ["빨강", "레드", "적색", "와인"]),
    ("흰색", ["흰", "화이트", "백색", "진주", "펄"]),
]


def color_group(color):
    for group, words in COLOR_GROUPS:
        if color and any(word in color for word in words):
            return group
    return None


@cache
def model_images():
    """{파일 이름(확장자 제외): 파일 이름}. 서버를 켤 때 한 번 읽는다."""
    if not MODEL_IMAGE_DIR.exists():
        return {}
    return {p.stem: p.name for p in MODEL_IMAGE_DIR.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")}


def listing_image(row, color):
    """(이미지 주소, 종류). 매물 사진 → 같은 모델·색 대표 이미지 → 같은 모델 대표 이미지 순."""
    if row["image_url"]:
        return row["image_url"], "photo"
    for stem in [f"{row['brand']}_{row['model_group']}_{color}", f"{row['brand']}_{row['model_group']}"]:
        if name := model_images().get(stem):
            return f"/images/models/{quote(name)}", "model"
    return None, None


def to_listing(row):
    """DB 행 → API Listing."""
    color = color_group(row["color"])
    image_url, image_type = listing_image(row, color)
    return {
        "source": row["source"],
        "id": row["id"],
        "name": row["name"],
        "brand": row["brand"],
        "model": row["model_group"],
        "trim": row["trim"],
        "body_type": row["body"],
        "year": row["year"],
        "mileage": row["mileage"],
        "fuel": row["fuel"],
        "price": row["price"],
        "previous_price": row["previous_price"],
        "accident": ACCIDENT_CODES.get(row["accident"]),
        "color": color,
        "first_seen_on": row["first_seen_on"],
        "url": row["url"],
        "image_url": image_url,
        "image_type": image_type,
    }


def key(row):
    return f"{row['source']}:{row['id']}"


def get_listing(source, listing_id):
    rows = select("SELECT * FROM listings WHERE source = ? AND id = ?", (source, listing_id))
    return rows[0] if rows else None


def filter_where(filters):
    """GET /listings와 상담 화면의 필터를 WHERE 절로 바꾼다. 같은 필드는 OR, 다른 필드는 AND."""
    where, params = [], []

    def any_of(column, values):
        where.append(f"{column} IN ({', '.join('?' * len(values))})")
        params.extend(values)

    if filters.q:
        where.append("REPLACE(LOWER(COALESCE(brand,'') || COALESCE(model_group,'') || COALESCE(name,'') || COALESCE(trim,'')), ' ', '') LIKE ?")
        params.append(f"%{filters.q.replace(' ', '').lower()}%")
    # 모델은 같은 제조사 안에서만 좁힌다: 현대·기아 + 기아:쏘렌토 → 기아는 쏘렌토만, 현대는 전체
    models = [m.split(":", 1) for m in filters.model if ":" in m]
    if filters.brand or models:
        parts = []
        model_brands = {b for b, _ in models}
        for b in filters.brand:
            if b not in model_brands:
                parts.append("brand = ?")
                params.append(b)
        for b, m in models:
            parts.append("(brand = ? AND model_group = ?)")
            params.extend([b, m])
        where.append(f"({' OR '.join(parts)})")
    if filters.body_type:
        any_of("body", filters.body_type)
    if filters.fuel:
        any_of("fuel", filters.fuel)
    if filters.accident:
        any_of("accident", [ACCIDENT_NAMES[a] for a in filters.accident])
    if filters.source:
        any_of("source", filters.source)
    for column, op, value in [("price", ">=", filters.price_min), ("price", "<=", filters.price_max),
                              ("year", ">=", filters.year_min), ("year", "<=", filters.year_max),
                              ("mileage", "<=", filters.mileage_max)]:
        if value is not None:
            where.append(f"{column} {op} ?")
            params.append(value)
    if filters.price_drop:
        where.append("previous_price > price")
    return (" WHERE " + " AND ".join(where)) if where else "", params


def search_listings(filters, sort="recent", limit=20, offset=0):
    where, params = filter_where(filters)
    total = select(f"SELECT COUNT(*) AS n FROM listings{where}", params)[0]["n"]
    rows = select(f"SELECT * FROM listings{where} ORDER BY {SORTS[sort]}, source, id LIMIT ? OFFSET ?", [*params, limit, offset])
    return [to_listing(r) for r in rows], total


def facets():
    def count(column):
        rows = select(f"SELECT {column} AS v, COUNT(*) AS n FROM listings WHERE {column} IS NOT NULL GROUP BY {column} ORDER BY n DESC")
        return [{"value": r["v"], "label": r["v"], "count": r["n"]} for r in rows]

    models = select("SELECT brand, model_group, COUNT(*) AS n, MAX(body) AS body, MIN(year) AS y0, MAX(year) AS y1, AVG(price) AS p "
                    "FROM listings WHERE model_group IS NOT NULL GROUP BY brand, model_group ORDER BY n DESC")
    accidents = select("SELECT accident, COUNT(*) AS n FROM listings WHERE accident IS NOT NULL GROUP BY accident")
    return {
        "brands": count("brand"),
        "models": [{"value": f"{r['brand']}:{r['model_group']}", "label": r["model_group"], "brand": r["brand"], "count": r["n"],
                    "body_type": r["body"], "year_min": r["y0"], "year_max": r["y1"], "avg_price": round(r["p"] or 0)} for r in models],
        "body_types": count("body"),
        "fuels": count("fuel"),
        "accidents": [{"value": ACCIDENT_CODES[r["accident"]], "label": r["accident"], "count": r["n"]} for r in accidents],
        "sources": count("source"),
        "years": [r["year"] for r in select("SELECT DISTINCT year FROM listings WHERE year IS NOT NULL ORDER BY year DESC")],
    }


def model_catalog(filters=None, price_limit=None):
    """모델 선정에 주는 모델 목록: 화면 필터와 가격 상한 안에서 모델마다 차종, 매물 수, 가격 범위."""
    where, params = filter_where(filters) if filters else ("", [])
    parts = [where[len(" WHERE "):]] if where else []
    parts.append("model_group IS NOT NULL")
    if price_limit:
        parts.append("price <= ?")
        params.append(price_limit)
    return select(f"""
        SELECT brand, model_group, MAX(body) AS body, COUNT(*) AS n,
               CAST(MIN(price) AS INT) AS price_min, CAST(AVG(price) AS INT) AS price_avg, MIN(year) AS year_min, MAX(year) AS year_max
        FROM listings WHERE {" AND ".join(parts)} GROUP BY brand, model_group ORDER BY n DESC
    """, params)
