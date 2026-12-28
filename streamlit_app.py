"""
InstaSave iOS - 깃허브 + 스트림릿(Streamlit Community Cloud) 올인원 웹 앱
==========================================================================
모바일(아이폰) 환경에 최적화된 인스타그램 릴스, 단일 사진, 다중 사진(캐러셀) 저장 앱입니다.

[GitHub에 함께 만들어야 할 requirements.txt 내용]
streamlit
yt-dlp
instaloader
requests

[선택: 인스타그램 차단(로그인 요구) 시 Streamlit Secrets 설정]
Streamlit Cloud 대시보드 -> Settings -> Secrets에 아래 둘 중 하나를 넣으면
클라우드 IP 제한 및 연령 제한 게시물도 우회할 수 있습니다 (부계정 권장):

# 방법 1 (가장 간단 - 추천):
IG_SESSIONID = "여기에_인스타_sessionid_값_붙여넣기"

# 방법 2 (Netscape 쿠키 파일 전체):
IG_COOKIES = '''
# Netscape HTTP Cookie File 내용 붙여넣기
'''
"""

import html
import io
import json
import os
import re
import tempfile
import zipfile
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import instaloader
import requests
import streamlit as st
import streamlit.components.v1 as components
import yt_dlp

# ================= 1. 페이지 기본 설정 =================
st.set_page_config(
    page_title="InstaSave iOS",
    page_icon="📥",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# ================= 2. iOS 스타일 커스텀 CSS =================
IOS_CUSTOM_CSS = """
<style>
/* iOS Safari 중첩 스크롤 충돌 완화 (우측 스크롤바 드래그 및 터치 스크롤 개선) */
html, body {
    height: auto !important;
    min-height: 100% !important;
    overflow-y: auto !important;
    overflow-x: hidden !important;
    -webkit-overflow-scrolling: touch !important;
    scroll-behavior: smooth !important;
}
.stApp,
div[data-testid="stAppViewContainer"],
section[data-testid="stMain"],
section.main {
    position: static !important;
    height: auto !important;
    min-height: 100% !important;
    max-height: none !important;
    overflow: visible !important;
}

/* 모바일 화면 여백 최적화 */
.block-container {
    padding-top: 1.5rem !important;
    padding-bottom: 5.5rem !important;
    max-width: 520px !important;
}

/* 상단 기본 헤더 및 푸터 간소화 */
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
header {background-color: transparent !important;}

/* 인스타그램 시그니처 그라데이션 타이틀 */
.ig-title {
    font-size: 2rem;
    font-weight: 800;
    letter-spacing: -0.03em;
    margin-bottom: 0.2rem;
    text-align: center;
}
.ig-gradient-text {
    background: linear-gradient(45deg, #f09433 0%, #e6683c 25%, #dc2743 50%, #cc2366 75%, #bc1888 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}
.ig-subtitle {
    text-align: center;
    font-size: 0.88rem;
    opacity: 0.72;
    margin-bottom: 1.4rem;
}

/* iOS 스타일 입력창 */
div[data-testid="stTextInput"] input {
    border-radius: 16px !important;
    padding: 0.75rem 1rem !important;
    font-size: 0.95rem !important;
}

/* 기본 버튼 (iOS 터치감 & 둥근 모서리) */
div.stButton > button,
div.stDownloadButton > button {
    width: 100%;
    border-radius: 16px !important;
    padding: 0.72rem 1rem !important;
    font-weight: 700 !important;
    font-size: 0.95rem !important;
    border: none !important;
    transition: transform 0.12s ease, opacity 0.15s ease !important;
}
div.stButton > button:active,
div.stDownloadButton > button:active {
    transform: scale(0.97) !important;
    opacity: 0.88 !important;
}

/* 메인 액션 버튼 (인스타 그라데이션) */
div.stButton > button[kind="primary"] {
    background: linear-gradient(45deg, #f09433 0%, #dc2743 50%, #bc1888 100%) !important;
    color: #ffffff !important;
    box-shadow: 0 6px 18px rgba(220, 39, 67, 0.25) !important;
}

/* 다운로드 버튼 (iOS 블루) */
div.stDownloadButton > button {
    background-color: #007AFF !important;
    color: #ffffff !important;
    box-shadow: 0 6px 16px rgba(0, 122, 255, 0.22) !important;
}

/* 카드 컨테이너 느낌 */
.ios-card {
    border-radius: 20px;
    padding: 1rem 1.1rem;
    border: 1px solid rgba(128, 128, 128, 0.18);
    background-color: rgba(128, 128, 128, 0.06);
    margin-bottom: 1rem;
}
.ios-badge {
    display: inline-block;
    font-size: 0.72rem;
    font-weight: 700;
    padding: 0.2rem 0.6rem;
    border-radius: 999px;
    background: rgba(225, 48, 108, 0.14);
    color: #E1306C;
}

/* 맨 위로 플로팅 버튼 (메인 DOM 직접 렌더링으로 100% 노출 보장) */
#instasave-scroll-top-btn {
    position: fixed;
    right: 16px;
    bottom: 92px;
    z-index: 999999;
    width: 46px;
    height: 46px;
    border-radius: 50%;
    border: 1px solid rgba(128, 128, 128, 0.28);
    background: rgba(255, 255, 255, 0.88);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    color: #1c1c1e !important;
    text-decoration: none !important;
    font-size: 20px;
    font-weight: 800;
    box-shadow: 0 6px 18px rgba(0, 0, 0, 0.16);
    display: flex;
    align-items: center;
    justify-content: center;
    opacity: 1;
    pointer-events: auto;
    transform: translateY(0) scale(1);
    transition: opacity 0.22s ease, transform 0.22s ease;
    -webkit-tap-highlight-color: transparent;
}
#instasave-scroll-top-btn.is-hidden {
    opacity: 0;
    pointer-events: none;
    transform: translateY(12px) scale(0.92);
}
#instasave-scroll-top-btn:active {
    transform: scale(0.9);
}
@media (prefers-color-scheme: dark) {
    #instasave-scroll-top-btn {
        background: rgba(44, 44, 46, 0.9);
        color: #f2f2f7 !important;
        border-color: rgba(255, 255, 255, 0.18);
    }
}
</style>
"""
st.markdown(IOS_CUSTOM_CSS, unsafe_allow_html=True)

# ================= 3. 상수 및 정규식 =================
IG_URL_REGEX = re.compile(
    r"^https?://(www\.)?instagram\.com/(reel|reels|p|tv)/([A-Za-z0-9_-]+)",
    re.IGNORECASE,
)

MOBILE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
    ),
    "Referer": "https://www.instagram.com/",
}


