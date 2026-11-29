"""엔카와 케이카 매물을 수집하고 두 출처의 공통 차량 필드를 저장한다."""

import argparse
import gzip
import json
import re
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date
from urllib.parse import parse_qs, urljoin, urlparse

from bs4 import BeautifulSoup, Tag

if __package__:
    from .crawl import Crawler, DELAY_SEC, MAX_CONSECUTIVE_FAILURES, text
else:
    from crawl import Crawler, DELAY_SEC, MAX_CONSECUTIVE_FAILURES, text


FIELDS = (
    "name", "brand", "model", "model_group", "grade", "trim", "plate", "year",
    "first_reg", "mileage", "price", "new_price", "fuel", "transmission", "drive",
    "displacement", "body", "seats", "color", "region", "options", "sale_status",
    "diag", "my_damage", "damage_cost", "other_damage", "other_damage_cost",
    "owner_changes", "rent_use", "business_use", "flood", "total_loss", "theft", "accidents",
)

LABELS = {
    "brand": ("제조사", "브랜드"), "model": ("모델", "모델명"), "grade": ("등급",), "trim": ("트림", "세부등급"),
    "plate": ("차량번호", "자동차번호"), "year": ("연식", "모델연도", "모델연식"),
    "first_reg": ("최초등록일", "최초등록", "최초등록년월"), "mileage": ("주행거리", "주행"),
    "price": ("판매가격", "판매가", "차량가격", "차량가", "매매가", "가격"),
    "new_price": ("신차가", "신차가격"), "fuel": ("연료", "연료타입"), "transmission": ("변속기", "미션"),
    "drive": ("구동방식",), "displacement": ("배기량",), "body": ("차종",), "seats": ("승차인원", "인승"),
    "color": ("색상", "외장색상", "외관컬러"), "region": ("지역", "판매지역"), "options": ("옵션", "주요옵션"),
    "sale_status": ("판매상태", "매물상태"), "diag": ("사고진단", "사고여부", "사고유무"),
    "my_damage": ("내차피해", "내차사고", "내차피해사고"),
    "damage_cost": ("내차피해수리비", "내차피해금액"),
    "other_damage": ("타차가해", "상대차피해", "타차피해", "타차가해사고"),
    "other_damage_cost": ("타차가해수리비", "상대차피해금액"),
    "owner_changes": ("소유자변경", "소유주변경", "소유자변경횟수"),
    "rent_use": ("렌트이력", "대여용도", "렌터카", "렌터카사용이력", "대여용도사용이력(렌터카)"),
    "business_use": ("영업이력", "영업용도", "영업용", "영업용사용이력", "영업용도사용이력"),
    "flood": ("침수보험사고", "침수", "침수사고", "침수이력"),
    "total_loss": ("전손보험사고", "전손", "전손사고", "전손이력"),
    "theft": ("도난보험사고", "도난", "도난사고", "도난이력"),
}


def pick(*values):
    return next((value for value in values if value is not None and value != ""), None)


def number(value):
    if isinstance(value, bool):
        return None
    match = re.search(r"\d[\d,]*", str(value))
    return int(match[0].replace(",", "")) if match else None


def price_in_manwon(value, *, default_unit="만원"):
    if value is None or isinstance(value, bool):
        return None
    value = re.sub(r"[\s,]", "", str(value))
    match = re.fullmatch(r"(?:(\d+)억)?(?:(\d+(?:\.\d+)?)(만원|만|원)?)?", value)
    if not match or not (match[1] or match[2]):
        return None
    unit = match[3] or ("만원" if match[1] else default_unit)
    amount = int(match[1] or 0) * 10000 + float(match[2] or 0) / (10000 if unit == "원" else 1)
    return int(amount) if amount.is_integer() else amount


def history_amount(value):
    match = re.search(r"(?:\d[\d,]*억\s*)?\d[\d,]*\s*(?:만원|원)", str(value))
    return price_in_manwon(match[0]) if match else None


