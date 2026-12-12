"""YouTube Data API에서 자동차 리뷰 영상과 공개 댓글을 수집한다."""

import argparse
import json
import os
import re
from datetime import date

import requests

if __package__:
    from .crawl import ROOT, Crawler
else:
    from crawl import ROOT, Crawler


API_URL = "https://www.googleapis.com/youtube/v3"
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")


def load_key() -> str:
    if key := os.environ.get("YOUTUBE_API_KEY", "").strip():
        return key
    env_file = ROOT / ".env"
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "YOUTUBE_API_KEY" and (key := value.strip().strip("\"'")):
                return key
    raise SystemExit("환경변수 또는 .env에 YOUTUBE_API_KEY를 설정하세요.")


class YouTube(Crawler):
    name = "youtube"
    raw_ext = ".json"
    detail_url = "https://www.youtube.com/watch?v={}"
    first_page = (1, None)

    def __init__(self, day: str, key: str | None, query: str, since_year: int, max_pages: int, comments: int):
        super().__init__(day)
        self.key = key
        self.query = query
        self.published_after = f"{since_year:04d}-01-01T00:00:00Z"
        self.max_pages = max_pages
        self.comments = comments

    def api(self, endpoint: str, params: dict, *, comments_optional: bool = False) -> dict:
        try:
            response = self.request("GET", f"{API_URL}/{endpoint}", params={**params, "key": self.key}, allow_redirects=False)
        except requests.HTTPError as error:
            response = error.response
            reason = ""
            try:
                errors = response.json().get("error", {}).get("errors", [])
                reason = errors[0].get("reason", "") if errors else ""
            except ValueError:
                pass
            if comments_optional and reason in {"commentsDisabled", "videoNotFound"}:
                return {}
            label = f" ({reason})" if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", reason) else ""
            raise RuntimeError(f"YouTube API {endpoint} 오류 HTTP {response.status_code}{label}") from None
        except requests.RequestException:
            raise requests.RequestException(f"YouTube API {endpoint}에 연결할 수 없습니다") from None
        if response.status_code != 200:
            raise RuntimeError(f"YouTube API {endpoint}에서 예상하지 못한 응답 HTTP {response.status_code}")
        return response.json()

    def fetch_page(self, position):
        page, token = position
        params = {
            "part": "snippet", "type": "video", "q": self.query, "order": "date",
            "regionCode": "KR", "relevanceLanguage": "ko", "publishedAfter": self.published_after,
            "maxResults": 50, "fields": "nextPageToken,items(id/videoId)",
        }
        if token:
            params["pageToken"] = token
        result = self.api("search", params)
        ids = [entry.get("id", {}).get("videoId", "") for entry in result.get("items", [])]
        token = result.get("nextPageToken")
        next_position = (page + 1, token) if token and page < self.max_pages else None
        return [item_id for item_id in ids if VIDEO_ID.fullmatch(item_id)], next_position

    def fetch_raw(self, item_id: str) -> bytes:
        result = self.api("videos", {
            "part": "snippet,statistics", "id": item_id,
            "fields": "items(id,snippet(title,description,publishedAt,channelTitle),statistics(viewCount,likeCount,commentCount))",
        })
        video = next(iter(result.get("items", [])), None)
        comments = self.fetch_comments(item_id) if video and self.comments else []
        return json.dumps({"video": video, "comments": comments}, ensure_ascii=False).encode("utf-8")

    def fetch_comments(self, item_id: str) -> list[dict]:
        params = {
            "part": "snippet", "videoId": item_id, "order": "relevance", "textFormat": "plainText",
            "maxResults": min(self.comments, 100),
            "fields": "nextPageToken,items(snippet(topLevelComment(id,snippet(textDisplay,publishedAt,likeCount))))",
        }
        comments = {}
        seen_tokens = set()
        while len(comments) < self.comments:
            data = self.api("commentThreads", params, comments_optional=True)
            for entry in data.get("items", []):
                comment = entry["snippet"]["topLevelComment"]
                comments[comment["id"]] = comment
            token = data.get("nextPageToken")
            if not token or token in seen_tokens:
                break
            seen_tokens.add(token)
            params["pageToken"] = token
            params["maxResults"] = max(1, min(self.comments - len(comments), 100))
        return list(comments.values())[:self.comments]

    def parse(self, raw: bytes, item_id: str) -> dict | None:
        data = json.loads(raw)
        if not (video := data.get("video")):
            return None
        details = video["snippet"]
        stats = video.get("statistics", {})
        comments = []
        for comment in data.get("comments", []):
            content = comment["snippet"]
            comments.append({
                "id": comment["id"], "date": content.get("publishedAt"), "is_reply": False,
                "text": content.get("textDisplay"), "up": content.get("likeCount"),
            })
        return {
            "title": details["title"], "body": details.get("description") or None,
            "posted_at": details.get("publishedAt"), "channel": details.get("channelTitle"),
            "views": int(stats["viewCount"]) if "viewCount" in stats else None,
            "recommends": int(stats["likeCount"]) if "likeCount" in stats else None,
            "comment_count": int(stats["commentCount"]) if "commentCount" in stats else None,
            "comments": comments,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="유튜브 자동차 리뷰 수집")
    parser.add_argument("--query", default="자동차 시승기", help="영상 검색어")
    parser.add_argument("--since-year", type=int, default=2024, help="이 해 이후 게시된 영상")
    parser.add_argument("--limit", type=int, default=20, help="수집할 최대 영상 수")
    parser.add_argument("--max-pages", type=int, default=2, help="검색 결과 최대 페이지 수")
    parser.add_argument("--comments", type=int, default=20, help="영상당 공개 최상위 댓글 수, 0이면 생략")
    parser.add_argument("--date", type=date.fromisoformat, default=date.today(), help="저장 날짜 (YYYY-MM-DD)")
    parser.add_argument("--parse-only", action="store_true", help="받아 둔 원본만 다시 파싱")
    args = parser.parse_args()
    if not args.query.strip() or min(args.limit, args.max_pages) < 1 or args.comments < 0:
        parser.error("검색어를 입력하고 --limit와 --max-pages는 1 이상, --comments는 0 이상으로 지정하세요")
    if not 1 <= args.since_year <= date.today().year:
        parser.error("--since-year는 1 이상이며 올해 이하여야 합니다")
    key = None if args.parse_only else load_key()
    crawler = YouTube(args.date.isoformat(), key, args.query, args.since_year, args.max_pages, args.comments)
    try:
        crawler.run(args.limit, args.parse_only)
    except (RuntimeError, requests.RequestException) as error:
        parser.exit(1, f"[youtube] {error}\n")


if __name__ == "__main__":
    main()