# ================= 4. 유틸리티 함수 =================
def parse_instagram_url(raw_url: str) -> Optional[Dict[str, str]]:
    """인스타그램 URL의 유효성을 검사하고 타입과 shortcode를 반환합니다."""
    cleaned = raw_url.strip()
    match = IG_URL_REGEX.match(cleaned)
    if not match:
        return None
    raw_type = match.group(2).lower()
    shortcode = match.group(3)
    media_type = "reel" if raw_type in ("reel", "reels", "tv") else "photo"
    return {"url": cleaned, "type": media_type, "shortcode": shortcode}


def get_secret_auth() -> Tuple[Optional[str], Optional[str]]:
    """
    Streamlit Cloud Secrets에서 인스타그램 인증 정보(IG_COOKIES 또는 IG_SESSIONID)를 읽어
    (임시 cookies.txt 경로, sessionid 문자열) 튜플을 반환합니다.
    """
    cookie_path: Optional[str] = None
    sessionid: Optional[str] = None

    try:
        raw_sessionid = str(st.secrets.get("IG_SESSIONID", "")).strip()
        raw_cookies = str(st.secrets.get("IG_COOKIES", "")).strip()

        if raw_sessionid:
            sessionid = raw_sessionid

        # IG_COOKIES가 있으면 임시 파일로 저장하고, 내부에서 sessionid도 함께 추출
        if raw_cookies:
            tmp = tempfile.NamedTemporaryFile(
                mode="w", suffix=".txt", delete=False, encoding="utf-8"
            )
            tmp.write(raw_cookies)
            tmp.close()
            cookie_path = tmp.name

            if not sessionid:
                for line in raw_cookies.splitlines():
                    parts = line.strip().split("\t")
                    if len(parts) >= 7 and parts[5] == "sessionid" and parts[6]:
                        sessionid = parts[6].strip()
                        break

        # IG_SESSIONID만 등록된 경우 yt-dlp에서도 쓸 수 있도록 최소 cookies.txt 자동 생성
        elif sessionid:
            tmp = tempfile.NamedTemporaryFile(
                mode="w", suffix=".txt", delete=False, encoding="utf-8"
            )
            tmp.write(
                "# Netscape HTTP Cookie File\n"
                f".instagram.com\tTRUE\t/\tTRUE\t2147483647\tsessionid\t{sessionid}\n"
            )
            tmp.close()
            cookie_path = tmp.name
    except Exception:
        pass

    return cookie_path, sessionid