def history_count(value):
    if re.search(r"없음|해당\s*없", str(value)):
        return 0
    match = re.fullmatch(r"\s*(?:총\s*)?(\d[\d,]*)\s*(?:건|회)?\s*", str(value))
    if not match:
        match = re.search(r"(\d[\d,]*)\s*(?:건|회)", str(value))
    return number(match[1]) if match else None


def history_flag(value):
    if isinstance(value, bool):
        return value
    if value in ("Y", "있음"):
        return True
    if value == "N":
        return False
    count = history_count(value)
    return count > 0 if count is not None else None


def registration_date(value):
    match = re.fullmatch(r"(\d{4})\s*[-./년]?\s*(\d{2})\s*(?:[-./월]?\s*(\d{2})\s*일?|월)?", str(value).strip())
    if not match:
        return None
    year, month, day = match.groups()
    try:
        actual_date = date(int(year), int(month), int(day or 1)).isoformat()
    except ValueError:
        return None
    return actual_date if day else actual_date[:7]


def labeled_fields(facts):
    facts = {re.sub(r"[\s:]", "", key): value for key, value in facts.items() if key}
    data = {key: pick(*(facts.get(label) for label in labels)) for key, labels in LABELS.items()}
    for key, source in (("damage_cost", "my_damage"), ("other_damage_cost", "other_damage")):
        data[key] = pick(price_in_manwon(data[key], default_unit="원"), history_amount(data[source]))
    return data


def kcar(row):
    detail = row.get("detail_facts") or {}
    fields = {
        "name": row.get("carWhlNm"), "brand": row.get("mnuftrNm"), "model": row.get("modelNm"),
        "model_group": row.get("modelGrpNm"), "grade": row.get("grdNm"), "trim": row.get("grdDtlNm"),
        "plate": row.get("cno"), "year": row.get("prdcnYr"), "first_reg": row.get("mfgDt"),
        "mileage": row.get("milg"), "price": pick(row.get("dcPrc"), row.get("prc")), "fuel": row.get("fuelNm"),
        "transmission": row.get("trnsmsnNm"), "displacement": row.get("engdispmnt"), "body": row.get("carctgrNm"),
        "seats": row.get("pasngrCnt"), "color": row.get("extrColorNm"), "region": row.get("cntrRgnNm"),
        "options": [*re.split(r"[|;]", row.get("optnNm") or ""), *(row.get("detail_options") or [])]
        if row.get("optnNm") or row.get("detail_options") else None,
        "diag": row.get("acdtHistCnts"),
        "sale_status": "예약중" if row.get("resvYn") == "Y" else row.get("reqStsCd"),
    }
    fields.update({key: value for key, value in labeled_fields(detail).items() if value is not None})
    fields["accidents"] = row.get("insurance_accidents")
    return fields


def encar(row):
    fields = labeled_fields(row.get("facts") or {})
    return {**fields, **(row.get("vehicle_fields") or {}), "name": row.get("name"), "year": row.get("model_year"),
            "options": pick(row.get("vehicle_options"), fields["options"])}


NORMALIZERS = {"encar": encar, "kcar": kcar}
DIAG = {"완전무사고": "무사고", "단순교환무사고": "단순수리", "complete_no_accident": "무사고",
        "simple_exchange_no_accident": "단순수리", "사고없음": "무사고", "사고있음": "사고"}


def normalize_fuel(value):
    if not value:
        return None
    for fuel, markers in (
        ("하이브리드", ("HYBRID", "하이브리드", "+전기", "PHEV")),
        ("수소", ("수소", "HYDROGEN")), ("전기", ("ELECTRIC", "전기")),
        ("LPG", ("LPG",)), ("디젤", ("DIESEL", "디젤", "경유")),
        ("가솔린", ("GASOLINE", "가솔린", "휘발유")),
    ):
        if any(marker in str(value).replace(" ", "").upper() for marker in markers):
            return fuel
    return value


