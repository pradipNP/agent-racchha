"""YouTube-specific URL builders and DOM selectors."""

from __future__ import annotations

from urllib.parse import quote_plus, urlparse, parse_qs


YOUTUBE_HOME = "https://www.youtube.com/"
YOUTUBE_SEARCH_RESULTS_SELECTOR = (
    "ytd-video-renderer a#video-title, "
    "a.yt-simple-endpoint.style-scope.ytd-video-renderer"
)
VIDEO_PLAYBACK_CHECK_SCRIPT = """
(() => {
  const video = document.querySelector('video');
  if (!video) {
    return false;
  }
  return !video.paused && video.readyState >= 2;
})()
"""
FIRST_SEARCH_RESULT_SCRIPT = f"""
(() => {{
  const link = document.querySelector('{YOUTUBE_SEARCH_RESULTS_SELECTOR}');
  return link ? link.href : null;
}})()
"""


def build_youtube_search_url(query: str) -> str:
    encoded = quote_plus(query.strip())
    return f"https://www.youtube.com/results?search_query={encoded}"


def url_contains_youtube(url: str) -> bool:
    host = urlparse(url).netloc.lower()
    return host.endswith("youtube.com") or host.endswith("youtube.co.in")


def url_contains_search_query(url: str, query: str) -> bool:
    parsed = urlparse(url)
    params = parse_qs(parsed.query)
    values = params.get("search_query", [])
    if not values:
        return False
    return values[0].strip().lower() == query.strip().lower()