def download_media_bytes(url: str) -> bytes:
    """
    서버 측에서 인스타그램 CDN 미디어 바이트를 직접 다운로드합니다.
    (아이폰 사파리의 CORS 차단 및 핫링크 제한을 완전히 우회합니다.)
    """
    resp = requests.get(url, headers=MOBILE_HEADERS, timeout=30)
    resp.raise_for_status()
    return resp.content


def create_zip_archive(items: List[Dict], shortcode: str) -> bytes:
    """다중 사진/영상(캐러셀)을 한 번에 저장할 수 있도록 ZIP 파일로 묶습니다."""
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for idx, item in enumerate(items, start=1):
            ext = "mp4" if item["type"] == "video" else "jpg"
            filename = f"InstaSave_{shortcode}_{idx}.{ext}"
            zf.writestr(filename, item["bytes"])
    zip_buffer.seek(0)
    return zip_buffer.getvalue()


# ================= 5. 미디어 추출 엔진 =================
def extract_with_ytdlp(url: str, cookie_path: Optional[str] = None) -> Optional[Dict]:
    """yt-dlp를 사용하여 릴스 및 동영상 게시물의 메타데이터와 원본 URL을 추출합니다."""
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "format": "best[ext=mp4]/best",
        "http_headers": MOBILE_HEADERS,
    }
    if cookie_path and os.path.exists(cookie_path):
        ydl_opts["cookiefile"] = cookie_path

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)
        if not info:
            return None

        raw_items = []
        entries = info.get("entries")
        if entries:
            for entry in entries:
                media_url = entry.get("url")
                if not media_url:
                    continue
                ext = (entry.get("ext") or "").lower()
                is_video = ext in ("mp4", "mov", "webm") or entry.get("vcodec") not in (None, "none")
                raw_items.append({"url": media_url, "type": "video" if is_video else "image"})
        else:
            media_url = info.get("url")
            if media_url:
                ext = (info.get("ext") or "").lower()
                is_video = ext in ("mp4", "mov", "webm") or info.get("vcodec") not in (None, "none")
                raw_items.append({"url": media_url, "type": "video" if is_video else "image"})

        if not raw_items:
            return None

        uploader = info.get("uploader_id") or info.get("uploader") or "instagram_user"
        author = uploader if uploader.startswith("@") else f"@{uploader}"
        caption = info.get("description") or info.get("title") or ""
        width = info.get("width")
        height = info.get("height")
        meta = f"{width} × {height} · HD" if width and height else f"원본 HD · {len(raw_items)}개 항목"

        return {
            "author": author,
            "caption": caption,
            "meta": meta,
            "raw_items": raw_items,
        }


