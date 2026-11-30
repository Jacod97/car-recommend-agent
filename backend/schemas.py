"""공용 데이터 형식. API 형식은 docs/api-spec.md를 따른다."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

CarType = Literal["light", "sedan", "suv"]
Usage = Literal["commute", "weekend", "family", "long_distance"]
AgeGroup = Literal["20s", "30s", "40s", "50s", "60s"]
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
    age_group: AgeGroup | None = None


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
    required: list[str]          # 필수 조건 문장 ("모델: 쏘나타 디 엣지", "국산차 제외"). SQL 에이전트가 SQL로 바꾼다
    model_level: list[str]       # 후보 모델을 고를 때 쓰는 니즈 (승차감, 실내 공간 등)
    weights: Weights
    price_target: float | None   # 희망 가격(만원). 설문 값이 있으면 그 값
    prefer_fuels: list[str]
    avoid_fuels: list[str]
    rejected: list[str]          # 거절한 매물 "source:id"
    summary: str                 # 니즈 한 줄 요약 (딜러·제목에 씀)


class SqlClause(BaseModel):
    condition: str  # 필수 조건 문장
    sql: str        # 그 조건의 WHERE 조건식 (WHERE 키워드 없이)


class SqlWhere(BaseModel):
    """SQL 에이전트가 필수 조건을 조건마다 바꾼 조건식. 코드가 AND로 잇는다."""

    plan: str
    clauses: list[SqlClause]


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
