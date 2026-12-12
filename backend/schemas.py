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


class Limits(BaseModel):
    """대화에서 말한 숫자 기준. 매물을 딱 자르지 않고 넘은 만큼 점수를 깎는다 (tools/limits.py). 말하지 않은 항목은 null."""

    mileage_max: int | None          # km
    year_min: int | None
    year_max: int | None


class Patch(BaseModel):
    """커뮤니케이터가 내는 니즈 상태 수정. 바뀐 종류는 라우터가 적용 전후를 비교해 정한다."""

    add_hard: list[str]              # 필수 조건 문장 ("국산차만", "트림 익스클루시브 이상", "가격 2,000은 절대 넘지 않게")
    remove_hard: list[int]           # 지울 필수 조건 id
    set_limits: Limits               # 숫자 기준 ("5만km 이하", "2021년 이후"). 바꾸지 않는 항목은 null
    clear_limits: list[Literal["mileage_max", "year_min", "year_max"]]  # 없애는 숫자 기준
    add_model_level: list[str]       # 점수 항목에 없는 선호 (승차감, 2열 공간, 크기)
    remove_model_level: list[int]
    add_listing_level: list[str]     # 점수 항목에 있는 선호 (연비, 연식, 주행거리, 무사고, 시세 대비)
    remove_listing_level: list[int]
    add_rejected: list[str]          # 거절한 매물 "source:id"
    budget_user: float | None        # 새로 말한 희망 가격. 그대로면 null
    add_notes: list[str]             # 재무 사정 (대출, 결혼·이사 예정 등)
    proceed: bool                    # 무리라는 판단을 듣고도 매물을 보겠다고 함
    decline_budget: bool             # 예산을 정하지 않겠다고 함


class CommunicatorOutput(BaseModel):
    intent: Literal["recommend", "model_question", "listing_question", "chat", "clarify"]
    patch: Patch
    target_model: str | None         # 모델 질문의 대상 모델
    target_topic: str | None         # 모델 질문의 주제 ("연비", "2열 공간")
    target_ranks: list[int]          # 매물 질문의 대상 추천 번호
    reply: str | None                # chat, clarify일 때 사용자에게 할 말


class FinancePlan(BaseModel):
    budget: float                    # 판단한 예산 (만원). unaffordable이면 먼저 보여 줄 가격대의 상한
    stance: Literal["raise", "keep", "lower", "unaffordable"]
    reason: str


class TakeHomeArgs(BaseModel):
    annual_salary: float


class MonthlyCostArgs(BaseModel):
    price: float
    cash: float
    months: int
    rate: float                      # 연 이율 (0.06 = 6%)


class PriceForMonthlyArgs(BaseModel):
    monthly_limit: float             # 할부 + 유지비 한도 (만원)
    cash: float
    months: int
    rate: float


class Clause(BaseModel):
    id: int                          # 필수 조건 id
    sql: str                         # 그 조건의 WHERE 조건식 (WHERE 키워드 없이)


class Clauses(BaseModel):
    plan: str
    clauses: list[Clause]


class ModelPick(BaseModel):
    model: str                       # model_group 이름
    evidence: str                    # 고른 근거


class Candidates(BaseModel):
    models: list[ModelPick]
    reason: str


class Suggestion(BaseModel):
    index: int                       # 조건을 하나씩 뺀 목록(without)에서의 위치
    label: str                       # 사용자에게 부를 짧은 이름 ("등급", "하이브리드", "완전무사고")


class NoteOutput(BaseModel):
    suggestions: list[Suggestion]    # 빼 보자고 제안할 조건. 제안할 순서대로 1~2개


class Answer(BaseModel):
    text: str


class ReviewSearchArgs(BaseModel):
    query: str                       # 찾을 내용 ("2열 공간 넓은 차", "고속도로 연비")
    model: str | None                # 모델 이름. 모르면 null


class SqlArgs(BaseModel):
    sql: str                         # listings 표를 조회하는 SELECT 한 문장


class Weights(BaseModel):
    """점수 항목의 중요도 (0~1)."""

    price: float
    value: float         # 시세 대비 싼 정도
    year: float
    mileage: float
    accident: float
    history: float       # 소유자 변경·렌트 이력
    fuel: float          # 연료 선호


class Criteria(BaseModel):
    weights: Weights
    prefer_fuels: list[str]
    avoid_fuels: list[str]
    reference_budget: float | None   # 가격 점수의 기준 예산. 없으면 null
    per_model_max: int               # 30대 안에서 한 모델의 최대 대수


class ShortlistOutput(BaseModel):
    criteria: Criteria
    reason: str


class Pick(BaseModel):
    key: str     # "source:id"
    reason: str


class RecommenderOutput(BaseModel):
    text: str
    picks: list[Pick]