def extract_with_instaloader(shortcode: str, sessionid: Optional[str] = None) -> Optional[Dict]:
    """instaloader를 사용하여 단일 사진 및 다중 사진(캐러셀)을 추출합니다."""
    loader = instaloader.Instaloader(
        download_pictures=False,
        download_videos=False,
        download_video_thumbnails=False,
        download_geotags=False,
        download_comments=False,
        save_metadata=False,
        quiet=True,
    )

    # Secrets에 sessionid가 있으면 인증 쿠키 주입 (연령/로그인 제한 우회)
    if sessionid:
        loader.context._session.cookies.set(
            "sessionid", sessionid, domain=".instagram.com"
        )

    post = instaloader.Post.from_shortcode(loader.context, shortcode)
    raw_items = []

    if post.typename == "GraphSidecar":
        for node in post.get_sidecar_nodes():
            if node.is_video and node.video_url:
                raw_items.append({"url": node.video_url, "type": "video"})
            elif node.display_url:
                raw_items.append({"url": node.display_url, "type": "image"})
    else:
        if post.is_video and post.video_url:
            raw_items.append({"url": post.video_url, "type": "video"})
        elif post.url:
            raw_items.append({"url": post.url, "type": "image"})

    if not raw_items:
        return None

    return {
        "author": f"@{post.owner_username}",
        "caption": post.caption or "",
        "meta": f"원본 HD · {len(raw_items)}개의 미디어" if len(raw_items) > 1 else "원본 HD",
        "raw_items": raw_items,
    }


def _extract_json_object(text: str, key: str) -> Optional[Dict]:
    """HTML/JS 문자열 안에서 특정 키에 해당하는 JSON 객체를 안전하게 디코딩합니다."""
    marker = f'"{key}":'
    idx = text.find(marker)
    if idx == -1:
        return None
    start = text.find("{", idx + len(marker))
    if start == -1:
        return None
    try:
        obj, _ = json.JSONDecoder().raw_decode(text, start)
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def extract_with_embed(shortcode: str, sessionid: Optional[str] = None) -> Optional[Dict]:
    """
    인스타그램 공식 임베드 페이지(/embed/captioned/)를 파싱하여
    일반 API 차단을 우회해 사진/캐러셀/영상을 추출합니다.
    """
    embed_url = f"https://www.instagram.com/p/{shortcode}/embed/captioned/"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
        "Referer": "https://www.instagram.com/",
    }
    cookies = {"sessionid": sessionid} if sessionid else None

    resp = requests.get(embed_url, headers=headers, cookies=cookies, timeout=20)
    resp.raise_for_status()
    page_html = resp.text

    raw_items: List[Dict[str, str]] = []
    author = "@instagram_user"
    caption = ""

    # 1차: 임베드 페이지 내장 JSON(shortcode_media) 파싱 시도
    normalized = page_html.replace('\\"', '"').replace("\\/", "/")
    media_obj = _extract_json_object(normalized, "shortcode_media")

    if media_obj:
        owner = media_obj.get("owner") or {}
        if owner.get("username"):
            author = f"@{owner['username']}"

        caption_edges = (
            media_obj.get("edge_media_to_caption", {}).get("edges") or []
        )
        if caption_edges:
            caption = caption_edges[0].get("node", {}).get("text", "")

        sidecar_edges = (
            media_obj.get("edge_sidecar_to_children", {}).get("edges") or []
        )
        if sidecar_edges:
            for edge in sidecar_edges:
                node = edge.get("node") or {}
                if node.get("is_video") and node.get("video_url"):
                    raw_items.append({"url": node["video_url"], "type": "video"})
                elif node.get("display_url"):
                    raw_items.append({"url": node["display_url"], "type": "image"})
        else:
            if media_obj.get("is_video") and media_obj.get("video_url"):
                raw_items.append({"url": media_obj["video_url"], "type": "video"})
            elif media_obj.get("display_url"):
                raw_items.append({"url": media_obj["display_url"], "type": "image"})

    # 2차: JSON이 숨겨진 경우 임베드 HTML의 미디어 태그 직접 추출
    if not raw_items:
        user_match = re.search(
            r'class="UsernameText"[^>]*>([^<]+)<', page_html
        )
        if user_match:
            author = f"@{html.unescape(user_match.group(1)).strip()}"

        vid_match = re.search(r'<video[^>]+src="([^"]+)"', page_html)
        if vid_match:
            raw_items.append({"url": html.unescape(vid_match.group(1)), "type": "video"})
        else:
            img_match = re.search(
                r'<img[^>]*class="[^"]*EmbeddedMediaImage[^"]*"[^>]*src="([^"]+)"',
                page_html,
            ) or re.search(
                r'<img[^>]*src="([^"]+)"[^>]*class="[^"]*EmbeddedMediaImage[^"]*"',
                page_html,
            )
            if img_match:
                raw_items.append(
                    {"url": html.unescape(img_match.group(1)), "type": "image"}
                )

    if not raw_items:
        return None

    return {
        "author": author,
        "caption": caption,
        "meta": f"원본 HD · {len(raw_items)}개의 미디어" if len(raw_items) > 1 else "원본 HD (Embed)",
        "raw_items": raw_items,
    }