def normalize_transmission(value):
    if not value:
        return None
    for name, markers in (("세미오토", ("세미",)), ("수동", ("수동", "M/T", "MANUAL")),
                          ("자동", ("자동", "오토", "A/T", "AUTO"))):
        if any(marker in str(value).upper() for marker in markers):
            return name
    return value


def normalize_listing(source, raw):
    fields = NORMALIZERS[source](raw)
    result = {key: pick(fields.get(key)) for key in FIELDS}
    for key in ("year", "mileage", "displacement", "seats"):
        result[key] = number(result[key])
    for key in ("my_damage", "other_damage", "owner_changes"):
        result[key] = history_count(result[key])
    for key in ("rent_use", "business_use", "flood", "total_loss", "theft"):
        result[key] = history_flag(result[key])
    for key in ("price", "new_price"):
        result[key] = price_in_manwon(result[key])
    result["first_reg"] = registration_date(result["first_reg"])
    diag = result["diag"]
    result["diag"] = DIAG.get(diag.replace(" ", ""), diag) if isinstance(diag, str) else diag
    result["fuel"] = normalize_fuel(result["fuel"])
    result["transmission"] = normalize_transmission(result["transmission"])
    drive = re.search(r"\b(4WD|AWD|2WD|FWD|RWD)\b", str(result["drive"] or result["grade"]), re.I)
    if drive:
        result["drive"] = "4WD" if drive[1].upper() in {"4WD", "AWD"} else "2WD"
    options = result["options"]
    if isinstance(options, str):
        options = re.split(r"[|;\n]", options)
    if isinstance(options, dict):
        options = options.get("items") or options.get("options")
    if isinstance(options, list):
        options = [item if isinstance(item, str) else item.get("name")
                   for item in options if isinstance(item, (str, dict))]
        options = list(dict.fromkeys(item.strip() for item in options if isinstance(item, str) and item.strip()))
    result["options"] = options if isinstance(options, list) else None
    return result


class AccessRestricted(RuntimeError):
    pass


@contextmanager
def browser_page():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chromium")
        try:
            page = browser.new_page(locale="ko-KR", viewport={"width": 1440, "height": 1200})
            page.route("**/*.{jpg,jpeg,png,gif,webp,avif}", lambda route: route.abort())
            yield page
        finally:
            browser.close()


def check_access(page, response=None) -> None:
    path = urlparse(page.url).path
    if (response and response.status in {401, 403, 429}) or "/client-verification/" in path:
        raise AccessRestricted("접근 제한 응답을 받아 수집을 중단합니다")


def check_access_text(body: str) -> None:
    blocked = ("비정상적인 트래픽", "서비스 이용 제한", "접근이 제한", "captcha")
    if any(marker in body.lower() for marker in blocked):
        raise AccessRestricted("접근 제한 화면을 받아 수집을 중단합니다")


def open_browser_page(page, url):
    response = page.goto(url, wait_until="domcontentloaded", timeout=60_000)
    check_access(page, response)
    page.wait_for_timeout(int(DELAY_SEC * 1000))
    check_access_text(page.locator("body").inner_text(timeout=10_000))
    return response


class BrowserListingCrawler(Crawler):
    def run(self, limit: int | None, parse_only: bool) -> None:
        if not parse_only:
            self.collect_raw(limit)
        self.parse_all()

    def collect_raw(self, limit: int | None) -> None:
        raise NotImplementedError

    def parse(self, raw: bytes, item_id: str) -> dict | None:
        record = self.parse_record(raw, item_id)
        if record is not None:
            record["listing"] = normalize_listing(self.name, record)
        return record

    def parse_record(self, raw: bytes, item_id: str) -> dict | None:
        raise NotImplementedError


