"""블로그 최신 글을 읽어 README의 BLOG 영역을 갱신한다.

- 블로그(WordPress.com)가 GitHub Actions 서버의 RSS 요청을 403으로 막아서,
  WordPress.com 공개 API를 먼저 쓰고 실패하면 RSS로 다시 시도한다.

- 같은 글의 'Another Ver' 버전과 영어판([AI Concepts ...])은 중복이라 건너뛴다.
- 블로그 접속에 실패하면 README를 건드리지 않고 정상 종료한다(기존 목록 유지).
"""

import html
import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path

FEED_URL = "https://iridescentseraphim.org/feed/"
API_URL = "https://public-api.wordpress.com/rest/v1.1/sites/iridescentseraphim.org/posts/?number=30&fields=title,URL,date"
UA = {"User-Agent": "Mozilla/5.0 (profile-readme-updater)"}
ROOT = Path(__file__).resolve().parent.parent
READMES = [ROOT / "README.md", ROOT / "README.en.md"]
MAX_POSTS = 5
START, END = "<!-- BLOG:START -->", "<!-- BLOG:END -->"


def skip(title: str) -> bool:
    return bool(re.search(r"another ver", title, re.I) or re.match(r"\[AI Concepts", title, re.I))


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as res:
        return res.read()


def from_api():
    """(제목, 링크, YYYY-MM-DD) 목록"""
    data = json.loads(get(API_URL))
    return [(html.unescape(p["title"]), p["URL"], p["date"][:10]) for p in data["posts"]]


def from_rss():
    root = ET.fromstring(get(FEED_URL))
    return [
        (
            html.unescape(item.findtext("title") or ""),
            item.findtext("link") or "",
            parsedate_to_datetime(item.findtext("pubDate")).strftime("%Y-%m-%d"),
        )
        for item in root.iter("item")
    ]


def pick(items):
    posts, seen = [], set()
    for title, link, date in items:
        title = title.strip()
        if not title or skip(title) or title in seen:
            continue
        seen.add(title)
        posts.append(f"- [{title}]({link.strip().replace('http://', 'https://', 1)}) · {date}")
        if len(posts) == MAX_POSTS:
            break
    return posts


def fetch_posts():
    errors = []
    for name, source in (("API", from_api), ("RSS", from_rss)):
        try:
            return pick(source()), name
        except Exception as err:
            errors.append(f"{name}: {err}")
    raise RuntimeError(" / ".join(errors))


def report(msg: str):
    """콘솔과 Actions 실행 요약 페이지에 결과를 남긴다."""
    print(msg)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(msg + "\n")


def main():
    try:
        posts, source = fetch_posts()
    except Exception as err:  # 블로그 일시 장애로 README가 비지 않게
        report(f"⚠️ 블로그 피드를 읽지 못해 기존 목록을 유지합니다: {err}")
        return 0
    if not posts:
        report("⚠️ 글을 찾지 못해 기존 목록을 유지합니다")
        return 0

    block = f"{START}\n" + "\n".join(posts) + f"\n{END}"
    changed = []
    for readme in READMES:
        if not readme.exists():
            continue
        text = readme.read_text(encoding="utf-8")
        new = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: block, text, flags=re.S)
        if new != text:
            readme.write_text(new, encoding="utf-8")
            changed.append(readme.name)
    if changed:
        report(f"✅ {source}에서 블로그 글 {len(posts)}개를 읽어 {', '.join(changed)}를 갱신했습니다")
    else:
        report(f"✅ {source}에서 블로그 글 {len(posts)}개를 읽었고, 변경 사항은 없습니다")
    return 0


if __name__ == "__main__":
    sys.exit(main())