def fetch_instagram_post(parsed: Dict[str, str]) -> Dict:
    """
    URL 타입에 따라 yt-dlp, instaloader, Embed 우회 파싱을 순차적으로 시도하고,
    추출된 모든 미디어의 실제 파일 바이트를 미리 확보합니다.
    """
    cookie_path, sessionid = get_secret_auth()
    errors: List[str] = []
    extracted = None

    try:
        # 릴스는 yt-dlp 우선, 사진 게시물(/p/)은 instaloader -> embed -> yt-dlp 순으로 시도
        engines = (
            [
                ("yt-dlp", lambda: extract_with_ytdlp(parsed["url"], cookie_path)),
                ("instaloader", lambda: extract_with_instaloader(parsed["shortcode"], sessionid)),
                ("embed", lambda: extract_with_embed(parsed["shortcode"], sessionid)),
            ]
            if parsed["type"] == "reel"
            else [
                ("instaloader", lambda: extract_with_instaloader(parsed["shortcode"], sessionid)),
                ("embed", lambda: extract_with_embed(parsed["shortcode"], sessionid)),
                ("yt-dlp", lambda: extract_with_ytdlp(parsed["url"], cookie_path)),
            ]
        )

        for name, engine_fn in engines:
            try:
                res = engine_fn()
                if res:
                    extracted = res
                    break
            except Exception as err:
                errors.append(f"{name}: {err}")
    finally:
        # 임시 쿠키 파일 안전하게 삭제
        if cookie_path and os.path.exists(cookie_path):
            try:
                os.remove(cookie_path)
            except OSError:
                pass

    if not extracted:
        err_text = "\n".join(errors)
        extra_tip = ""
        if not sessionid and (
            "isn't available to everyone" in err_text
            or "login" in err_text.lower()
            or "401" in err_text
        ):
            extra_tip = (
                "\n\n💡 이 게시물은 연령·로그인 제한이 걸려 있습니다. "
                "Streamlit 설정(Secrets)에 인스타 부계정의 `IG_SESSIONID`를 등록하면 불러올 수 있습니다."
            )
        raise RuntimeError(
            "미디어를 가져오지 못했습니다. 비공개 계정이거나 인스타그램 서버에서 일시적으로 요청을 제한했을 수 있습니다."
            f"{extra_tip}\n\n[오류 상세]\n{err_text}"
        )

    # 각 미디어 URL에서 실제 바이트 데이터 다운로드
    downloaded_items = []
    for item in extracted["raw_items"]:
        media_bytes = download_media_bytes(item["url"])
        downloaded_items.append(
            {
                "type": item["type"],
                "bytes": media_bytes,
            }
        )

    return {
        "shortcode": parsed["shortcode"],
        "url": parsed["url"],
        "author": extracted["author"],
        "caption": extracted["caption"],
        "meta": extracted["meta"],
        "items": downloaded_items,
        "fetched_at": datetime.now().strftime("%H:%M"),
    }


# ================= 6. 세션 상태 초기화 =================
if "current_result" not in st.session_state:
    st.session_state.current_result = None
if "history" not in st.session_state:
    st.session_state.history = []
if "url_input" not in st.session_state:
    st.session_state.url_input = ""


def reset_all():
    """입력창과 현재 불러온 미디어 결과를 모두 초기화합니다."""
    st.session_state.url_input = ""
    st.session_state.current_result = None


