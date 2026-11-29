"""GET /listings: 필터 조건으로 매물 DB를 바로 조회한다(db.py)."""

from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import ValidationError

from backend import db
from backend.api import ApiError
from backend.schemas import Filters, SortKey

router = APIRouter()


def make_filters(**values):
    try:
        filters = Filters(**values)
    except ValidationError as error:
        details = [{"field": ".".join(map(str, e["loc"])), "message": e["msg"]} for e in error.errors()]
        raise ApiError(422, "VALIDATION_ERROR", "요청 값을 확인해 주세요.", details)
    for low, high in [("price_min", "price_max"), ("year_min", "year_max")]:
        if getattr(filters, low) is not None and getattr(filters, high) is not None and getattr(filters, high) < getattr(filters, low):
            raise ApiError(422, "VALIDATION_ERROR", "요청 값을 확인해 주세요.", [{"field": high, "message": "상한은 하한 이상이어야 합니다."}])
    return filters


@router.get("/listings")
def get_listings(
    q: str | None = None,
    brand: Annotated[list[str], Query()] = [],
    model: Annotated[list[str], Query()] = [],
    body_type: Annotated[list[str], Query()] = [],
    fuel: Annotated[list[str], Query()] = [],
    accident: Annotated[list[str], Query()] = [],
    source: Annotated[list[str], Query()] = [],
    price_min: float | None = None,
    price_max: float | None = None,
    year_min: int | None = None,
    year_max: int | None = None,
    mileage_max: int | None = None,
    price_drop: bool = False,
    sort: SortKey = "recent",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    include_facets: bool = False,
):
    filters = make_filters(q=q, brand=brand, model=model, body_type=body_type, fuel=fuel, accident=accident, source=source,
                           price_min=price_min, price_max=price_max, year_min=year_min, year_max=year_max,
                           mileage_max=mileage_max, price_drop=price_drop)
    items, total = db.search_listings(filters, sort, limit, offset)
    response = {"items": items, "total": total, "limit": limit, "offset": offset}
    if include_facets:
        response["facets"] = db.facets()
    return response
