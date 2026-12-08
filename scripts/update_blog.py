"""블로그 RSS에서 최신 글을 읽어 README의 BLOG 영역을 갱신한다.

- 같은 글의 'Another Ver' 버전과 영어판([AI Concepts ...])은 중복이라 건너뛴다.
- 블로그 접속에 실패하면 README를 건드리지 않고 정상 종료한다(기존 목록 유지).
"""

import os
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


def report(msg: str):
    """콘솔과 Actions 실행 요약 페이지에 결과를 남긴다."""
    print(msg)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(msg + "\n")


def main():
    try:
        posts = fetch_posts()
    except Exception as err:  # 블로그 일시 장애로 README가 비지 않게
        report(f"⚠️ 블로그 피드를 읽지 못해 기존 목록을 유지합니다: {err}")
        return 0
    if not posts:
        report("⚠️ 글을 찾지 못해 기존 목록을 유지합니다")
        return 0

    text = README.read_text(encoding="utf-8")
    block = f"{START}\n" + "\n".join(posts) + f"\n{END}"
    new = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: block, text, flags=re.S)
    if new != text:
        README.write_text(new, encoding="utf-8")
        report(f"✅ 블로그 글 {len(posts)}개를 읽어 README를 갱신했습니다")
    else:
        report(f"✅ 블로그 글 {len(posts)}개를 읽었고, 변경 사항은 없습니다")
    return 0


if __name__ == "__main__":
    sys.exit(main())