# ================= 7. 메인 UI 렌더링 =================
st.markdown(
    """
    <div id="instasave-top"></div>
    <div class="ig-title">Insta<span class="ig-gradient-text">Save</span></div>
    <div class="ig-subtitle">아이폰 Safari 최적화 · 인스타 릴스 & 사진 고화질 저장</div>
    """,
    unsafe_allow_html=True,
)

# 링크 입력 영역
url_input = st.text_input(
    label="인스타그램 링크",
    placeholder="https://www.instagram.com/reel/... 붙여넣기",
    label_visibility="collapsed",
    key="url_input",
)

# 아이폰 모바일에서도 가로로 나란히 유지되는 [붙여넣기] / [지우기] 툴바
CLIPBOARD_TOOLBAR_HTML = """
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, sans-serif; }
  body { background: transparent; overflow: hidden; }
  .toolbar {
      display: flex;
      gap: 8px;
      width: 100%;
      padding: 2px 0;
  }
  .ios-tool-btn {
      flex: 1;
      height: 44px;
      border-radius: 14px;
      border: 1px solid rgba(128, 128, 128, 0.22);
      background: rgba(128, 128, 128, 0.12);
      color: #1c1c1e;
      font-size: 14px;
      font-weight: 700;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      -webkit-tap-highlight-color: transparent;
      transition: transform 0.12s ease, opacity 0.15s ease;
  }
  .ios-tool-btn:active {
      transform: scale(0.96);
      opacity: 0.78;
  }
  .btn-paste {
      background: rgba(0, 122, 255, 0.12);
      border-color: rgba(0, 122, 255, 0.25);
      color: #007AFF;
  }
  .btn-clear {
      background: rgba(255, 59, 48, 0.10);
      border-color: rgba(255, 59, 48, 0.22);
      color: #FF3B30;
  }
  @media (prefers-color-scheme: dark) {
      .ios-tool-btn { color: #f2f2f7; }
      .btn-paste { background: rgba(10, 132, 255, 0.22); color: #64D2FF; }
      .btn-clear { background: rgba(255, 69, 58, 0.20); color: #FF6961; }
  }
</style>

<div class="toolbar">
  <button id="pasteBtn" class="ios-tool-btn btn-paste" type="button">📋 붙여넣기</button>
  <button id="clearBtn" class="ios-tool-btn btn-clear" type="button">✕ 지우기</button>
</div>

<script>
  // 부모 프레임(Streamlit)의 URL 입력창 탐색
  function getUrlInput() {
      const doc = window.parent.document;
      return (
          doc.querySelector('input[aria-label="인스타그램 링크"]') ||
          doc.querySelector('div[data-testid="stTextInput"] input')
      );
  }

  // React 제어 입력창 값을 안전하게 변경하고 Streamlit 상태와 즉시 동기화
  function setStreamlitInputValue(value) {
      const input = getUrlInput();
      if (!input) return false;

      const nativeSetter = Object.getOwnPropertyDescriptor(
          window.parent.HTMLInputElement.prototype,
          'value'
      ).set;

      input.focus();
      nativeSetter.call(input, value);
      input.dispatchEvent(new Event('input', { bubbles: true }));
      input.dispatchEvent(new Event('change', { bubbles: true }));
      input.dispatchEvent(new KeyboardEvent('keydown', {
          key: 'Enter',
          code: 'Enter',
          keyCode: 13,
          which: 13,
          bubbles: true
      }));
      input.blur();
      return true;
  }

  const pasteBtn = document.getElementById('pasteBtn');
  const clearBtn = document.getElementById('clearBtn');

  // 원터치 붙여넣기 (iOS Safari는 버튼 위에 '붙여넣기' 확인 팝업이 뜸)
  pasteBtn.addEventListener('click', async () => {
      try {
          const text = await navigator.clipboard.readText();
          if (text && text.trim()) {
              setStreamlitInputValue(text.trim());
              pasteBtn.textContent = '✅ 붙여넣기 완료';
          } else {
              pasteBtn.textContent = '클립보드 비어있음';
          }
      } catch (err) {
          // 권한 거부 시 입력창에 바로 포커스
          const input = getUrlInput();
          if (input) input.focus();
          pasteBtn.textContent = '입력창을 길게 눌러주세요';
      }
      setTimeout(() => { pasteBtn.textContent = '📋 붙여넣기'; }, 1600);
  });

  // 원터치 지우기
  clearBtn.addEventListener('click', () => {
      setStreamlitInputValue('');
      clearBtn.textContent = '🧹 지움';
      setTimeout(() => { clearBtn.textContent = '✕ 지우기'; }, 1200);
  });
</script>
"""
components.html(CLIPBOARD_TOOLBAR_HTML, height=52)

