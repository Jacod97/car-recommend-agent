# 수집 데이터

## 엔카·케이카 실행

```bash
uv run playwright install chromium
uv run scripts/crawl_encar_kcar.py all
uv run scripts/crawl_encar_kcar.py encar --limit 5
uv run scripts/crawl_encar_kcar.py kcar --date 2026-11-29 --parse-only
```

`crawl_encar_kcar.py all`은 엔카와 케이카를 병렬로 수집한다. 엔카의 기본 검색 조건은 국산차·2020년식 이상이다. `--url`, `--min-year`, `--max-pages`로 엔카 검색 조건을 지정할 수 있다. 현대 인증중고차, 기아 인증중고차, 헤이딜러는 `crawl.py all`로 수집한다.

## 공통 항목

엔카와 케이카는 `data/processed/<출처>/<날짜>.jsonl`의 `listing` 객체에 현대·기아 인증중고차, 헤이딜러에서 비교하는 항목을 담는다. 차명·모델·등급·트림, 차량번호, 연식, 최초등록, 주행거리, 가격, 연료, 변속기, 배기량, 색상, 옵션과 판매 상태를 저장한다. 사고 진단과 보험 이력은 피해 건수·금액, 소유자 변경, 침수·전손·도난, 렌트·영업 이력, 사고 기록을 공개값으로 채운다. 출처에서 확인할 수 없는 값은 `null`이다.

`price`, `new_price`, `damage_cost`, `other_damage_cost`, 사고별 `cost`는 만원, `mileage`는 km, `displacement`는 cc 단위다. `first_reg`는 표시된 정밀도에 맞춰 `YYYY-MM` 또는 `YYYY-MM-DD`로 저장한다. 출처별 데이터는 기존 필드에서도 읽을 수 있다. 이전에 저장한 원본으로 `listing`을 생성하려면 같은 날짜에 `--parse-only`를 실행한다.

케이카는 공개 목록과 상세 페이지의 차량 정보 및 보험 화면을 읽는다. 기존 목록 원본만 재파싱한 경우 보험 상세 항목은 `null`이며, 같은 날짜에 일반 수집을 실행하면 상세 정보를 보강할 수 있다. 엔카는 검색 목록에서 차명·브랜드·모델·등급·트림·연식·주행거리·연료·지역·가격을 수집한다. 상세 경로는 robots.txt의 수집 제한 대상이다. 이전에 저장한 상세 HTML은 `--parse-only`로 재처리할 수 있다.

## 사이트에만 있는 것

| 사이트 | 데이터 |
|---|---|
| 현대 | 신차가, 할인 전 가격, 할인·행사 표시, 보험 정보 없는 기간 |
| 기아 | 제원(출력·연비·크기·무게), 구매 부대비용(탁송·이전비), 남은 보증, 상품화 작업 |
| 헤이딜러 | 신차가, 이전 가격, 제원(출력·연비·크기), 타이어 상태, 외판 교환·도장 횟수, 정비 기록·리콜, 조회 수 |
| 케이카 | 차종, 승차 인원, 월 할부 예시 |

## 리뷰·커뮤니티 수집

```bash
uv run scripts/crawl_youtube.py --query "쏘렌토 하이브리드 시승기" --limit 5
uv run scripts/crawl_clien.py --limit 5
uv run scripts/crawl_test_drive.py --limit 5
```

- **유튜브**는 환경변수 또는 `.env`의 `YOUTUBE_API_KEY`로 YouTube Data API를 호출한다. 영상 제목·설명과 공개 최상위 댓글을 저장한다. `--comments 0`으로 댓글을 생략할 수 있다. API 키로 수집한 데이터는 30일 안에 갱신하거나 삭제한다. [YouTube API 정책](https://developers.google.com/youtube/terms/developer-policies)
- **클리앙**은 [굴러간당](https://www.clien.net/service/board/cm_car) 첫 목록에서 공개 글·댓글을 수집한다. 특정 글은 `--url`에 주소를 지정해 수집한다. `--url`은 여러 번 사용할 수 있다. [클리앙 robots.txt](https://www.clien.net/robots.txt)
- **시승기**는 탑라이더의 국산차·수입차 시승기 제목·게시일·본문을 수집한다. 목록 탐색 범위는 `--max-pages`로 지정한다. [탑라이더 리뷰](https://www.top-rider.com/article/list/trd005000000)

수집 중에는 `data/raw/<출처>/<날짜>/detail/`에 글이나 영상 단위로 압축 원본을 저장한다. 해당 스크립트의 수집이 끝나면 `data/processed/<출처>/<날짜>.jsonl`을 작성한다. 출처 폴더명은 `youtube`, `clien`, `test_drive`다. `--date YYYY-MM-DD --parse-only`로 같은 날짜의 원본을 다시 파싱할 수 있다.
