"""클리앙 굴러간당의 공개 글과 댓글을 수집한다."""

import argparse
import re
from datetime import date
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

from crawl import Crawler, text
from crawl_bobaedream import body_text, to_int


BASE_URL = "https://www.clien.net"
BOARD = "/service/board/cm_car"
POST_PATH = re.compile(r"/service/board/cm_car/(\d+)/?")


def post_id(url: str) -> str | None:
    parsed = urlsplit(urljoin(BASE_URL, url))
    match = POST_PATH.fullmatch(parsed.path)
    if parsed.scheme == "https" and parsed.netloc == "www.clien.net" and match:
        return match[1]
    return None


class Clien(Crawler):
    name = "clien"
    raw_ext = ".html"
    detail_url = f"{BASE_URL}{BOARD}/{{}}"
    headers = {"User-Agent": "CarRecommendAgent/1.0"}

    def __init__(self, day: str, since_year: int | None, ids: list[str]):
        super().__init__(day)
        self.since_year = since_year
        self.ids = ids

    def get(self, url: str) -> requests.Response:
        try:
            return self.request("GET", url, allow_redirects=False)
        except requests.HTTPError as error:
            if error.response is not None and error.response.status_code in {401, 403, 429}:
                raise RuntimeError(f"클리앙 접근 제한 HTTP {error.response.status_code}") from None
            raise

    def collect_ids(self, limit: int | None) -> list[str]:
        if self.ids:
            return self.ids[:limit]
        response = self.get(f"{BASE_URL}{BOARD}")
        soup = BeautifulSoup(response.content, "html.parser")
        links = soup.select(".list_item:not(.notice) a.list_subject[href]")
        ids = list(dict.fromkeys(item_id for link in links if (item_id := post_id(link["href"]))))
        if not ids:
            raise RuntimeError("굴러간당 목록에서 공개 글 링크를 찾지 못했습니다")
        self.log(f"목록 {len(ids)}건")
        return ids[:limit]

    def fetch_raw(self, item_id: str) -> bytes:
        return self.get(self.detail_url.format(item_id)).content

    def parse(self, raw: bytes, item_id: str) -> dict | None:
        soup = BeautifulSoup(raw, "html.parser")
        post = soup.select_one("article.post")
        title_meta = soup.select_one('meta[property="og:title"]')
        date_meta = soup.select_one('meta[property="article:published_time"]')
        title = text(post.select_one("h1")) if post else None
        title = title or (title_meta.get("content") if title_meta else None)
        published = date_meta.get("content") if date_meta else None
        if not published and post and (time_element := post.select_one("time[datetime]")):
            published = time_element["datetime"]

        body = body_text(soup.select_one("article.post .content, .post_article"))
        if not title or not body:
            return None
        if self.since_year is not None and (not published or not published[:4].isdigit() or int(published[:4]) < self.since_year):
            return None

        comments = []
        author = text(post.select_one(".author")) if post else None
        for entry in soup.select(".comments li[id^='comment_'], .comment_row[data-comment-id]"):
            comment = body_text(entry.select_one(".comment, .comment_content"))
            if not comment:
                continue
            time_element = entry.select_one("time[datetime], .timestamp")
            comments.append({
                "id": entry.get("data-comment-id") or entry["id"].removeprefix("comment_"),
                "date": (time_element.get("datetime") or text(time_element)) if time_element else None,
                "is_reply": "reply" in entry.get("class", []) or "re" in entry.get("class", []),
                "is_op": bool(author and author == text(entry.select_one(".author"))),
                "text": comment,
                "up": to_int(text(entry.select_one(".comment_symph"))),
            })

        section = soup.select_one('meta[property="article:section"]')
        comments_heading = text(soup.select_one(".comments h2, .comment_count"))
        return {
            "board": "cm_car", "category": section.get("content") if section else None,
            "title": title, "body": body, "posted_at": published,
            "views": to_int(text(soup.select_one(".view_count"))),
            "recommends": to_int(text(soup.select_one(".sympathy_count"))),
            "comment_count": to_int(comments_heading) if comments_heading else len(comments),
            "comments": comments,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="클리앙 굴러간당 공개 글·댓글 수집")
    parser.add_argument("--url", action="append", default=[], help="수집할 굴러간당 글 주소, 여러 번 지정 가능")
    parser.add_argument("--limit", type=int, default=20, help="수집할 최대 글 수")
    parser.add_argument("--since-year", type=int, help="이 해 이후 작성된 글")
    parser.add_argument("--date", type=date.fromisoformat, default=date.today(), help="저장 날짜 (YYYY-MM-DD)")
    parser.add_argument("--parse-only", action="store_true", help="받아 둔 원본만 다시 파싱")
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit는 1 이상으로 지정하세요")
    if args.since_year is not None and not 1 <= args.since_year <= date.today().year:
        parser.error("--since-year는 1 이상이며 올해 이하여야 합니다")
    ids = []
    for url in args.url:
        if (item_id := post_id(url)) is None:
            parser.error("--url에는 클리앙 굴러간당의 게시물 주소를 입력하세요")
        ids.append(item_id)
    try:
        Clien(args.date.isoformat(), args.since_year, list(dict.fromkeys(ids))).run(args.limit, args.parse_only)
    except (RuntimeError, requests.RequestException) as error:
        parser.exit(1, f"[clien] {error}\n")


if __name__ == "__main__":
    main()