class Encar(BrowserListingCrawler):
    name = "encar"
    raw_ext = ".html"
    detail_url = "https://www.encar.com/dc/dc_cardetailview.do?carid={}"
    DEFAULT_SEARCH_URL = "https://www.encar.com/dc/dc_carsearchlist.do"
    CARD_SELECTOR = "ul.car_list a[href*='dc_cardetailview.do']"

    def __init__(self, day: str, search_url: str, max_pages: int | None, min_year: int):
        super().__init__(day)
        self.search_url = search_url
        self.max_pages = max_pages
        self.min_year = min_year

    def collect_raw(self, limit: int | None) -> None:
        (self.raw_dir / "detail").mkdir(parents=True, exist_ok=True)
        with browser_page() as page:
            open_browser_page(page, self.search_url)
            start = page.get_by_text("국산차 검색 시작", exact=True).first
            if start.is_visible():
                start.click()
                page.wait_for_timeout(int(DELAY_SEC * 1000))
            self.collect_cards(page, limit)

    def collect_cards(self, page, limit: int | None) -> None:
        ids = {}
        pages_seen = set()
        while True:
            check_access(page)
            current = page.locator("#pagination a.current")
            if not current.count():
                check_access_text(page.locator("body").inner_text(timeout=10_000))
                raise RuntimeError("엔카 목록의 페이지네이션을 찾지 못했습니다.")
            current_page = current.first.get_attribute("data-page")
            if not current_page or current_page in pages_seen:
                break
            pages_seen.add(current_page)

            soup = BeautifulSoup(page.content(), "html.parser")
            for card in soup.select(self.CARD_SELECTOR):
                url = urljoin(self.DEFAULT_SEARCH_URL, card["href"])
                item_id = self.item_id_from_url(url)
                year = self.find_model_year(text(card.select_one(".detail .yer")) or "")
                if not item_id or item_id in ids or year is None or year < self.min_year:
                    continue
                if not self.raw_path(item_id).exists():
                    # 상세 URL은 목록의 링크로 보존하고 수집은 공개 목록에서 끝낸다.
                    self.save_raw(item_id, str(card).encode("utf-8"))
                ids[item_id] = url
                if limit is not None and len(ids) >= limit:
                    break

            self.log(f"목록 {current_page}쪽, 조건에 맞는 매물 {len(ids)}건")
            if (limit is not None and len(ids) >= limit) or (self.max_pages is not None and len(pages_seen) >= self.max_pages):
                break
            next_page = str(int(current_page) + 1)
            next_link = page.locator(f"#pagination a[data-page='{next_page}']")
            if not next_link.count():
                break
            next_link.first.click()
            page.locator(f"#pagination a.current[data-page='{next_page}']").wait_for(state="attached", timeout=30_000)
            page.wait_for_timeout(int(DELAY_SEC * 1000))

        if limit is None and self.max_pages is None:
            (self.raw_dir / "ids.json").write_text(json.dumps(ids, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def item_id_from_url(cls, href: str) -> str | None:
        parsed = urlparse(href)
        if parsed.hostname != "www.encar.com" or parsed.path.lower() != "/dc/dc_cardetailview.do":
            return None
        query = {key.lower(): values[0] for key, values in parse_qs(parsed.query).items()}
        item_id = query.get("carid")
        return item_id if item_id and re.fullmatch(r"[A-Za-z0-9_-]+", item_id) else None

    def parse_record(self, raw: bytes, item_id: str) -> dict | None:
        soup = BeautifulSoup(raw.decode("utf-8", errors="replace"), "html.parser")
        card = soup.select_one("a[href*='dc_cardetailview.do']:has(.inf)")
        if card:
            return self.parse_card(card)

        # 이전 버전에서 이미 저장한 상세 HTML도 재파싱한다.
        metadata = {
            meta.get("property") or meta.get("name"): meta.get("content")
            for meta in soup.select("meta[property], meta[name]")
            if (meta.get("property") or meta.get("name")) in {"og:title", "og:description", "og:image", "description"}
            and meta.get("content")
        }
        page_title = text(soup.title)
        name = metadata.get("og:title") or text(soup.select_one("h1")) or page_title
        facts = {}
        for label, value in (("dt", "dd"), ("th", "td")):
            for heading in soup.select(label):
                label_text = text(heading)
                field = text(heading.find_next_sibling(value))
                if label_text and field:
                    facts[label_text] = field

        year_text = " ".join(value for key, value in facts.items() if key.replace(" ", "") in LABELS["year"])
        model_year = self.find_model_year(year_text) or self.find_model_year(name or "")
        if not name or model_year is None or model_year < self.min_year:
            return None
        if "최초등록" not in facts and "최초등록일" not in facts:
            facts["최초등록"] = self.registration_month(year_text)
        return {"name": name, "model_year": model_year, "page_title": page_title, "metadata": metadata, "facts": facts}

    def parse_card(self, card: Tag) -> dict | None:
        year_text = text(card.select_one(".detail .yer")) or ""
        model_year = self.find_model_year(year_text)
        name = text(card.select_one(".inf"))
        if not name or model_year is None or model_year < self.min_year:
            return None
        region = text(card.select_one(".detail .lo"))
        price_line = text(card.select_one(".val")) or ""
        price = None if re.search(r"월|리스|렌트", price_line) else text(card.select_one(".val .prc"), sep="")
        return {
            "url": urljoin(self.DEFAULT_SEARCH_URL, card["href"]),
            "name": name,
            "model_year": model_year,
            "vehicle_fields": {
                "brand": text(card.select_one(".cls > strong")),
                "model": text(card.select_one(".cls > em")),
                "grade": text(card.select_one(".dtl > strong")) or None,
                "trim": text(card.select_one(".dtl > em")) or None,
                "first_reg": self.registration_month(year_text),
                "mileage": text(card.select_one(".detail .km")),
                "fuel": text(card.select_one(".detail .ipt")),
                "region": region.lstrip("· ").strip() if region else None,
                "price": price,
                "sale_status": text(card.select_one(".val .txt_inprogress")),
            },
        }

    @staticmethod
    def registration_month(year_text: str) -> str | None:
        match = re.search(r"(?<!\d)(\d{2})\s*/\s*(\d{2})\s*식", year_text)
        if not match:
            return None
        year = int(match[1])
        return f"{2000 + year if year <= 40 else 1900 + year:04d}-{match[2]}"

    @classmethod
    def find_model_year(cls, year_text: str) -> int | None:
        model_year = re.search(r"(?<!\d)(\d{2}|19\d{2}|20\d{2})\s*년형", year_text)
        if model_year:
            year = int(model_year[1])
            return 2000 + year if year <= 40 else 1900 + year if year < 100 else year
        full_year = re.search(r"(?<!\d)(19\d{2}|20\d{2})(?:\s*년식|\s*년|$)", year_text)
        if full_year:
            return int(full_year[1])
        first_reg = cls.registration_month(year_text)
        return int(first_reg[:4]) if first_reg else None


class Kcar(BrowserListingCrawler):
    name = "kcar"
    raw_ext = ".json"
    detail_url = "https://www.kcar.com/bc/detail/carInfoDtl?i_sCarCd={}"

    LIST_PAGE = "https://www.kcar.com/bc/search"
    LIST_API = "api.kcar.com/bc/search/list/drct"
    IDLE_LIMIT_SEC = 30
    PERSONAL_KEYS = ["selerNm", "selerMpno", "selerSafeMbpno", "selerSafeTno", "sellEmpId"]

    def collect_raw(self, limit: int | None) -> None:
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

        (self.raw_dir / "detail").mkdir(parents=True, exist_ok=True)
        with browser_page() as page:
            ids = self.load_ids(limit) if (self.raw_dir / "ids.json").exists() else self.download_list(page, limit)
            failures = 0
            for item_id in ids:
                raw_path = self.raw_path(item_id)
                if not raw_path.exists():
                    continue
                row = json.loads(gzip.decompress(raw_path.read_bytes()))
                if "detail_facts" in row:
                    continue
                try:
                    self.download_detail(page, item_id, row)
                    failures = 0
                except AccessRestricted as exc:
                    self.log(f"상세 {exc}. 수집한 목록으로 결과를 저장합니다")
                    break
                except PlaywrightTimeoutError:
                    self.log(f"[상세 실패] {item_id}: 시간 초과")
                    failures += 1
                    if failures >= MAX_CONSECUTIVE_FAILURES:
                        self.log(f"상세 {failures}번 연속 실패. 수집한 목록으로 결과를 저장합니다")
                        break

    def download_list(self, page, limit: int | None) -> list[str]:
        ids: list[str] = []
        seen_ids: set[str] = set()
        seen_pages: set[int] = set()
        total_pages = None
        responses = []

        def on_response(response):
            url = urlparse(response.url)
            if f"{url.hostname}{url.path}" == self.LIST_API:
                responses.append(response)

        page.on("response", on_response)
        try:
            open_browser_page(page, self.LIST_PAGE)
            idle_sec = 0.0
            while total_pages is None or len(seen_pages) < total_pages:
                got_new_page = False
                while responses:
                    response = responses.pop(0)
                    check_access(page, response)
                    data = response.json()["data"]
                    if data["pageNo"] in seen_pages:
                        continue
                    seen_pages.add(data["pageNo"])
                    total_pages = data["totalPageCnt"]
                    got_new_page = True
                    for row in data["rows"]:
                        item_id = str(row["carCd"])
                        if item_id in seen_ids:
                            continue
                        for key in self.PERSONAL_KEYS:
                            row.pop(key, None)
                        if not self.raw_path(item_id).exists():
                            self.save_raw(item_id, json.dumps(row, ensure_ascii=False).encode("utf-8"))
                        ids.append(item_id)
                        seen_ids.add(item_id)
                        if limit is not None and len(ids) >= limit:
                            break
                    self.log(f"목록 {len(seen_pages)}/{total_pages}쪽, {len(ids)}건")
                    if limit is not None and len(ids) >= limit:
                        break

                if limit and len(ids) >= limit:
                    break
                idle_sec = 0.0 if got_new_page else idle_sec + DELAY_SEC
                if idle_sec >= self.IDLE_LIMIT_SEC:
                    self.log(f"{self.IDLE_LIMIT_SEC}초 동안 새 목록이 오지 않아 멈춥니다")
                    break
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                page.wait_for_timeout(int(DELAY_SEC * 1000))
        finally:
            page.remove_listener("response", on_response)

        if limit is None and total_pages is not None and len(seen_pages) == total_pages:
            (self.raw_dir / "ids.json").write_text(json.dumps(ids))
        else:
            self.log("목록을 끝까지 받지 못해 ids.json은 저장하지 않습니다")
        return ids

    def download_detail(self, page, item_id: str, row: dict) -> None:
        if not open_browser_page(page, self.detail_url.format(item_id)).ok:
            self.log(f"[상세 실패] {item_id}: 페이지를 열 수 없습니다")
            return
        page.locator(".datail-history-box .item-row").first.wait_for(state="attached", timeout=12_000)
        soup = BeautifulSoup(page.content(), "html.parser")
        facts = {}
        for item in soup.select(".datail-history-box .item-row, .item-row:has(.icon-accident)"):
            key = text(item.select_one(".label, .title"))
            value = text(item.select_one(".value"))
            if key and value:
                facts[key] = value

        options = [text(option) for option in soup.select("#carContent .option-list .caption, #carContent .option-detail-box li .label")]
        insurance = page.get_by_role("button", name="보험이력 모두 보기", exact=True).first
        if insurance.is_visible():
            insurance.click(timeout=5_000)
            dialog = page.locator("[role=dialog]:visible").filter(has_text="자동차 특수 사고 이력 정보")
            report = BeautifulSoup(dialog.inner_html(timeout=10_000), "html.parser")
            for item in report.select("li > p + strong"):
                label = text(item.find_previous_sibling("p"))
                value = text(item)
                if label and value:
                    facts[label] = value
            row["insurance_accidents"] = self.parse_insurance_accidents(report)

        allowed_labels = {label for labels in LABELS.values() for label in labels}
        row["detail_facts"] = {key: value for key, value in facts.items() if key.replace(" ", "") in allowed_labels}
        row["detail_options"] = list(dict.fromkeys(option for option in options if option))
        for key in self.PERSONAL_KEYS:
            row.pop(key, None)
        self.save_raw(item_id, json.dumps(row, ensure_ascii=False).encode("utf-8"))

    @staticmethod
    def parse_insurance_accidents(report: BeautifulSoup) -> list[dict] | None:
        events = []
        for cell in report.select("table.cont td"):
            entry = text(cell) or ""
            damage_type = re.match(r"(내차 피해|상대차 피해)", entry)
            if not damage_type:
                continue
            occurred = re.search(r"(?:19|20)\d{2}\s*[-./년]\s*\d{2}\s*[-./월]\s*\d{2}", entry)
            amount = re.search(r"수리\(견적\)비용\s*[:：]?\s*([\d,]+\s*원)", entry)
            events.append({"date": registration_date(occurred[0]) if occurred else None,
                           "type": damage_type[1], "cost": price_in_manwon(amount[1]) if amount else None})
        return events or None

    def parse_record(self, raw: bytes, item_id: str) -> dict:
        return json.loads(raw)


def main() -> None:
    parser = argparse.ArgumentParser(description="엔카·케이카 매물 수집")
    parser.add_argument("site", choices=["encar", "kcar", "all"])
    parser.add_argument("--limit", type=int, help="시험용: 출처마다 앞에서부터 N건만 받는다")
    parser.add_argument("--date", default=date.today().isoformat(), help="저장할 날짜 폴더 (이어받기용)")
    parser.add_argument("--parse-only", action="store_true", help="받지 않고 저장된 원본만 다시 정리한다")
    parser.add_argument("--url", help="엔카 검색 결과 URL")
    parser.add_argument("--max-pages", type=int, help="엔카 목록에서 받을 최대 페이지 수")
    parser.add_argument("--min-year", type=int, help="엔카 최소 연식 (기본 2020년)")
    args = parser.parse_args()

    if args.limit is not None and args.limit < 1:
        parser.error("--limit는 1 이상이어야 합니다")
    crawlers: list[BrowserListingCrawler] = []
    if args.site in ("encar", "all"):
        search_url = args.url or Encar.DEFAULT_SEARCH_URL
        parsed = urlparse(search_url)
        if (parsed.scheme != "https" or parsed.netloc != "www.encar.com" or
                parsed.path != urlparse(Encar.DEFAULT_SEARCH_URL).path or
                "sellerSummary" in parse_qs(parsed.query).get("method", [])):
            parser.error("--url에는 엔카 국산차 검색 결과 주소를 입력하세요")
        if args.max_pages is not None and args.max_pages < 1:
            parser.error("--max-pages는 1 이상이어야 합니다")
        crawlers.append(Encar(args.date, search_url, args.max_pages, args.min_year or 2020))
    elif any(value is not None for value in (args.url, args.max_pages, args.min_year)):
        parser.error("--url, --max-pages, --min-year는 엔카 수집 옵션입니다")
    if args.site in ("kcar", "all"):
        crawlers.append(Kcar(args.date))

    with ThreadPoolExecutor(len(crawlers)) as pool:
        futures = {c.name: pool.submit(c.run, args.limit, args.parse_only) for c in crawlers}

    failed = []
    for name, future in futures.items():
        try:
            future.result()
        except Exception as e:
            failed.append(name)
            print(f"[{name}] 중단: {e}", flush=True)
    if failed:
        raise SystemExit(f"중단된 사이트: {', '.join(failed)}")


if __name__ == "__main__":
    main()