# 메인 액션 버튼 (모바일 전체 너비 적용)
fetch_clicked = st.button("🔍 미디어 불러오기", type="primary", use_container_width=True)

if st.session_state.current_result:
    st.button("🔄 결과 화면 초기화", on_click=reset_all, use_container_width=True)

# 불러오기 버튼 클릭 처리
if fetch_clicked:
    if not url_input.strip():
        st.warning("인스타그램 릴스 또는 게시물 링크를 먼저 붙여넣어 주세요.")
    else:
        parsed_url = parse_instagram_url(url_input)
        if not parsed_url:
            st.error("올바른 인스타그램 링크가 아닙니다. (/reel/ 또는 /p/ 주소인지 확인해 주세요.)")
        else:
            with st.spinner("인스타그램에서 고화질 원본을 추출하는 중..."):
                try:
                    result_data = fetch_instagram_post(parsed_url)
                    st.session_state.current_result = result_data

                    # 최근 기록 추가 (중복 제거, 최대 10개 유지)
                    st.session_state.history = [
                        h for h in st.session_state.history if h["url"] != result_data["url"]
                    ]
                    st.session_state.history.insert(
                        0,
                        {
                            "url": result_data["url"],
                            "author": result_data["author"],
                            "meta": result_data["meta"],
                            "fetched_at": result_data["fetched_at"],
                        },
                    )
                    st.session_state.history = st.session_state.history[:10]
                    st.success("추출 완료! 아래에서 미리보기 및 저장을 진행하세요.")
                except Exception as exc:
                    st.error(str(exc))

