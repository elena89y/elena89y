"""블로그 RSS에서 최신 글을 읽어 README의 BLOG 영역을 갱신한다.

- 같은 글의 'Another Ver' 버전과 영어판([AI Concepts ...])은 중복이라 건너뛴다.
- 블로그 접속에 실패하면 README를 건드리지 않고 정상 종료한다(기존 목록 유지).
"""

import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path

FEED_URL = "https://iridescentseraphim.org/feed/"
README = Path(__file__).resolve().parent.parent / "README.md"
MAX_POSTS = 5
START, END = "<!-- BLOG:START -->", "<!-- BLOG:END -->"


def skip(title: str) -> bool:
    return bool(re.search(r"another ver", title, re.I) or re.match(r"\[AI Concepts", title, re.I))


def fetch_posts():
    req = urllib.request.Request(FEED_URL, headers={"User-Agent": "Mozilla/5.0 (profile-readme-updater)"})
    with urllib.request.urlopen(req, timeout=30) as res:
        root = ET.fromstring(res.read())

    posts, seen = [], set()
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        if not title or skip(title) or title in seen:
            continue
        seen.add(title)
        link = (item.findtext("link") or "").strip().replace("http://", "https://", 1)
        date = parsedate_to_datetime(item.findtext("pubDate")).strftime("%Y-%m-%d")
        posts.append(f"- [{title}]({link}) · {date}")
        if len(posts) == MAX_POSTS:
            break
    return posts


def main():
    try:
        posts = fetch_posts()
    except Exception as err:  # 블로그 일시 장애로 README가 비지 않게
        print(f"blog feed unavailable, keeping current list: {err}")
        return 0
    if not posts:
        print("no posts found, keeping current list")
        return 0

    text = README.read_text(encoding="utf-8")
    block = f"{START}\n" + "\n".join(posts) + f"\n{END}"
    new = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: block, text, flags=re.S)
    if new != text:
        README.write_text(new, encoding="utf-8")
        print("README updated")
    else:
        print("no change")
    return 0


if __name__ == "__main__":
    sys.exit(main())
