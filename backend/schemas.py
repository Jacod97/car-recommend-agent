"""공용 데이터 형식. API 형식은 docs/api-spec.md를 따른다."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

CarType = Literal["light", "sedan", "suv"]
Usage = Literal["commute", "weekend", "family", "long_distance"]
Source = Literal["hyundai", "kia", "heydealer", "encar", "kcar"]
Accident = Literal["no_accident", "simple_repair", "accident"]
SortKey = Literal["recent", "price_asc", "price_desc", "year_desc", "mileage_asc"]


# API 요청


class Profile(BaseModel):
    """상담 시작 설문. 모두 선택, 금액은 만원."""

    price: float | None = Field(None, ge=0)
    annual_salary: float | None = Field(None, ge=0)
    fixed_expense_monthly: float | None = Field(None, ge=0)
    cash: float | None = Field(None, ge=0)
    car_types: list[CarType] = []
    usages: list[Usage] = []


class Filters(BaseModel):
    q: str | None = Field(None, min_length=1, max_length=100)
    brand: list[str] = []
    model: list[str] = []  # "제조사:모델"
    body_type: list[str] = []
    fuel: list[str] = []
    accident: list[Accident] = []
    source: list[Source] = []
    price_min: float | None = Field(None, ge=0)
    price_max: float | None = Field(None, ge=0)
    year_min: int | None = Field(None, ge=1000, le=9999)
    year_max: int | None = Field(None, ge=1000, le=9999)
    mileage_max: int | None = Field(None, ge=0)
    price_drop: bool = False


class ListingRef(BaseModel):
    source: Source
    id: str


class ChatRequest(BaseModel):
    session_id: UUID | None = None
    message: str | None = None
    profile: Profile | None = None
    filters: Filters | None = None
    selected_listing: ListingRef | None = None

    @field_validator("message")
    @classmethod
    def check_message(cls, value):
        if value is None:
            return None
        value = value.strip()
        if not 1 <= len(value) <= 2000:
            raise ValueError("메시지는 앞뒤 공백을 뺀 1~2,000자여야 합니다.")
        return value


# 에이전트 출력 (LLM 구조화 출력. 기본값 없이 모든 필드를 채우게 한다)


class Required(BaseModel):
    """필수 조건: 매물을 거르는 강한 제약. 사용자가 분명히 말한 것만 넣는다."""

    body_types: list[str]      # 매물 차종(경차, 소형차, 준중형차, 중형차, 대형차, SUV, RV)
    exclude_fuels: list[str]
    no_accident: bool
    max_mileage: int | None
    min_year: int | None


class Weights(BaseModel):
    """매물 수준 니즈의 중요도 (0~1)."""

    price: float
    value: float         # 시세 대비 싼 정도
    year: float
    mileage: float
    accident: float
    history: float       # 소유자 변경·렌트 이력
    fuel: float          # 연료 선호


class Needs(BaseModel):
    required: Required
    model_level: list[str]       # 후보 모델을 고를 때 쓰는 니즈 (승차감, 실내 공간 등)
    weights: Weights
    price_target: float | None   # 희망 가격(만원). 설문 값이 있으면 그 값
    prefer_fuels: list[str]
    avoid_fuels: list[str]
    rejected: list[str]          # 거절한 매물 "source:id"
    summary: str                 # 니즈 한 줄 요약 (딜러·제목에 씀)


class Candidates(BaseModel):
    models: list[str]  # model_group 이름
    reason: str


class DealerPick(BaseModel):
    key: str     # "source:id"
    reason: str


class DealerOutput(BaseModel):
    text: str
    picks: list[DealerPick]


class Route(BaseModel):
    """오케스트레이터의 분류."""

    kind: Literal["recommend", "feedback", "listing_question", "model_question", "chat"]
    rank: int | None   # "2번 차"처럼 추천 순위를 가리키면 그 번호
    model: str | None  # 모델 질문의 대상 모델
    topic: str | None  # 모델 질문의 주제 (연비, 고장 등)
