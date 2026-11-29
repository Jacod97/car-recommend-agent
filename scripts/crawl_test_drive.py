"""탑라이더의 국산차·수입차 시승기 기사를 수집한다."""

import argparse
import json
import re
import time
from datetime import date
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

from crawl import DELAY_SEC, Crawler, text
from crawl_bobaedream import body_text


BASE_URL = "https://www.top-rider.com"
LIST_URL = f"{BASE_URL}/article/list/trd005000000"
ARTICLE_PATH = re.compile(r"/article/view/(trd\d+)")
CATEGORIES = ("국산차 시승기", "수입차 시승기")
CRAWL_DELAY = 10


class TestDrive(Crawler):
    name = "test_drive"
    raw_ext = ".html"
    detail_url = f"{BASE_URL}/article/view/{{}}"
    first_page = 1
    headers = {"User-Agent": "CarRecommendAgent/1.0"}

    def __init__(self, day: str, since_year: int, max_pages: int):
        super().__init__(day)
        self.since_year = since_year
        self.max_pages = max_pages
        self.next_request_at = 0.0

    def get(self, url: str, **kwargs) -> requests.Response:
        wait = self.next_request_at - time.monotonic() - DELAY_SEC
        if wait > 0:
            time.sleep(wait)
        try:
            return self.request("GET", url, **kwargs)
        except requests.HTTPError as error:
            if error.response is not None and error.response.status_code in {401, 403, 429}:
                raise RuntimeError(f"탑라이더 접근 제한 HTTP {error.response.status_code}") from None
            raise
        finally:
            self.next_request_at = time.monotonic() + CRAWL_DELAY

    def fetch_page(self, page: int):
        response = self.get(LIST_URL, params={"page": page} if page > 1 else None)
        soup = BeautifulSoup(response.content, "html.parser")
        cards = soup.select("a.article[href]")
        if not cards and page == 1:
            raise RuntimeError("탑라이더 리뷰 목록에서 기사 링크를 찾지 못했습니다")

        ids = []
        for card in cards:
            link = urlsplit(urljoin(LIST_URL, card["href"]))
            if link.scheme != "https" or link.netloc != "www.top-rider.com":
                continue
            match = ARTICLE_PATH.fullmatch(link.path)
            listing = text(card) or ""
            if match and any(category in listing for category in CATEGORIES):
                posted = re.search(r"\b(20\d{2})\.\d{2}\.\d{2}\b", listing)
                if not posted or int(posted[1]) >= self.since_year:
                    ids.append(match[1])
        next_page = page + 1 if cards and page < self.max_pages else None
        return ids, next_page

    def fetch_raw(self, item_id: str) -> bytes:
        return self.get(self.detail_url.format(item_id)).content

    def parse(self, raw: bytes, item_id: str) -> dict | None:
        soup = BeautifulSoup(raw, "html.parser")
        title = text(soup.select_one("h1.view-title, .view-title h1"))
        content = soup.select_one("#articleContent")
        if not title or not content:
            return None
        for element in content.select("figure, script, style, iframe"):
            element.decompose()
        body = body_text(content)
        if not body:
            return None

        metadata = {}
        for script in soup.select('script[type="application/ld+json"]'):
            try:
                value = json.loads(script.string or "")
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict) and value.get("@type") == "NewsArticle":
                metadata = value
                break
        published = metadata.get("datePublished")
        if not published or not published[:4].isdigit() or int(published[:4]) < self.since_year:
            return None
        return {
            "publisher": "탑라이더", "title": title, "body": body, "posted_at": published,
            "category": metadata.get("articleSection"), "comments": [],
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="자동차 매체 시승기 수집 (탑라이더)")
    parser.add_argument("--since-year", type=int, default=2024, help="이 해 이후 게시된 기사")
    parser.add_argument("--limit", type=int, default=20, help="수집할 최대 기사 수")
    parser.add_argument("--max-pages", type=int, default=5, help="검색할 목록 페이지 수")
    parser.add_argument("--date", type=date.fromisoformat, default=date.today(), help="저장 날짜 (YYYY-MM-DD)")
    parser.add_argument("--parse-only", action="store_true", help="받아 둔 원본만 다시 파싱")
    args = parser.parse_args()
    if min(args.limit, args.max_pages) < 1:
        parser.error("--limit와 --max-pages는 1 이상으로 지정하세요")
    if not 1 <= args.since_year <= date.today().year:
        parser.error("--since-year는 1 이상이며 올해 이하여야 합니다")
    try:
        TestDrive(args.date.isoformat(), args.since_year, args.max_pages).run(args.limit, args.parse_only)
    except (RuntimeError, requests.RequestException) as error:
        parser.exit(1, f"[test_drive] {error}\n")


if __name__ == "__main__":
    main()