# ================= 8. 결과 미리보기 및 다운로드 =================
res = st.session_state.current_result
if res:
    st.markdown("---")
    media_count = len(res["items"])
    badge_label = "REELS 🎬" if media_count == 1 and res["items"][0]["type"] == "video" else f"MEDIA ({media_count})"

    st.markdown(
        f"""
        <div class="ios-card">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <div>
                    <div style="font-weight:700; font-size:1rem;">{res['author']}</div>
                    <div style="font-size:0.78rem; opacity:0.65;">{res['meta']}</div>
                </div>
                <span class="ios-badge">{badge_label}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 다중 항목일 경우 전체 ZIP 다운로드 버튼 제공
    if media_count > 1:
        zip_bytes = create_zip_archive(res["items"], res["shortcode"])
        st.download_button(
            label=f"📦 전체 {media_count}개 한 번에 저장 (.ZIP)",
            data=zip_bytes,
            file_name=f"InstaSave_{res['shortcode']}_all.zip",
            mime="application/zip",
            key=f"dl_zip_{res['shortcode']}",
        )

    # 개별 미디어 렌더링 및 다운로드 버튼
    for idx, item in enumerate(res["items"], start=1):
        if media_count > 1:
            st.caption(f"항목 {idx} / {media_count}")

        if item["type"] == "video":
            st.video(item["bytes"])
            st.download_button(
                label=f"⬇️ 릴스/영상 고화질 저장 ({idx})" if media_count > 1 else "⬇️ 릴스 고화질 저장 (MP4)",
                data=item["bytes"],
                file_name=f"InstaSave_{res['shortcode']}_{idx}.mp4",
                mime="video/mp4",
                key=f"dl_vid_{res['shortcode']}_{idx}",
            )
        else:
            st.image(item["bytes"], use_container_width=True)
            st.download_button(
                label=f"⬇️ 사진 고화질 저장 ({idx})" if media_count > 1 else "⬇️ 사진 고화질 저장 (JPG)",
                data=item["bytes"],
                file_name=f"InstaSave_{res['shortcode']}_{idx}.jpg",
                mime="image/jpeg",
                key=f"dl_img_{res['shortcode']}_{idx}",
            )

    # 캡션 복사 영역 (Streamlit st.code의 우측 상단 원터치 복사 기능 활용)
    if res["caption"]:
        with st.expander("📝 게시물 캡션 보기 / 복사"):
            st.code(res["caption"], language=None)

# ================= 9. 아이폰 사진첩 저장 가이드 & 최근 기록 =================
st.markdown("---")
with st.expander(" 아이폰 사진 앱(갤러리)에 저장하는 방법"):
    st.markdown(
        """
        1. 파란색 **저장 버튼**을 누른 뒤 팝업에서 **'다운로드'**를 탭하세요.
        2. Safari 주소창 옆의 **파란색 아래 화살표(⬇️) → 다운로드**를 엽니다.
        3. 받은 파일 선택 → 왼쪽 하단 **공유(⬆️) → '비디오 저장' 또는 '이미지 저장'**을 누르면 아이폰 사진 앱에 바로 저장됩니다!
        4. **앱처럼 쓰기**: Safari 하단 공유(⬆️) → **'홈 화면에 추가'**를 해두면 앱 아이콘으로 바로 열 수 있습니다.
        """
    )

if st.session_state.history:
    with st.expander(f"📂 이번 세션 최근 기록 ({len(st.session_state.history)})"):
        for h in st.session_state.history:
            st.markdown(f"- **{h['author']}** ({h['meta']}) · `{h['fetched_at']}`  \n  {h['url']}")

# ================= 10. 맨 위로 플로팅 버튼 =================
# iframe 없이 메인 DOM에 직접 배치하여 모바일 Safari에서도 확실하게 렌더링
st.markdown(
    '<a id="instasave-scroll-top-btn" href="#instasave-top" aria-label="맨 위로 이동">↑</a>',
    unsafe_allow_html=True,
)

# 최상단 앵커(#instasave-top) 가시성 감지 및 부드러운 최상단 이동 보조 스크립트
SCROLL_TOP_HELPER_HTML = """
<script>
(function () {
    const doc = window.parent.document;
    const win = window.parent;
    const btn = doc.getElementById('instasave-scroll-top-btn');
    const topAnchor = doc.getElementById('instasave-top');
    if (!btn || !topAnchor) return;

    // 최상단 영역이 화면에 보이면 버튼 숨김, 아래로 내리면 자동 표시
    if ('IntersectionObserver' in win) {
        if (win.__instasaveTopObserver) {
            win.__instasaveTopObserver.disconnect();
        }
        const observer = new win.IntersectionObserver(
            (entries) => {
                const isAtTop = entries[0] && entries[0].isIntersecting;
                btn.classList.toggle('is-hidden', isAtTop);
            },
            { threshold: 0.05 }
        );
        observer.observe(topAnchor);
        win.__instasaveTopObserver = observer;
    }

    // 클릭 시 모든 스크롤 컨테이너와 최상단 앵커를 부드럽게 맨 위로 이동
    btn.onclick = (e) => {
        e.preventDefault();
        try {
            topAnchor.scrollIntoView({ behavior: 'smooth', block: 'start' });
        } catch (_) {}

        try {
            win.scrollTo({ top: 0, behavior: 'smooth' });
        } catch (_) {
            win.scrollTo(0, 0);
        }

        // 혹시 남아있는 내부 스크롤 컨테이너가 있다면 함께 최상단으로 초기화
        doc.querySelectorAll('section, div').forEach((el) => {
            if (el.scrollTop > 0) {
                try {
                    el.scrollTo({ top: 0, behavior: 'smooth' });
                } catch (_) {
                    el.scrollTop = 0;
                }
            }
        });
    };
})();
</script>
"""
components.html(SCROLL_TOP_HELPER_HTML, height=1)
