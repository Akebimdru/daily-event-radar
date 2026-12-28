#!/usr/bin/env python3
"""
Daily Simple-Participation Event Collector (KST 07:00 -> next day 06:59 window).
Pure Python 3.12 stdlib — no external dependencies required.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import email.utils
import hashlib
import html as html_lib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

KST = timezone(timedelta(hours=9))

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/125.0.0.0 Safari/537.36"
)

# Targeted Korean queries tailored to guaranteed rewards first, plus food gifticons, cash/vouchers, and public surveys/quizzes
NAVER_BLOG_QUERIES = [
    "전원 증정 이벤트 기프티콘 상품권",
    "100% 지급 이벤트 기프티콘 네이버페이",
    "참여자 전원 이벤트 기프티콘 설문 퀴즈",
    "선착순 기프티콘 상품권 이벤트",
    "꽝없는 이벤트 기프티콘 네이버페이",
    "공공기관 무로그인 이벤트 기프티콘",
    "설문조사 이벤트 기프티콘 상품권",
    "만족도 조사 이벤트 기프티콘",
    "퀴즈 이벤트 기프티콘 네이버폼 구글폼",
    "지자체 이벤트 상품권 기프티콘",
    "무료 경품 설문 퀴즈 기프티콘",
    "네이버페이 이벤트 설문 퀴즈 추첨",
    "편의점 상품권 이벤트 설문 퀴즈",
    "배달의민족 상품권 이벤트 추첨 퀴즈",
    "문화상품권 이벤트 설문 퀴즈",
    "스타벅스 기프티콘 이벤트 구글폼 네이버폼",
    "로그인 없이 응모 이벤트 기프티콘",
    "초성퀴즈 이벤트 기프티콘 상품권",
]

GOOGLE_NEWS_QUERIES = [
    "전원 증정 이벤트 기프티콘 OR 상품권 when:2d",
    "선착순 이벤트 기프티콘 OR 상품권 when:2d",
    "설문조사 이벤트 기프티콘 when:2d",
    "퀴즈 이벤트 기프티콘 OR 상품권 when:2d",
    "지자체 이벤트 상품권 OR 기프티콘 when:2d",
    "네이버페이 이벤트 지급 OR 추첨 when:2d",
]

# Hard exclusion keywords (spam, paid, referral, winner announcement, high-effort)
HARD_EXCLUDE_TITLE = [
    "당첨자 발표",
    "당첨자 안내",
    "당첨을 축하",
    "초대코드",
    "추천인 코드",
    "추천인코드",
    "레퍼럴",
    "부업 사이트",
    "설문조사 부업",
    "엠브레인 패널파워",
    "슈퍼워크",
    "쿠팡파트너스",
    "파트너스 활동",
    "내돈내산",
    "신용카드 발급",
    "계좌 개설",
    "신규 계좌",
    "카드 발급",
    "대출",
    "보험 상담",
    "리딩방",
    "토토",
    "공모전",
    "기자단 모집",
    "서포터즈 모집",
    "체험단 모집",
    "할인쿠폰",
    "할쿠",
    "특가",
    "핫딜",
    "최저가",
    "환불법",
    "대리응답",
    "AI 비서",
    "판매합니다",
    "양도합니다",
    "삽니다",
    "고향사랑기부",
    "연말정산",
    "답례품",
    "세액공제",
    "100원쿠폰",
    "100원 쿠폰",
    "멤버십 1개월",
]

HARD_EXCLUDE_BODY = [
    "구매인증",
    "구매 인증",
    "영수증 인증",
    "결제 고객 대상",
    "원 이상 구매",
    "신규 계좌 개설",
    "신용카드 신규 발급",
    "쿠팡 파트너스 활동의 일환",
    "일정액의 수수료를 제공받",
    "초대코드를 입력",
    "추천인 코드를 입력",
    "리뷰 작성 필수",
    "블로그 체험단",
]

# Required prize & event signals
PRIZE_KEYWORDS = [
    "기프티콘", "상품권", "스타벅스", "아메리카노", "커피", "메가커피", "컴포즈",
    "이디야", "투썸", "빽다방", "편의점", "CU", "GS25", "세븐일레븐", "이마트24",
    "배달의민족", "배민", "요기요", "치킨", "피자", "버거", "맥도날드", "올리브영",
    "다이소", "마트", "온누리", "백화점", "신세계", "롯데상품권", "문화상품권",
    "문상", "네이버페이", "네페", "카카오페이", "현금", "포인트", "모바일 쿠폰",
    "교환권", "기프트카드", "경품", "식권", "도시락", "라면", "음료", "케이크",
]

EVENT_KEYWORDS = [
    "이벤트", "설문", "퀴즈", "추첨", "응모", "참여", "조사", "투표",
    "구글폼", "네이버폼", "모아폼", "스모어", "경품",
]

FORM_DOMAINS = [
    "docs.google.com/forms",
    "forms.gle/",
    "form.naver.com",
    "naver.me/",
    "moaform.com",
    "smore.im",
    "walla.my",
    "tally.so",
    "surveymonkey.com",
    "typeform.com",
    "ksdc.re.kr",
    "ko.surveymonkey.com",
    "form.office.com",
    "forms.office.com",
    "answer.moaform.com",
    "metav.kr",
]

OFFICIAL_DOMAIN_SUFFIXES = (".go.kr", ".or.kr", ".re.kr", ".ac.kr", ".seoul.kr", ".gg.go.kr")

IGNORE_URL_SUBSTRINGS = [
    "blog.naver.com",
    "m.blog.naver.com",
    "postfiles.pstatic.net",
    "blogpfthumb-phinf.pstatic.net",
    "storep-phinf.pstatic.net",
    "ssl.pstatic.net",
    "static.nid.naver.com",
    "nid.naver.com",
    "section.blog.naver.com",
    "search.naver.com",
    "map.naver.com",
    "shopping.naver.com",
    "smartstore.naver.com",
    "link.coupang.com",
    "coupa.ng",
    "fonts.googleapis.com",
    "googletagmanager.com",
    "google-analytics.com",
    "w3.org",
    "schema.org",
    "facebook.com/tr",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".svg",
    ".css",
    ".js",
]

FOOD_KEYWORDS = [
    "기프티콘", "스타벅스", "아메리카노", "커피", "메가커피", "컴포즈", "이디야",
    "투썸", "빽다방", "편의점", "CU", "GS25", "세븐일레븐", "이마트24", "배달의민족",
    "배민", "요기요", "치킨", "피자", "버거", "맥도날드", "롯데리아", "도미노",
    "교촌", "BHC", "BBQ", "마트", "이마트", "홈플러스", "식권", "빵", "파리바게뜨",
    "뚜레쥬르", "베스킨", "배스킨", "설빙", "음료", "모바일 쿠폰", "교환권", "올리브영", "다이소",
]

CASH_VOUCHER_KEYWORDS = [
    "현금", "네이버페이", "네페", "카카오페이", "상품권", "문화상품권", "문상",
    "온누리", "백화점", "신세계", "롯데상품권", "해피머니", "기프트카드", "포인트",
    "머니", "지역화폐",
]

PUBLIC_SURVEY_KEYWORDS = [
    "공공기관", "지자체", "시청", "구청", "군청", "도청", "정부", "부처", "외교부",
    "교육부", "보건복지부", "국토", "환경부", "행안부", "공단", "공사", "진흥원",
    "연구원", "재단", "위원회", "센터", "협회", "국립", "한국", "대한", "서울시",
    "경기도", "부산시", "인천시", "대구시", "광주시", "대전시", "울산시", "세종시",
    "설문조사", "만족도 조사", "만족도조사", "수요조사", "인식조사", "의견수렴", "공공데이터",
]


def fetch_text(url: str, timeout: int = 10) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        return raw.decode("utf-8", errors="replace")


def clean_text(text: str) -> str:
    text = html_lib.unescape(text)
    text = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def compute_window(target_date_str: str | None, now_kst: datetime) -> tuple[str, datetime, datetime]:
    if target_date_str:
        target_dt = datetime.strptime(target_date_str, "%Y-%m-%d").replace(tzinfo=KST)
    else:
        # If run before 07:00 KST, the most recent completed 07:00 briefing is yesterday's date
        if now_kst.hour < 7:
            target_dt = (now_kst - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        else:
            target_dt = now_kst.replace(hour=0, minute=0, second=0, microsecond=0)

    window_end = target_dt.replace(hour=6, minute=59, second=59, microsecond=0)
    window_start = (target_dt - timedelta(days=1)).replace(hour=7, minute=0, second=0, microsecond=0)
    return target_dt.strftime("%Y-%m-%d"), window_start, window_end


def discover_naver_blog_urls(
    queries: list[str],
    prev_ymd: str,
    target_ymd: str,
    max_per_day: int = 90,
) -> dict[str, list[str]]:
    """Search Naver Blog for both prev_ymd and target_ymd with polite concurrency and retry."""

    def search_day(ymd: str, label: str) -> dict[str, list[str]]:
        day_map: dict[str, list[str]] = {}

        def run_query(q: str) -> tuple[str, list[str]]:
            encoded = urllib.parse.quote(q)
            search_url = (
                f"https://search.naver.com/search.naver?ssc=tab.blog.all"
                f"&query={encoded}&sm=tab_opt&nso=so%3Add%2Cp%3Afrom{ymd}to{ymd}"
            )
            page = ""
            for attempt in range(2):
                try:
                    page = fetch_text(search_url, timeout=10)
                    if "blog.naver.com/" in page:
                        break
                except Exception:
                    pass
                time.sleep(0.6 * (attempt + 1))
            if not page:
                return q, []
            found: list[str] = []
            seen_local: set[str] = set()
            for m in re.finditer(r"https?://blog\.naver\.com/([a-zA-Z0-9_-]+)/(\d+)", page):
                canonical = f"https://blog.naver.com/{m.group(1)}/{m.group(2)}"
                if canonical not in seen_local:
                    seen_local.add(canonical)
                    found.append(canonical)
            time.sleep(0.15)
            return q, found

        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            for q, urls in pool.map(run_query, queries):
                for u in urls:
                    day_map.setdefault(u, []).append(q)

        ordered = sorted(day_map.items(), key=lambda kv: -len(kv[1]))[:max_per_day]
        print(f"[INFO] Naver Blog ({label} {ymd}): {len(day_map)} raw -> kept {len(ordered)}")
        return dict(ordered)

    prev_map = search_day(prev_ymd, "prev-day")
    time.sleep(0.8)
    target_map = search_day(target_ymd, "target-day")
    combined: dict[str, list[str]] = {}
    for src in (prev_map, target_map):
        for u, qs in src.items():
            combined.setdefault(u, []).extend(qs)
    return combined


def extract_clean_outbound_urls(raw_html: str) -> tuple[list[str], list[str]]:
    """Extract direct form URLs and official org URLs from a mobile blog post HTML."""
    # Look inside se-main-container if available to avoid navigation/footer links
    m_main = re.search(r'<div class="se-main-container">(.*?)<div class="post_writer', raw_html, re.S)
    scope = m_main.group(1) if m_main else raw_html

    # Unescape escaped slashes inside JSON data-linkdata attributes too
    scope_unescaped = html_lib.unescape(scope).replace(r"\/", "/")
    raw_urls = re.findall(r'https?://[^\s"\'<>\\)\]}]+', scope_unescaped)

    form_urls: list[str] = []
    official_urls: list[str] = []
    seen: set[str] = set()

    for u in raw_urls:
        u = u.rstrip(".,;:!?\"'\\")
        low = u.lower()
        if any(ig in low for ig in IGNORE_URL_SUBSTRINGS):
            continue
        if u in seen:
            continue
        seen.add(u)

        if any(fd in low for fd in FORM_DOMAINS):
            form_urls.append(u)
            continue

        try:
            host = urllib.parse.urlparse(u).netloc.lower()
        except Exception:
            continue
        if any(host.endswith(suf) for suf in OFFICIAL_DOMAIN_SUFFIXES) or "/event" in low:
            official_urls.append(u)

    return form_urls[:8], official_urls[:5]


def fetch_naver_blog_post(blog_url: str, matched_queries: list[str]) -> dict[str, Any] | None:
    m = re.match(r"https?://blog\.naver\.com/([a-zA-Z0-9_-]+)/(\d+)", blog_url)
    if not m:
        return None
    blog_id, log_no = m.group(1), m.group(2)
    mobile_url = f"https://m.blog.naver.com/{blog_id}/{log_no}"

    try:
        raw_html = fetch_text(mobile_url, timeout=10)
    except Exception:
        return None

    # Exact millisecond publication timestamp
    m_ts = re.search(r'addDate["\'\s:=]+(\d{13})', raw_html)
    if not m_ts:
        return None
    pub_dt = datetime.fromtimestamp(int(m_ts.group(1)) / 1000.0, KST)

    # Title & author
    m_title = re.search(r'property="og:title"\s+content="([^"]*)"', raw_html)
    m_desc = re.search(r'property="og:description"\s+content="([^"]*)"', raw_html)
    m_nick = re.search(r'property="naverblog:nickname"\s+content="([^"]*)"', raw_html)

    title = clean_text(m_title.group(1)) if m_title else ""
    desc = clean_text(m_desc.group(1)) if m_desc else ""
    author = clean_text(m_nick.group(1)) if m_nick else blog_id

    if not title:
        return None

    # Clean paragraph text from SmartEditor
    paras = re.findall(r'<p class="se-text-paragraph[^>]*>(.*?)</p>', raw_html, re.S)
    clean_paras = []
    for p in paras:
        t = clean_text(re.sub(r"<[^>]+>", " ", p))
        if t:
            clean_paras.append(t)
    body = "\n".join(clean_paras) if clean_paras else desc

    form_urls, official_urls = extract_clean_outbound_urls(raw_html)

    return {
        "source_type": "naver_blog",
        "source_name": f"네이버 블로그 · {author}",
        "title": title,
        "summary_raw": desc,
        "body": body[:3500],
        "source_url": blog_url,
        "published_at": pub_dt,
        "form_urls": form_urls,
        "official_urls": official_urls,
        "matched_queries": matched_queries,
    }


def fetch_google_news_items(queries: list[str]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    seen_links: set[str] = set()

    def run_query(q: str) -> list[dict[str, Any]]:
        url = (
            f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}"
            f"&hl=ko&gl=KR&ceid=KR:ko"
        )
        try:
            xml_text = fetch_text(url, timeout=10)
            root = ET.fromstring(xml_text)
        except Exception:
            return []

        out: list[dict[str, Any]] = []
        for it in root.findall(".//item"):
            title_raw = it.findtext("title") or ""
            link = (it.findtext("link") or "").strip()
            pub_raw = it.findtext("pubDate") or ""
            source_el = it.find("source")
            media = source_el.text.strip() if source_el is not None and source_el.text else "Google 뉴스"
            if not title_raw or not link or not pub_raw:
                continue
            try:
                pub_dt = email.utils.parsedate_to_datetime(pub_raw).astimezone(KST)
            except Exception:
                continue
            # Strip trailing " - MediaName"
            title = re.sub(r"\s+-\s+[^-]+$", "", clean_text(title_raw)).strip()
            desc_raw = it.findtext("description") or ""
            desc = clean_text(re.sub(r"<[^>]+>", " ", desc_raw))
            out.append({
                "source_type": "google_news",
                "source_name": f"뉴스 · {media}",
                "title": title,
                "summary_raw": desc,
                "body": f"{title}\n{desc}",
                "source_url": link,
                "published_at": pub_dt,
                "form_urls": [],
                "official_urls": [],
                "matched_queries": [q],
            })
        return out

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        for batch in pool.map(run_query, queries):
            for row in batch:
                if row["source_url"] not in seen_links:
                    seen_links.add(row["source_url"])
                    items.append(row)
    return items


def extract_deadline(text: str, target_date: datetime) -> tuple[str, int]:
    """Return (display_deadline, days_left_for_sorting)."""
    # Explicit date patterns first (more accurate than relative words written yesterday)
    patterns = [
        r"(?:~|마감(?:일)?\s*[:：]?\s*|까지\s*[:：]?\s*)(?:202[67][.\-/년]\s*)?(\d{1,2})\s*[.\-/월]\s*(\d{1,2})\s*일?",
        r"(\d{1,2})\s*[./월]\s*(\d{1,2})\s*일?\s*(?:\([월화수목금토일]\))?\s*(?:마감|까지)",
        r"\[(\d{1,2})/(\d{1,2})\s*마감\]",
    ]
    candidates: list[tuple[int, str]] = []
    for pat in patterns:
        for m in re.finditer(pat, text):
            month, day = int(m.group(1)), int(m.group(2))
            if not (1 <= month <= 12 and 1 <= day <= 31):
                continue
            year = target_date.year
            # Handle Dec -> Jan rollover
            if target_date.month == 12 and month <= 3:
                year += 1
            elif target_date.month == 1 and month >= 11:
                year -= 1
            try:
                dl_dt = datetime(year, month, day, 23, 59, 59, tzinfo=KST)
            except ValueError:
                continue
            diff = (dl_dt.date() - target_date.date()).days
            if -3 <= diff <= 90:
                label = f"~{month}/{day}"
                if diff == 0:
                    label += " (오늘 마감)"
                elif diff > 0:
                    label += f" (D-{diff})"
                else:
                    label += " (마감)"
                candidates.append((diff, label))

    if candidates:
        # Prefer nearest upcoming deadline if multiple appear
        upcoming = [c for c in candidates if c[0] >= 0]
        if upcoming:
            upcoming.sort(key=lambda x: x[0])
            return upcoming[0][1], upcoming[0][0]
        candidates.sort(key=lambda x: x[0], reverse=True)
        return candidates[0][1], candidates[0][0]

    if re.search(r"오늘\s*마감", text):
        return "오늘 마감", 0
    if re.search(r"내일\s*마감", text):
        return "내일 마감", 1
    if "선착순" in text:
        return "선착순 (조기마감 주의)", 2
    return "본문 확인", 30


def extract_prizes(text: str) -> list[str]:
    found: list[str] = []
    rules = [
        ("스타벅스", r"스타벅스|스벅"),
        ("커피 기프티콘", r"아메리카노|메가커피|컴포즈|이디야|투썸|빽다방|커피\s*(?:쿠폰|기프티콘|교환권)"),
        ("편의점 상품권", r"편의점|CU\s*\d|GS25|세븐일레븐|이마트24"),
        ("배달 상품권", r"배달의민족|배민|요기요"),
        ("치킨/피자/버거", r"치킨|피자|버거|맥도날드|교촌|BHC|BBQ"),
        ("네이버페이", r"네이버페이|네페"),
        ("카카오페이", r"카카오페이"),
        ("문화상품권", r"문화상품권|문상|컬쳐랜드"),
        ("백화점/마트 상품권", r"백화점|신세계|롯데상품권|이마트|온누리|올리브영|다이소"),
        ("현금/포인트", r"현금|지역화폐|기프트카드|포인트"),
        ("모바일 기프티콘", r"기프티콘|모바일\s*상품권|모바일\s*쿠폰|교환권"),
    ]
    for label, pat in rules:
        if re.search(pat, text, re.I):
            found.append(label)

    # Extract notable monetary amount if present
    m_amt = re.search(r"(\d{1,2}(?:,\d{3})+원|\d{1,2}\s*만\s*원|\d\s*천\s*원)", text)
    if m_amt:
        amt = re.sub(r"\s+", "", m_amt.group(1))
        if found:
            found[0] = f"{found[0]} ({amt})"
        else:
            found.append(f"경품 {amt}")

    return found[:4] if found else ["경품/기프티콘"]


def extract_winner_count(text: str) -> str:
    if re.search(r"전원\s*(?:증정|지급|제공|당첨)|100%\s*(?:증정|지급|당첨)|참여자\s*전원|응모자\s*전원|무조건\s*(?:증정|지급)|꽝\s*없는", text):
        return "전원 증정"
    m = re.search(r"(?:총\s*|선착순\s*|추첨\s*)?(\d{1,4}(?:,\d{3})?)\s*명", text)
    if m:
        prefix = "선착순 " if "선착순" in m.group(0) else ""
        return f"{prefix}{m.group(1)}명"
    return ""


def detect_reward_type(title: str, body: str) -> tuple[str, int, str]:
    """Classify payout certainty: guaranteed (3) > first_come (2) > lottery (1)."""
    guaranteed_strong = (
        r"(?:참여자|응모자|설문자|가입자|방문자|누구나)?\s*전원\s*(?:증정|지급|제공|당첨|선물|받|~)|"
        r"전원\s*(?:증정|지급|제공|당첨)|"
        r"100%\s*(?:증정|지급|당첨|제공|받)|"
        r"무조건\s*(?:증정|지급|제공|받|당첨)|"
        r"꽝\s*없는|꽝없는|"
        r"참여만\s*해도\s*(?:100%|전원|지급|증정|받)|"
        r"확정\s*(?:지급|증정)"
    )
    first_come_pat = r"선착순|선착\s*\d+\s*명|선착\s*마감|예산\s*소진\s*시"
    title_has_guaranteed = bool(re.search(guaranteed_strong, title))
    title_has_first_come = bool(re.search(first_come_pat, title))
    title_has_lottery = bool(re.search(r"추첨|\d+\s*명\s*(?:추첨|증정|지급)", title))

    # 1. Explicit title signals take priority (most reliable)
    if title_has_guaranteed:
        return "guaranteed", 3, "💯 확정 지급 (전원/100%)"
    if title_has_first_come and not title_has_lottery:
        return "first_come", 2, "🏃 선착순 지급"
    if title_has_lottery:
        return "lottery", 1, "🎲 추첨 지급"

    # 2. Check body text carefully (exclude "추첨권 전원" / "당첨 시 즉시 지급" false positives)
    body_scope = body[:1600]
    cleaned_body = re.sub(r"(?:추첨권|응모권|당첨\s*시|당첨자)[^\n.]{0,18}(?:전원|지급|증정)", "", body_scope)
    if re.search(guaranteed_strong, cleaned_body):
        return "guaranteed", 3, "💯 확정 지급 (전원/100%)"
    if re.search(first_come_pat, cleaned_body):
        return "first_come", 2, "🏃 선착순 지급"
    return "lottery", 1, "🎲 추첨 지급"


def extract_quiz_hint(body: str) -> str:
    for line in body.split("\n"):
        cleaned = line.strip()
        if len(cleaned) < 10 or len(cleaned) > 110:
            continue
        m = re.search(r"(?:퀴즈\s*정답|초성\s*정답|정답은|정답\s*[:：])\s*(.+)", cleaned)
        if m and len(re.sub(r"[\s\-:：()\[\]]", "", m.group(1))) >= 2:
            return cleaned
    return ""


def build_summary(body: str, summary_raw: str, title: str) -> str:
    lines = [ln.strip() for ln in body.split("\n") if ln.strip()]
    picked: list[str] = []
    for ln in lines:
        if ln == title or len(ln) < 12:
            continue
        if any(skip in ln for skip in ["이웃추가", "서이추", "공감", "구독", "이전글", "다음글"]):
            continue
        picked.append(ln)
        if len(picked) >= 2:
            break
    result = " ".join(picked) if picked else summary_raw
    result = clean_text(result)
    if len(result) > 165:
        result = result[:162].rstrip() + "..."
    return result


def analyze_and_filter(raw: dict[str, Any], target_dt: datetime) -> dict[str, Any] | None:
    title = raw["title"]
    body = raw["body"]
    full_text = f"{title}\n{body}"

    # 1. Hard exclude spam/paid/winner/referral/high-effort
    for bad in HARD_EXCLUDE_TITLE:
        if bad in title:
            return None
    # For body, allow if it's a roundup mentioning something else, unless strong spam signal
    for bad in HARD_EXCLUDE_BODY:
        if bad in full_text:
            return None

    # 2. Must have BOTH prize signal AND event/participation signal
    if not any(kw.lower() in full_text.lower() for kw in PRIZE_KEYWORDS):
        return None
    if not any(kw in full_text for kw in EVENT_KEYWORDS):
        return None

    # 3. Extract deadline & drop already-expired events (ended before target date)
    deadline_str, days_left = extract_deadline(full_text, target_dt)
    if days_left < 0:
        return None

    # 4. Detect required info & barriers
    required_chips: list[str] = []
    warning_chips: list[str] = []
    score = 45

    form_urls = raw.get("form_urls", [])
    official_urls = raw.get("official_urls", [])

    has_no_login = bool(re.search(r"무로그인|로그인\s*없이|로그인\s*불필요|로그인\s*X|비회원\s*(?:참여|가능|응모)", full_text, re.I))
    has_google_form = any("google.com/forms" in u or "forms.gle" in u for u in form_urls) or ("구글폼" in full_text) or ("구글 폼" in full_text)
    has_naver_form = any("form.naver" in u or "naver.me" in u for u in form_urls) or ("네이버폼" in full_text) or ("네이버 폼" in full_text)
    has_other_form = bool(form_urls) and not (has_google_form or has_naver_form)
    has_name_phone = bool(re.search(r"이름|성함|전화번호|연락처|휴대폰|휴대전화|핸드폰|개인정보", full_text))
    has_survey = bool(re.search(r"설문|만족도|수요조사|의견\s*수렴", full_text))
    has_quiz = bool(re.search(r"퀴즈|초성|OX|정답", full_text, re.I))
    has_comment = bool(re.search(r"댓글\s*(?:이벤트|남기|작성|응모|참여)|응원\s*댓글", full_text))
    has_quick = bool(re.search(r"1분|30초|초간단|간단\s*참여|간단\s*응모|무료\s*경품", full_text))
    has_public = any(k in full_text for k in PUBLIC_SURVEY_KEYWORDS) or any(
        any(u.lower().endswith(s) or f"{s}/" in u.lower() for s in OFFICIAL_DOMAIN_SUFFIXES)
        for u in official_urls
    )

    if form_urls:
        score += 22
    if has_no_login:
        score += 18
        required_chips.append("무로그인")
    if has_google_form:
        score += 10
        required_chips.append("구글폼")
    elif has_naver_form:
        score += 8
        required_chips.append("네이버폼")
    elif has_other_form:
        score += 8
        required_chips.append("간편 설문폼")

    if has_name_phone:
        score += 8
        required_chips.append("이름·전화번호")
    if has_survey:
        score += 8
        required_chips.append("설문응답")
    if has_quiz:
        score += 8
        required_chips.append("퀴즈참여")
    if has_comment and not (has_survey or has_quiz):
        required_chips.append("댓글참여")
    if has_quick:
        score += 6
    if has_public:
        score += 10

    # Barrier detection (penalties)
    if re.search(r"회원가입\s*필수|신규\s*가입|앱\s*설치|앱\s*다운로드|어플\s*설치", full_text):
        score -= 22
        warning_chips.append("앱/가입 확인필요")
    elif re.search(r"로그인\s*후|로그인\s*필수", full_text) and not has_no_login:
        score -= 10
        warning_chips.append("로그인 필요 가능")

    if re.search(r"팔로우\s*필수|인스타\s*팔로우|리그램|스토리\s*공유|해시태그\s*필수|유튜브\s*구독\s*필수", full_text):
        score -= 18
        warning_chips.append("SNS 미션 포함")
    elif re.search(r"인스타그램|팔로우|유튜브\s*구독|이웃추가", full_text) and not has_no_login:
        score -= 8
        warning_chips.append("SNS 확인")

    # News articles rarely have direct forms; slightly lower simplicity score unless survey/quiz
    if raw["source_type"] == "google_news":
        score -= 10

    score = max(10, min(100, score))

    # Drop items that are clearly not simple participation
    if score < 35:
        return None

    if score >= 70 and not any("앱/가입" in w or "SNS 미션" in w for w in warning_chips):
        simplicity_tier = "ultra_simple"
        simplicity_label = "⚡ 초간단 (이름·번호/무로그인)"
    elif score >= 50:
        simplicity_tier = "simple"
        simplicity_label = "👍 간단 참여 (설문·퀴즈)"
    else:
        simplicity_tier = "check_needed"
        simplicity_label = "🔎 참여조건 확인"

    # Categories (multi-tag + primary)
    categories: list[str] = []
    if any(k.lower() in full_text.lower() for k in FOOD_KEYWORDS):
        categories.append("food_gifticon")
    if any(k.lower() in full_text.lower() for k in CASH_VOUCHER_KEYWORDS):
        categories.append("cash_voucher")
    if has_public or has_survey:
        categories.append("public_survey")
    if not categories:
        categories.append("food_gifticon")

    # Determine primary category
    if has_public and ("공공" in title or "지자체" in title or "정부" in title or "외교부" in title or "시청" in title or "구청" in title):
        primary_category = "public_survey"
    elif "cash_voucher" in categories and any(k in title for k in ["현금", "네이버페이", "카카오페이", "상품권", "백화점", "온누리"]):
        primary_category = "cash_voucher"
    elif "food_gifticon" in categories:
        primary_category = "food_gifticon"
    else:
        primary_category = categories[0]

    # Roundup detection (posts summarizing multiple events at once)
    is_roundup = bool(
        len(form_urls) >= 2
        or re.search(r"\d+\s*(?:곳|건|개)\s*(?:총정리|모음|정리|추천)|무료\s*경품\s*\d+곳|무료\s*이벤트\s*\d+건", title)
    )

    prizes = extract_prizes(f"{title}\n{body[:1200]}")
    winner_count = extract_winner_count(f"{title}\n{body[:1200]}")
    reward_type, reward_rank, reward_label = detect_reward_type(title, body)
    quiz_hint = extract_quiz_hint(body)
    summary = build_summary(body, raw["summary_raw"], title)

    # Best action link: direct form if single event with 1 form, else source guide + direct form list
    direct_urls = form_urls + [u for u in official_urls if u not in form_urls]
    primary_url = form_urls[0] if (len(form_urls) == 1 and not is_roundup) else raw["source_url"]

    pub_dt: datetime = raw["published_at"]
    event_id = hashlib.sha1(raw["source_url"].encode("utf-8")).hexdigest()[:12]

    return {
        "id": event_id,
        "title": title,
        "summary": summary,
        "published_at": pub_dt.isoformat(),
        "published_display": pub_dt.strftime("%m/%d %H:%M"),
        "source_type": raw["source_type"],
        "source_name": raw["source_name"],
        "source_url": raw["source_url"],
        "primary_url": primary_url,
        "direct_form_urls": form_urls,
        "official_urls": official_urls,
        "has_direct_form": len(form_urls) > 0,
        "is_roundup": is_roundup,
        "prizes": prizes,
        "winner_count": winner_count,
        "reward_type": reward_type,
        "reward_rank": reward_rank,
        "reward_label": reward_label,
        "deadline": deadline_str,
        "days_left": days_left,
        "categories": categories,
        "primary_category": primary_category,
        "required_info": required_chips if required_chips else ["단순 참여"],
        "warnings": warning_chips,
        "simplicity_score": score,
        "simplicity_tier": simplicity_tier,
        "simplicity_label": simplicity_label,
        "quiz_hint": quiz_hint,
        "is_public_org": has_public,
        "direct_link_count": len(direct_urls),
    }


def normalize_title_tokens(title: str) -> set[str]:
    cleaned = re.sub(r"[^가-힣a-zA-Z0-9\s]", " ", title.lower())
    return {tok for tok in cleaned.split() if len(tok) >= 2}


def deduplicate_events(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # Prioritize guaranteed -> first-come -> lottery, then highest simplicity score, then direct form
    ranked = sorted(
        events,
        key=lambda e: (e.get("reward_rank", 1), e["simplicity_score"], 1 if e["has_direct_form"] else 0, e["published_at"]),
        reverse=True,
    )
    kept: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    seen_forms: set[str] = set()
    kept_tokens: list[set[str]] = []

    for ev in ranked:
        if ev["source_url"] in seen_urls:
            continue
        # If single-event post shares the exact same direct form URL with a better post, skip duplicate
        if not ev["is_roundup"] and len(ev["direct_form_urls"]) == 1:
            f_url = ev["direct_form_urls"][0]
            if f_url in seen_forms:
                continue

        tokens = normalize_title_tokens(ev["title"])
        is_dup = False
        if len(tokens) >= 3:
            for prev_tokens in kept_tokens:
                inter = len(tokens & prev_tokens)
                union = len(tokens | prev_tokens)
                if union > 0 and (inter / union) >= 0.72:
                    is_dup = True
                    break
        if is_dup:
            continue

        seen_urls.add(ev["source_url"])
        if not ev["is_roundup"] and len(ev["direct_form_urls"]) == 1:
            seen_forms.add(ev["direct_form_urls"][0])
        kept_tokens.append(tokens)
        kept.append(ev)

    return kept


def sort_events(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        events,
        key=lambda e: (e.get("reward_rank", 1), e["simplicity_score"], 1 if e["has_direct_form"] else 0, e["published_at"]),
        reverse=True,
    )


def compute_stats(events: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "total": len(events),
        "guaranteed": sum(1 for e in events if e.get("reward_type") == "guaranteed"),
        "first_come": sum(1 for e in events if e.get("reward_type") == "first_come"),
        "ultra_simple": sum(1 for e in events if e["simplicity_tier"] == "ultra_simple"),
        "with_direct_form": sum(1 for e in events if e["has_direct_form"]),
        "food_gifticon": sum(1 for e in events if "food_gifticon" in e["categories"]),
        "cash_voucher": sum(1 for e in events if "cash_voucher" in e["categories"]),
        "public_survey": sum(1 for e in events if "public_survey" in e["categories"]),
        "closing_soon": sum(1 for e in events if 0 <= e["days_left"] <= 2),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect daily simple-participation Korean events.")
    parser.add_argument("--target-date", help="Briefing date YYYY-MM-DD in KST (default: auto based on 07:00 KST)")
    parser.add_argument("--output-dir", default="docs/data", help="Directory to write JSON outputs")
    parser.add_argument("--max-posts", type=int, default=130, help="Max unique Naver blog candidates to inspect")
    args = parser.parse_args()

    started = time.time()
    now_kst = datetime.now(KST)
    target_date_str, window_start, window_end = compute_window(args.target_date, now_kst)
    target_dt = datetime.strptime(target_date_str, "%Y-%m-%d").replace(tzinfo=KST)

    print(f"[INFO] Target briefing date: {target_date_str}")
    print(f"[INFO] Strict 24h window: {window_start.strftime('%Y-%m-%d %H:%M:%S')} ~ {window_end.strftime('%Y-%m-%d %H:%M:%S')} KST")
    print(f"[INFO] Current KST time : {now_kst.strftime('%Y-%m-%d %H:%M:%S KST')}")

    # 1. Discover candidates from both prev day (07:00~23:59) and target day (00:00~06:59 + realtime)
    prev_ymd = window_start.strftime("%Y%m%d")
    target_ymd = window_end.strftime("%Y%m%d")
    blog_url_map = discover_naver_blog_urls(
        NAVER_BLOG_QUERIES,
        prev_ymd=prev_ymd,
        target_ymd=target_ymd,
        max_per_day=max(40, args.max_posts // 2),
    )
    print(f"[INFO] Discovered {len(blog_url_map)} unique Naver Blog candidates ({prev_ymd} & {target_ymd})")

    raw_items: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futs = [pool.submit(fetch_naver_blog_post, u, qs) for u, qs in blog_url_map.items()]
        for fut in concurrent.futures.as_completed(futs):
            res = fut.result()
            if res is not None:
                raw_items.append(res)

    print(f"[INFO] Parsed {len(raw_items)} Naver Blog posts with exact timestamps")

    gnews_items = fetch_google_news_items(GOOGLE_NEWS_QUERIES)
    print(f"[INFO] Fetched {len(gnews_items)} Google News RSS items")
    raw_items.extend(gnews_items)

    # 2. Classify into strict 07:00~06:59 window vs after-cutoff (same day >= 07:00)
    in_window_analyzed: list[dict[str, Any]] = []
    after_cutoff_analyzed: list[dict[str, Any]] = []
    outside_count = 0

    for item in raw_items:
        pub_dt: datetime = item["published_at"]
        if window_start <= pub_dt <= window_end:
            analyzed = analyze_and_filter(item, target_dt)
            if analyzed:
                in_window_analyzed.append(analyzed)
        elif pub_dt > window_end and pub_dt <= now_kst + timedelta(minutes=10):
            analyzed = analyze_and_filter(item, target_dt)
            if analyzed:
                after_cutoff_analyzed.append(analyzed)
        else:
            outside_count += 1

    in_window_events = sort_events(deduplicate_events(in_window_analyzed))
    after_cutoff_events = sort_events(deduplicate_events(after_cutoff_analyzed))

    print(
        f"[INFO] Filtered result: {len(in_window_events)} in strict 07:00~06:59 window, "
        f"{len(after_cutoff_events)} after 07:00 cutoff, {outside_count} outside window"
    )

    payload = {
        "edition_date": target_date_str,
        "generated_at": now_kst.isoformat(),
        "generated_display": now_kst.strftime("%Y-%m-%d %H:%M KST"),
        "window": {
            "start": window_start.isoformat(),
            "end": window_end.isoformat(),
            "display": f"{window_start.strftime('%Y.%m.%d 07:00')} ~ {window_end.strftime('%Y.%m.%d 06:59')} KST",
        },
        "stats": compute_stats(in_window_events),
        "after_cutoff_stats": compute_stats(after_cutoff_events),
        "events": in_window_events,
        "after_cutoff_events": after_cutoff_events,
        "meta": {
            "sources_scanned": len(raw_items),
            "elapsed_seconds": round(time.time() - started, 2),
        },
    }

    out_dir = Path(args.output_dir)
    archive_dir = out_dir / "archive"
    archive_dir.mkdir(parents=True, exist_ok=True)

    # Save edition archive and latest.json
    archive_path = archive_dir / f"{target_date_str}.json"
    latest_path = out_dir / "latest.json"

    json_text = json.dumps(payload, ensure_ascii=False, indent=2)
    archive_path.write_text(json_text, encoding="utf-8")
    latest_path.write_text(json_text, encoding="utf-8")

    # Rebuild archive index (keep last 30 editions)
    archive_files = sorted(archive_dir.glob("*.json"), reverse=True)
    for stale in archive_files[30:]:
        try:
            stale.unlink()
        except OSError:
            pass
    archive_files = archive_files[:30]

    editions_index: list[dict[str, Any]] = []
    for af in archive_files:
        try:
            data = json.loads(af.read_text(encoding="utf-8"))
            editions_index.append({
                "date": data.get("edition_date", af.stem),
                "window_display": data.get("window", {}).get("display", ""),
                "total": data.get("stats", {}).get("total", 0),
                "ultra_simple": data.get("stats", {}).get("ultra_simple", 0),
                "after_cutoff_total": data.get("after_cutoff_stats", {}).get("total", 0),
                "file": f"data/archive/{af.name}",
            })
        except Exception:
            continue

    index_payload = {
        "updated_at": now_kst.isoformat(),
        "latest_date": target_date_str,
        "editions": editions_index,
    }
    (out_dir / "index.json").write_text(
        json.dumps(index_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"[OK] Saved {latest_path} and {archive_path} in {payload['meta']['elapsed_seconds']}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
