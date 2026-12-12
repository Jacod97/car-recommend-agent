"""숫자 기준 도구: 가격·연식·주행거리 기준을 넓게 본다. LLM 없이 코드로 계산한다.

기준은 화면 필터의 숫자 항목과 대화에서 말한 숫자 기준을 합친 것이다(같은 항목이면 대화 쪽).
검색은 허용 범위(config.SOFT_LIMIT_TOLERANCE)까지 넓혀서 하고, 점수는 기준을 넘은 만큼 깎는다.
"""

from backend.config import SOFT_LIMIT_PENALTY, SOFT_LIMIT_TOLERANCE

# 기준 이름 → (열, 기준이 하한인지 상한인지)
FIELDS = {
    "price_min": ("price", "min"),
    "price_max": ("price", "max"),
    "year_min": ("year", "min"),
    "year_max": ("year", "max"),
    "mileage_max": ("mileage", "max"),
}
CHAT_FIELDS = ["mileage_max", "year_min", "year_max"]  # 대화에서 받는 숫자 기준. 가격은 희망 가격(budget.user)으로 받는다


def merge(filters, chat_limits):
    """화면 필터의 숫자 항목 + 대화에서 말한 숫자 기준. {기준 이름: 값}"""
    merged = {name: filters[name] for name in FIELDS if (filters or {}).get(name) is not None}
    merged.update({name: value for name, value in (chat_limits or {}).items() if value is not None})
    return merged


def _allowed(column, limit):
    """기준에서 허용하는 만큼 (연식은 햇수, 나머지는 기준 × 비율)."""
    tolerance = SOFT_LIMIT_TOLERANCE[column]
    return tolerance if column == "year" else limit * tolerance


def search_conditions(limits):
    """넓힌 검색 조건식 목록. 예: 주행거리 5만km 이하 → "mileage <= 60000"."""
    conditions = []
    for name, limit in limits.items():
        column, side = FIELDS[name]
        bound = limit - _allowed(column, limit) if side == "min" else limit + _allowed(column, limit)
        conditions.append(f"{column} {'>=' if side == 'min' else '<='} {round(bound)}")
    return conditions


def excess(row, limits):
    """기준을 넘은 항목. [{name, column, limit, value, over, ratio}] ratio는 허용 끝이 1."""
    items = []
    for name, limit in limits.items():
        column, side = FIELDS[name]
        value = row.get(column)
        if value is None:
            continue
        over = value - limit if side == "max" else limit - value
        if over > 0:
            ratio = min(1.0, over / _allowed(column, limit)) if _allowed(column, limit) else 1.0
            items.append({"name": name, "column": column, "limit": limit, "value": value, "over": over, "ratio": ratio})
    return items


def penalty(row, limits):
    """점수에서 깎을 값. 넘은 항목마다 넘은 정도만큼 (허용 끝이면 SOFT_LIMIT_PENALTY)."""
    return SOFT_LIMIT_PENALTY * sum(item["ratio"] for item in excess(row, limits))
