# 차 뭐사징? API 명세서

구현 전 초안 · 2026-11-29

화면 흐름은 [목업](mockup.md), 상담 흐름은 [에이전트 설계](agent-design.md)를 따른다.

## `GET /listings`

홈과 내차사기 화면에서 통합 매물과 필터 선택지를 조회한다. 서버는 검색 조건으로 통합 매물 DB를 직접 조회한다.

### 요청

#### 검색 필터

모든 필터는 선택 사항이다. 다중 값은 `brand=현대&brand=기아`처럼 쿼리 키를 반복해서 보낸다.

| 쿼리 | 형식 | 설명 |
|---|---|---|
| `q` | 문자열, 1~100자 | 제조사·모델·등급·트림을 합쳐 공백과 영문 대소문자를 무시한 부분 일치 검색 |
| `brand` | 문자열, 다중 | 정규화된 제조사명 |
| `model` | `제조사:모델`, 다중 | 예를 들어 `기아:쏘렌토`. 필터 선택지의 `value`를 사용한다 |
| `body_type`, `fuel` | 문자열, 각각 다중 | 차종과 연료. 필터 선택지의 `value`를 사용한다 |
| `accident` | 열거형, 다중 | `no_accident`(무사고), `simple_repair`(단순수리), `accident`(사고) |
| `source` | 열거형, 다중 | [판매처 코드](#listing) |
| `price_min`, `price_max` | 0 이상 숫자 | 가격 범위, 양끝 포함 |
| `year_min`, `year_max` | 네 자리 정수 | 연식 범위, 양끝 포함 |
| `mileage_max` | 0 이상 정수 | 주행거리 상한, 상한 포함 |
| `price_drop` | 불리언, 기본 `false` | `true`이면 확인된 이전 가격이 현재가보다 높은 매물만 조회 |

#### 정렬, 페이지, 필터 선택지

| 쿼리 | 형식 | 설명 |
|---|---|---|
| `sort` | 열거형, 기본 `recent` | `recent`, `price_asc`, `price_desc`, `year_desc`, `mileage_asc` |
| `limit` | 정수, 1~100, 기본 20 | 최대 반환 건수 |
| `offset` | 정수, 0 이상, 기본 0 | 결과에서 먼저 건너뛸 건수 |
| `include_facets` | 불리언, 기본 `false` | `true`이면 필터 선택지와 선택지별 매물 대수 포함 |

요청 예시 (한글은 전송 시 URL 인코딩)

```http
GET /listings?brand=기아&model=기아:쏘렌토&year_min=2021&price_max=3500&sort=price_asc&limit=1
```

### 응답

`200 OK`

| 필드 | 형식 | 설명 |
|---|---|---|
| `items` | [`Listing`](#listing) 배열 | 현재 페이지에 표시할 매물 |
| `total` | 정수 | 페이지를 자르기 전 필터 일치 건수 |
| `limit`, `offset` | 정수 | 응답에 적용한 페이지 크기와 시작 위치 |
| `facets` | 객체, 선택 | `include_facets=true`로 요청하면 포함 |

`facets`에는 `brands`, `models`, `body_types`, `fuels`, `accidents`, `sources` 배열과 `years`(정수 배열)를 담는다. `years` 외의 선택지는 `{ "value": "기아", "label": "기아", "count": 42 }` 형태이며 대수는 현재 통합 목록 전체를 기준으로 센다. `models` 원소에는 `brand`, `body_type`, `year_min`, `year_max`, `avg_price`(만원)가 추가된다. 예를 들어 `value`는 `기아:쏘렌토`, `label`은 `쏘렌토`다.

```json
{
  "items": [
    {
      "source": "kcar",
      "id": "EC00000001",
      "name": "기아 쏘렌토 1.6 하이브리드 시그니처",
      "brand": "기아",
      "model": "쏘렌토",
      "trim": "1.6 하이브리드 시그니처",
      "body_type": "SUV",
      "year": 2022,
      "mileage": 42000,
      "fuel": "하이브리드",
      "price": 3290,
      "previous_price": 3390,
      "accident": "no_accident",
      "first_seen_on": "2026-11-29",
      "url": "https://www.kcar.com/bc/detail/carInfoDtl?i_sCarCd=EC00000001",
      "image_url": null,
      "image_type": null
    }
  ],
  "total": 14,
  "limit": 1,
  "offset": 0
}
```

### 동작 규칙

- 같은 필드의 값은 OR, 서로 다른 필드는 AND로 적용한다. `brand=현대&brand=기아&model=기아:쏘렌토`는 현대 전체와 기아 쏘렌토를 조회한다. 제조사를 생략하면 지정한 모델만 조회한다.
- 범위 또는 사고 분류 조건에 필요한 값이 `null`인 매물은 해당 조건에서 제외된다. 필터를 모두 만족하는 매물이 없으면 `200 OK`와 `items: []`, `total: 0`을 반환한다.
- `recent`는 `first_seen_on`의 내림차순이다. `year_desc`에서 같은 연식은 주행거리 오름차순이다. 정렬값이 `null`인 항목은 뒤에 놓고, 남은 동률은 `source`, `id` 오름차순으로 정리한다.

### 오류

| HTTP | `error.code` | 발생 조건 |
|---|---|---|
| `422` | `VALIDATION_ERROR` | 쿼리 형식·범위 오류, 하한보다 작은 상한, 선택한 제조사 범위 밖의 모델 |
| `503` | `SERVICE_UNAVAILABLE` | 매물 DB를 일시적으로 사용할 수 없음 |
| `500` | `INTERNAL_ERROR` | 예상하지 못한 서버 오류 |

## `POST /chat`

새 상담을 시작하거나 기존 상담에 메시지를 보낸다. 한 요청의 응답에 추가 질문, 답변 또는 추천을 담는다.

### 요청

기존 상담을 이어갈 때는 [`chat_owner`](#상담-쿠키) 쿠키를 함께 보낸다.

| 본문 필드 | 형식 | 설명 |
|---|---|---|
| `session_id` | UUID 문자열 또는 `null` | 생략하거나 `null`이면 새 상담. 기존 값이면 그 상담을 이어간다 |
| `message` | 문자열 또는 `null` | 앞뒤 공백을 없앤 뒤 1~2,000자. 새 상담을 설문만으로 시작할 때, 기존 상담에서 조건(`filters`)만 바꿔 바로 다시 추천받을 때는 생략할 수 있다 |
| `profile` | [`Profile`](#profile), 선택 | 상담 시작 설문의 답. 보내면 저장된 설문을 통째로 교체한다 |
| `filters` | 객체, 선택 | [검색 필터](#검색-필터)의 키와 검증 규칙을 사용하고 다중 값은 JSON 배열로 보낸다 |
| `selected_listing` | `{ "source": string, "id": string }`, 선택 | 매물 카드에서 시작한 질문의 대상 |

```json
{
  "message": "이 중에 아이 둘이랑 장거리 다니기 좋은 차를 골라줘",
  "filters": {
    "body_type": ["SUV", "RV"],
    "price_max": 3500
  }
}
```

설문으로 새 상담을 시작하는 요청 예시

```json
{
  "profile": {"price": 2700, "annual_salary": 4800, "fixed_expense_monthly": 60, "cash": 500, "car_types": ["sedan"], "usages": ["commute"]}
}
```

### 응답

`200 OK`

| 필드 | 형식 | 설명 |
|---|---|---|
| `session` | [`SessionSummary`](#sessionsummary) | 상담 ID, 제목, 마지막 갱신 시각 |
| `filters` | 객체 | 이번 메시지 처리 후 저장된 검색 필터 |
| `reply` | [`AssistantMessage`](#assistantmessage) | 답변 본문과 추천, 인용 출처 |

익명 사용자의 첫 상담 성공 시 응답의 `Set-Cookie`로 [`chat_owner`](#상담-쿠키)를 발급한다.

```json
{
  "session": {
    "session_id": "b9bfc6d5-fc77-45e3-9ced-9e52099d0564",
    "title": "가족용 SUV·RV 상담",
    "updated_at": "2026-11-29T09:00:02Z"
  },
  "filters": {"body_type": ["SUV", "RV"], "price_max": 3500},
  "reply": {
    "message_id": "f04af9c7-d619-4455-932d-94eba15d3372",
    "role": "assistant",
    "text": "주말 장거리가 중심이군요. 주로 몇 명이 함께 타나요?",
    "created_at": "2026-11-29T09:00:02Z",
    "type": "clarification",
    "recommendations": [],
    "citations": []
  }
}
```

### 동작 규칙

- 새 상담에는 `message`와 `profile` 중 하나 이상이 있어야 한다. 설문을 건너뛰면 `profile: {}`을 보낸다.
- 기존 상담은 `filters`만 보내도 된다. 바뀐 조건으로 바로 다시 추천한다(`type: "recommendation"`).
- 가격·연식·주행거리 조건은 추천에서 딱 자르지 않는다. 조금 넘는 좋은 매물도 추천하고, 넘은 항목을 `Recommendation.exceeds`로 알린다. `GET /listings`는 조건대로 자른다.
- `profile`을 보낸 턴은 추가 질문 없이 추천(`type: "recommendation"`)을 반환한다. 생략하면 저장된 설문을 그대로 쓴다.
- 요청에 담긴 `filters`는 저장된 조건을 통째로 교체한다. `{}`를 보내면 조건을 모두 지운다. 생략하면 기존 상담은 저장된 조건을 쓰고, 새 상담은 `{}`로 시작한다.
- “이 중에 뭐가 좋아?”는 저장된 검색 조건에 맞는 매물을 비교한다. “2번 차”는 상담에 저장된 추천 순위로 대상을 찾는다.
- 추천 응답은 현재 추천을 교체한다. 추가 질문과 일반 답변은 현재 추천을 유지한다. 검색 조건을 바꾸면 현재 추천을 비우고, 같은 턴에 새 추천이 반환되면 그 결과를 반영한다. 이전 메시지에 담긴 추천은 상담 이력에서 조회할 수 있다.
- 메시지와 조건 변경은 처리에 성공한 턴에서만 함께 저장한다. 프런트엔드는 같은 상담에서 한 번에 한 요청을 보낸다. 기존 상담의 응답을 받기 전에 연결이 끊기면 상담 이력에서 해당 메시지를 확인한다.

### 오류

| HTTP | `error.code` | 발생 조건 |
|---|---|---|
| `422` | `VALIDATION_ERROR` | 본문 타입·범위 오류, 새 상담에 `message`와 `profile`이 모두 없음, 기존 상담에 `message`·`profile`·`filters`가 모두 없음, 공백뿐인 메시지, 잘못된 매물 식별자 |
| `404` | `SESSION_NOT_FOUND` | 상담이 없거나 현재 사용자 소유가 아님 |
| `404` | `LISTING_NOT_FOUND` | `selected_listing`이 가리키는 매물이 없음 |
| `409` | `TURN_IN_PROGRESS` | 같은 상담의 직전 메시지를 처리 중 |
| `503` | `SERVICE_UNAVAILABLE` | 매물 DB 또는 이번 턴에 필요한 에이전트를 일시적으로 사용할 수 없음 |
| `500` | `INTERNAL_ERROR` | 예상하지 못한 서버 오류 |

## `POST /chat/stream`

`POST /chat`과 요청·처리·오류가 같다. 응답은 `text/event-stream`이며 에이전트가 지금 하는 일을 먼저 보내고 마지막에 답변을 보낸다. 화면은 답을 기다리는 동안 진행 단계를 보여 준다.

| 이벤트 | `data` |
|---|---|
| `progress` | `{ "text": "후보 모델을 선정하고 있습니다" }`. 단계마다 한 번 |
| `reply` | `POST /chat`의 `200` 응답 본문과 같음. 마지막 이벤트 |
| `error` | 오류 본문. 처리 중 실패하면 `reply` 대신 마지막에 보냄 |

요청 검사 오류(`422`, `404`, `409`)는 스트림을 열기 전에 일반 오류 응답으로 보낸다.

## `GET /chat/sessions`

AI 상담 화면의 사이드바에 표시할 상담 목록을 가져온다.

### 요청

이전에 발급받은 [`chat_owner`](#상담-쿠키) 쿠키를 보낸다.

| 쿼리 | 형식 | 설명 |
|---|---|---|
| `limit` | 정수, 1~100, 기본 20 | 최대 반환 건수 |
| `offset` | 정수, 0 이상, 기본 0 | 결과에서 먼저 건너뛸 건수 |

```http
GET /chat/sessions?limit=20&offset=0
```

### 응답

`200 OK`

| 필드 | 형식 | 설명 |
|---|---|---|
| `items` | [`SessionSummary`](#sessionsummary) 배열 | 현재 페이지의 상담 목록 |
| `total` | 정수 | 페이지를 자르기 전 현재 사용자의 상담 건수 |
| `limit`, `offset` | 정수 | 응답에 적용한 페이지 크기와 시작 위치 |

```json
{
  "items": [
    {
      "session_id": "b9bfc6d5-fc77-45e3-9ced-9e52099d0564",
      "title": "가족용 SUV·RV 상담",
      "updated_at": "2026-11-29T09:00:02Z"
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

### 동작 규칙

상담은 `updated_at` 내림차순으로 정렬하며, 동률은 `session_id` 오름차순으로 정리한다. 쿠키가 없거나 저장된 상담이 없으면 `items: []`, `total: 0`을 반환한다.

### 오류

| HTTP | `error.code` | 발생 조건 |
|---|---|---|
| `422` | `VALIDATION_ERROR` | `limit` 또는 `offset` 형식·범위 오류 |
| `500` | `INTERNAL_ERROR` | 예상하지 못한 서버 오류 |

## `GET /chat/sessions/{session_id}`

기존 상담을 열었을 때 대화와 매물 패널을 복원한다.

### 요청

이전에 발급받은 [`chat_owner`](#상담-쿠키) 쿠키를 보낸다.

| 경로 매개변수 | 형식 | 설명 |
|---|---|---|
| `session_id` | UUID 문자열, 필수 | 열려는 상담의 ID |

```http
GET /chat/sessions/b9bfc6d5-fc77-45e3-9ced-9e52099d0564
```

### 응답

`200 OK`

| 필드 | 형식 | 설명 |
|---|---|---|
| `session` | [`SessionSummary`](#sessionsummary) | 상담 ID, 제목, 마지막 갱신 시각 |
| `filters` | 객체 | 현재 저장된 검색 필터 |
| `profile` | [`Profile`](#profile) | 저장된 설문. 설문을 하지 않았으면 `{}` |
| `active_recommendations` | [`Recommendation`](#recommendation) 배열 | 매물 패널에 표시할 현재 추천 |
| `messages` | [`UserMessage`](#usermessage) 또는 [`AssistantMessage`](#assistantmessage) 배열 | 저장된 대화 |

```json
{
  "session": {
    "session_id": "b9bfc6d5-fc77-45e3-9ced-9e52099d0564",
    "title": "가족용 SUV·RV 상담",
    "updated_at": "2026-11-29T09:00:02Z"
  },
  "filters": {"body_type": ["SUV", "RV"], "price_max": 3500},
  "profile": {},
  "active_recommendations": [],
  "messages": [
    {
      "message_id": "7cf802c7-2ed6-401e-bf49-96db26274d62",
      "role": "user",
      "text": "이 중에 아이 둘이랑 장거리 다니기 좋은 차를 골라줘",
      "created_at": "2026-11-29T09:00:00Z"
    },
    {
      "message_id": "f04af9c7-d619-4455-932d-94eba15d3372",
      "role": "assistant",
      "text": "주말 장거리가 중심이군요. 주로 몇 명이 함께 타나요?",
      "created_at": "2026-11-29T09:00:02Z",
      "type": "clarification",
      "recommendations": [],
      "citations": []
    }
  ]
}
```

### 동작 규칙

메시지는 대화 순서대로 반환한다. 현재 추천은 `active_recommendations`에서, 과거 추천은 해당 답변의 `recommendations`에서 조회한다.

### 오류

| HTTP | `error.code` | 발생 조건 |
|---|---|---|
| `422` | `VALIDATION_ERROR` | `session_id` 형식 오류 |
| `404` | `SESSION_NOT_FOUND` | 상담이 없거나 현재 사용자 소유가 아님 |
| `500` | `INTERNAL_ERROR` | 예상하지 못한 서버 오류 |

## 공통 형식

### 전송 규칙

- 경로는 API 서버 루트 기준이다. 본문과 응답은 UTF-8 JSON이며 `Content-Type`은 `application/json`이다.
- 가격은 만원, 주행거리는 km, 연식은 네 자리 정수다. 시각은 UTC ISO 8601, 날짜는 `YYYY-MM-DD`로 보낸다.
- 결과가 없는 배열은 `[]`로 반환한다.

### 상담 쿠키

`chat_owner`는 서버가 발급한 익명 사용자 식별자다. `Path=/chat`, `HttpOnly`, `SameSite=Lax`를 적용하고 HTTPS에서는 `Secure`를 추가한다. 상담 경로의 응답에는 `Cache-Control: no-store`를 적용한다.

### 데이터 모델

#### `Listing`

매물의 고유 식별자는 `source`와 `id`의 조합이다. 다음 키는 항상 포함하며, 판매처·ID 외에 확인되지 않은 값은 `null`로 반환한다.

| 필드 | 형식 | 설명 |
|---|---|---|
| `source` | 열거형 | `hyundai`(현대 인증중고차), `kia`(기아 인증중고차), `heydealer`, `encar`, `kcar` |
| `id` | 문자열 | 판매처가 발급한 매물 ID |
| `name`, `brand`, `model`, `trim` | 문자열 또는 `null` | 표시용 차량명, 제조사, 모델, 트림 |
| `body_type`, `fuel` | 문자열 또는 `null` | 차종과 연료 |
| `year`, `mileage` | 정수 또는 `null` | 연식과 주행거리 |
| `price`, `previous_price` | 숫자 또는 `null` | 현재가와 판매처 표기 또는 이전 수집에서 확인한 가격 |
| `accident` | 열거형 또는 `null` | `no_accident`, `simple_repair`, `accident` 중 하나 |
| `first_seen_on` | 날짜 문자열 또는 `null` | 통합 데이터에서 처음 확인한 날짜 |
| `color` | 문자열 또는 `null` | 대표 색: 흰색, 검정, 회색, 은색, 남색, 파랑, 빨강. 판매처 색 이름을 묶은 값 |
| `url`, `image_url` | 문자열 또는 `null` | 판매처 매물 주소와 표시할 이미지 주소. 이미지는 매물 사진, 없으면 같은 모델·색의 대표 이미지(`/images/models/...`) |
| `image_type` | `photo`, `model`, `null` | `photo`는 실제 매물 사진, `model`은 모델 대표 이미지(화면에 "대표 이미지"로 표시) |

#### `Profile`

상담 시작 설문의 답이다. 모든 필드는 선택이며 금액은 만원이다. 답하지 않은 항목은 생략하거나 `null` 또는 빈 배열로 보낸다.

| 필드 | 형식 | 설명 |
|---|---|---|
| `price` | 0 이상 숫자 또는 `null` | 희망 가격. 추천은 이 값의 1.2배까지 찾고, 넘는 매물은 점수에서 깎는다 |
| `annual_salary` | 0 이상 숫자 또는 `null` | 연봉 |
| `fixed_expense_monthly` | 0 이상 숫자 또는 `null` | 월 고정 지출 (월세·통신비 등) |
| `cash` | 0 이상 숫자 또는 `null` | 차에 쓸 수 있는 현금(선수금). 차값과의 차액은 할부로 계산한다 |
| `car_types` | 열거형 배열 | `light`(경차), `sedan`(세단), `suv`(SUV). 빈 배열이면 전체 |
| `usages` | 열거형 배열 | `commute`(출퇴근), `weekend`(주말 여가), `family`(가족 이동), `long_distance`(장거리 운행) |
| `age_group` | 열거형 또는 `null` | `20s`, `30s`, `40s`, `50s`, `60s`(60대 이상). 니즈 분석이 모델 수준 니즈에 참고로 반영 |

#### `SessionSummary`

| 필드 | 형식 | 설명 |
|---|---|---|
| `session_id` | UUID 문자열 | 상담 ID |
| `title` | 문자열 | 목록에 표시할 상담 제목 |
| `updated_at` | 시각 문자열 | 마지막으로 갱신한 시각 |

#### `UserMessage`

`message_id`(UUID 문자열), `role`(`user`), `text`(메시지 문자열), `created_at`(시각 문자열)을 포함한다.

#### `AssistantMessage`

사용자 메시지와 동일한 `message_id`, `text`, `created_at` 형식을 사용하고 `role`은 `assistant`다. 여기에 네 필드를 포함한다.

| 필드 | 형식 | 설명 |
|---|---|---|
| `type` | 열거형 | `clarification`(추가 질문 또는 예산 조정 확인), `answer`(매물·모델 정보), `recommendation`(순위가 매겨진 매물 제안) |
| `recommendations` | [`Recommendation`](#recommendation) 배열 | 추천 순위순 최대 5대. 같은 모델은 최대 2대까지 포함한다. 단, 조건에 맞는 모델이 1~2개뿐이면 5대를 채울 만큼 늘린다 |
| `citations` | 객체 배열 | 실제 참고한 자료의 `title`, `source`, `url`(모두 문자열) |
| `budget_notice` | [`BudgetNotice`](#budgetnotice) 또는 `null` | 처음 예산을 정한 답변에만 있다. 그 밖에는 `null` |

추천 턴에서 조건을 만족하는 매물이 없으면 `type: "recommendation"`, `recommendations: []`를 반환하고 `text`에 이유를 담는다.

#### `Recommendation`

| 필드 | 형식 | 설명 |
|---|---|---|
| `rank` | 정수 | 1부터 이어지는 추천 순위 |
| `listing` | [`Listing`](#listing) | 추천 매물 |
| `reason` | 문자열 | 해당 매물을 선택한 이유 |
| `exceeds` | 객체 배열 | 사용자가 정한 기준을 넘은 항목. `kind`(`budget` 예산, `price`·`mileage`·`year` 숫자 조건), `limit`(기준값), `over`(넘은 양: 만원, km, 년). 넘지 않았으면 빈 배열 |

#### `BudgetNotice`

설문의 연봉으로 처음 예산을 정할 때 붙는 계산 안내. 숫자는 서버가 계산한다. 금액은 만원.

| 필드 | 형식 | 설명 |
|---|---|---|
| `inputs` | 객체 | 계산에 쓴 값: `annual_salary`, `take_home_ratio`(0.83), `fixed_expense_monthly`, `car_budget_ratio`(0.3), `maintenance_monthly`(23), `loan_months`(60), `loan_rate`(0.06), `cash`, `transfer_cost_ratio`(0.07) |
| `values` | 객체 | 단계별 결과: `take_home_monthly`(월 실수령), `monthly_room`(월 여유), `burden_line`(차에 쓸 월 한도), `loan`(할부 가능 금액), `price_at_line`(무리 없는 최대 차값) |
| `budget` | 숫자 | 추천에 쓴 예산 |
| `user_budget` | 숫자 또는 `null` | 희망 가격 |
| `stance` | 열거형 | `raise`, `keep`, `lower`, `unaffordable` |
| `summary` | 문자열 | 한 줄 요약 ("희망 3,000만원보다 112만원 낮은 2,888만원을 최대 예산으로 권장해요.") |
| `note` | 문자열 또는 `null` | 사정(대출, 결혼 등)을 보고 계산과 다른 예산을 정했을 때 그 이유 |

### 오류 본문

각 엔드포인트의 오류는 같은 JSON 구조를 사용한다. `details`에는 오류 위치와 메시지를 담고, 위치를 특정할 수 없으면 빈 배열을 보낸다.

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "요청 값을 확인해 주세요.",
    "details": [
      {"field": "price_max", "message": "상한은 하한 이상이어야 합니다."}
    ]
  }
}
```
