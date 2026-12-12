"""매물 DB(매물 표, 모델 표)와 리뷰 DB(리뷰 문단 표)의 표·열 정의와 조회. SELECT만 실행한다."""

import json
import re
import sqlite3
from functools import cache
from urllib.parse import quote

from backend.config import DB_PATH, MODEL_IMAGE_DIR, SEARCH_LIMIT

# 매물 표. scripts/preprocess/build.py가 data/cars_clean.csv로 만든다
LISTINGS_SCHEMA = """
CREATE TABLE listings (
    source TEXT NOT NULL,          -- hyundai, kia, heydealer, encar, kcar
    id TEXT NOT NULL,              -- 판매처 매물 ID
    brand TEXT, model TEXT,
    origin TEXT,                   -- 국산, 수입
    trim TEXT,                     -- 판매처마다 다름. 엔진(1.6 터보)만 있는 매물이 많고 등급(익스클루시브 등)은 name에 있음
    name TEXT,                     -- 판매처 표시 이름: 세대, 연료, 엔진, 트림 등급이 들어 있음
    model_group TEXT,              -- 모델 (쏘렌토, 그랜저 등)
    generation TEXT,               -- 세대+페이스리프트 (더 뉴 쏘렌토 (MQ4) 등)
    body TEXT,                     -- 경차, 소형차, 준중형차, 중형차, 대형차, SUV, RV, 스포츠카. 세단은 소형차~대형차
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

# 모델 표. scripts/preprocess/car_models.py의 사전으로 build.py가 만든다
MODELS_SCHEMA = """
CREATE TABLE models (
    model_group TEXT PRIMARY KEY,
    brand TEXT, origin TEXT, body TEXT,
    n INTEGER,                     -- 매물 수
    aliases TEXT                   -- 리뷰 글에서 이 모델을 찾을 표기. JSON 목록
)
"""

# 리뷰 문단 표 (data/reviews.db). scripts/preprocess/review_index.py가 만든다. 벡터는 같은 순서로 data/review_vectors.npy에 둔다
REVIEW_SCHEMA = """
CREATE TABLE chunks (
    id INTEGER PRIMARY KEY,        -- 벡터 파일의 행 번호
    post_id TEXT, source TEXT, title TEXT, url TEXT,
    kind TEXT,                     -- post(제목·본문 문단), comment(댓글)
    text TEXT,
    models TEXT,                   -- 모델 태그. '|쏘렌토|싼타페|' 형태
    recommends INTEGER, posted_at TEXT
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


def connect(path=DB_PATH):
    """읽기 전용 연결."""
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


def select(sql, params=(), path=DB_PATH):
    """SELECT 한 문장만 실행한다. 에이전트가 쓴 조건식과 SQL도 이 함수로만 실행한다."""
    sql = sql.strip().rstrip(";")
    if not re.match(r"(?is)^\s*(select|with)\b", sql) or ";" in sql:
        raise ValueError("SELECT 한 문장만 실행할 수 있습니다.")
    with connect(path) as con:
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


def get_by_keys(keys):
    """{"source:id": 행}. 없는 key는 빠진다."""
    pairs = [k.split(":", 1) for k in keys if ":" in k]
    if not pairs:
        return {}
    where = " OR ".join("(source = ? AND id = ?)" for _ in pairs)
    return {key(r): r for r in select(f"SELECT * FROM listings WHERE {where}", [v for p in pairs for v in p])}


def filter_parts(filters):
    """화면 필터 → (조건식 목록, 매개변수). 같은 필드는 OR, 다른 필드는 AND."""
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
    return where, params


def filter_where(filters):
    where, params = filter_parts(filters)
    return (" WHERE " + " AND ".join(where)) if where else "", params


UNSAFE = re.compile(r"--|/\*|;|\b(attach|pragma|insert|update|delete|drop|create|alter|replace\s+into)\b", re.I)


def check_fragment(sql):
    """에이전트가 쓴 WHERE 조건식을 검사한다. 괄호가 짝이 맞아야 AND로 이을 때 다른 조건을 무너뜨리지 않는다."""
    sql = re.sub(r"(?is)^\s*where\s+", "", (sql or "").strip())
    if not sql:
        raise ValueError("조건식이 비어 있습니다.")
    if UNSAFE.search(sql):
        raise ValueError("주석, 세미콜론, 수정 문장은 쓸 수 없습니다.")
    depth = 0
    for ch in re.sub(r"'(?:[^']|'')*'", "''", sql):  # 따옴표 안의 괄호는 세지 않는다
        depth += {"(": 1, ")": -1}.get(ch, 0)
        if depth < 0:
            raise ValueError("괄호 짝이 맞지 않습니다.")
    if depth:
        raise ValueError("괄호 짝이 맞지 않습니다.")
    return sql


def assemble(filters=None, conditions=(), models=(), price_limit=None, rejected=(), limits=()):
    """검색 조건 합치기: 화면 필터 + 필수 조건의 조건식 + 넓힌 숫자 기준 + 후보 모델 + 검색 예산 + 거절 매물 제외. (WHERE 절, 매개변수).
    limits: tools/limits.py가 만든 조건식. 필수 조건을 하나씩 빼 볼 때도 그대로 남도록 conditions와 따로 받는다."""
    parts, params = filter_parts(filters) if filters else ([], [])
    parts = list(parts)
    parts += [f"({check_fragment(sql)})" for sql in [*conditions, *limits]]
    if models:
        parts.append(f"model_group IN ({', '.join('?' * len(models))})")
        params.extend(models)
    if price_limit:
        parts.append("price <= ?")
        params.append(price_limit)
    if rejected:
        parts.append(f"source || ':' || id NOT IN ({', '.join('?' * len(rejected))})")
        params.extend(rejected)
    return (" WHERE " + " AND ".join(parts)) if parts else "", params


def count(where, params=()):
    return select(f"SELECT COUNT(*) AS n FROM listings{where}", params)[0]["n"]


def find(where, params=(), limit=SEARCH_LIMIT):
    return select(f"SELECT * FROM listings{where} ORDER BY source, id LIMIT {int(limit)}", params)


def catalog(where, params=()):
    """조건에 맞는 매물을 모델별로 묶는다: 차종, 국산·수입, 매물 수, 가격·연식 범위."""
    return select(f"""
        SELECT model_group AS model, brand, origin, MAX(body) AS body, COUNT(*) AS n,
               CAST(MIN(price) AS INT) AS price_min, CAST(AVG(price) AS INT) AS price_avg, MIN(year) AS year_min, MAX(year) AS year_max
        FROM listings{where}{' AND' if where else ' WHERE'} model_group IS NOT NULL
        GROUP BY model_group ORDER BY n DESC
    """, params)


def run_query(sql, limit=30):
    """질문 모드의 SQL. SELECT 한 문장을 감싸 행 수를 제한한다."""
    sql = sql.strip().rstrip(";")
    if UNSAFE.search(sql):
        raise ValueError("주석, 세미콜론, 수정 문장은 쓸 수 없습니다.")
    rows = select(f"SELECT * FROM ({sql}) LIMIT {int(limit) + 1}")
    return {"rows": len(rows[:limit]), "more": len(rows) > limit, "data": rows[:limit]}


def search_listings(filters, sort="recent", limit=20, offset=0):
    where, params = filter_where(filters)
    total = select(f"SELECT COUNT(*) AS n FROM listings{where}", params)[0]["n"]
    rows = select(f"SELECT * FROM listings{where} ORDER BY {SORTS[sort]}, source, id LIMIT ? OFFSET ?", [*params, limit, offset])
    return [to_listing(r) for r in rows], total


def facets():
    def count_by(column):
        rows = select(f"SELECT {column} AS v, COUNT(*) AS n FROM listings WHERE {column} IS NOT NULL GROUP BY {column} ORDER BY n DESC")
        return [{"value": r["v"], "label": r["v"], "count": r["n"]} for r in rows]

    models = select("SELECT brand, model_group, COUNT(*) AS n, MAX(body) AS body, MIN(year) AS y0, MAX(year) AS y1, AVG(price) AS p "
                    "FROM listings WHERE model_group IS NOT NULL GROUP BY brand, model_group ORDER BY n DESC")
    accidents = select("SELECT accident, COUNT(*) AS n FROM listings WHERE accident IS NOT NULL GROUP BY accident")
    return {
        "brands": count_by("brand"),
        "models": [{"value": f"{r['brand']}:{r['model_group']}", "label": r["model_group"], "brand": r["brand"], "count": r["n"],
                    "body_type": r["body"], "year_min": r["y0"], "year_max": r["y1"], "avg_price": round(r["p"] or 0)} for r in models],
        "body_types": count_by("body"),
        "fuels": count_by("fuel"),
        "accidents": [{"value": ACCIDENT_CODES[r["accident"]], "label": r["accident"], "count": r["n"]} for r in accidents],
        "sources": count_by("source"),
        "years": [r["year"] for r in select("SELECT DISTINCT year FROM listings WHERE year IS NOT NULL ORDER BY year DESC")],
    }


@cache
def column_values():
    """에이전트가 값 표기를 맞추도록 주는 열별 실제 값. 색은 많은 순 40개."""
    def values(column, limit=100):
        return [r["v"] for r in select(f"SELECT {column} AS v, COUNT(*) AS n FROM listings WHERE {column} IS NOT NULL "
                                       f"GROUP BY {column} ORDER BY n DESC LIMIT {limit}")]
    years = select("SELECT MIN(year) AS low, MAX(year) AS high FROM listings")[0]
    return {"brand": values("brand"), "origin": values("origin"), "body": values("body"), "fuel": values("fuel"),
            "accident": values("accident"), "transmission": values("transmission"), "color": values("color", 40),
            "year": [years["low"], years["high"]]}


@cache
def models():
    """{모델 이름: {brand, origin, body, n, aliases}}."""
    return {r["model_group"]: {**r, "aliases": json.loads(r["aliases"] or "[]")} for r in select("SELECT * FROM models")}


def resolve_model(name):
    """사용자나 에이전트가 쓴 모델 이름("쏘렌토 하이브리드", "펠리세이드") → 모델 표의 이름. 못 찾으면 None."""
    if not name:
        return None
    text = name.replace(" ", "").replace("-", "").lower()
    best = None
    for model, info in models().items():
        for alias in info["aliases"]:
            a = alias.replace(" ", "").replace("-", "").lower()
            if a and a in text and (best is None or len(a) > best[0]):
                best = (len(a), model)
    return best[1] if best else None
