#!/usr/bin/env python3
"""Collect recent items from official product/news RSS feeds into updates.json.

This uses only Python's standard library; no API key or paid service is needed.
Feeds are intentionally limited to publisher-owned domains.
"""
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse, urlencode
import json
import re
import xml.etree.ElementTree as ET
import os

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "updates.json"
MAX_ITEMS_PER_FEED = 20
MAX_AGE_DAYS = 180
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '').strip()
GEMINI_MODEL = os.environ.get('GEMINI_MODEL', 'gemini-3.5-flash-lite')
YOUTUBE_API_KEY = os.environ.get('YOUTUBE_API_KEY', '').strip()
YOUTUBE_SEARCH_LIMIT = 12
USER_AGENT = "FeatureFlowUpdateCollector/1.0 (+https://github.com/supriyamaheshtawade/featureflow-app)"

# Official publisher feeds. Some followed products do not publish a public RSS feed;
# see the feed note in updates.json for the current coverage limitations.
FEEDS = [
    {
        "app": "ChatGPT",
        "name": "OpenAI News",
        "url": "https://openai.com/news/rss.xml",
        "domains": {"openai.com"},
        "keywords": ("chatgpt", "gpt", "codex", "sora", "voice", "canvas", "operator", "image", "agent", "deep research", "study mode", "search"),
    },
    {
        "app": "Google Gemini",
        "name": "Google AI",
        "url": "https://blog.google/technology/ai/rss/",
        "domains": {"blog.google"},
        "keywords": ("gemini", "google ai", "ai mode", "nanobanana", "nano banana", "deep research", "veo", "imagen"),
    },
    {
        "app": "Google Gemini",
        "name": "Google DeepMind",
        "url": "https://deepmind.google/blog/rss.xml",
        "domains": {"deepmind.google"},
        "keywords": ("gemini", "gemma", "veo", "imagen", "alphafold", "ai assistant", "model"),
    },
    {
        "app": "Canva",
        "name": "Canva Engineering",
        "url": "https://www.canva.dev/blog/engineering/feed.xml",
        "domains": {"canva.dev"},
        "keywords": ("ai", "design", "magic", "canva", "visual", "editor", "create"),
    },
    {
        "app": "Instagram",
        "name": "Meta Newsroom",
        "url": "https://about.fb.com/news/feed/",
        "domains": {"about.fb.com"},
        "keywords": ("instagram", "threads", "creator", "reels", "ai"),
    },
]

def clean_html(value):
    value = unescape(value or "")
    value = re.sub(r"<(?:script|style).*?>.*?</(?:script|style)>", " ", value, flags=re.I | re.S)
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", value).strip()[:1200]

def child_text(element, names):
    for child in element:
        tag = child.tag.rsplit("}", 1)[-1].lower()
        if tag in names:
            if tag == "link":
                href = child.attrib.get("href")
                if href:
                    return href.strip()
            return "".join(child.itertext()).strip()
    return ""

def item_date(raw):
    if not raw:
        return ""
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        try:
            dt = parsedate_to_datetime(raw)
        except (TypeError, ValueError, OverflowError):
            return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).date().isoformat()

def parse_feed(xml_bytes, config):
    root = ET.fromstring(xml_bytes)
    found = []
    # RSS 2.0 items and Atom entries.
    nodes = [node for node in root.iter() if node.tag.rsplit("}", 1)[-1].lower() in {"item", "entry"}]
    for node in nodes[:MAX_ITEMS_PER_FEED]:
        title = clean_html(child_text(node, {"title"}))
        link = child_text(node, {"link"})
        if not link:
            guid = child_text(node, {"guid", "id"})
            link = guid if guid.startswith("http") else ""
        description = clean_html(child_text(node, {"description", "summary", "content", "encoded"}))
        raw_date = child_text(node, {"pubdate", "published", "updated", "date"})
        date = item_date(raw_date)
        if not title or not link:
            continue
        host = (urlparse(link).hostname or "").lower()
        if not any(host == domain or host.endswith("." + domain) for domain in config["domains"]):
            # Never publish a third-party redirect or unrelated link as an official source.
            continue
        if date:
            try:
                if datetime.fromisoformat(date).date() < (datetime.now(timezone.utc) - timedelta(days=MAX_AGE_DAYS)).date():
                    continue
            except ValueError:
                pass
        text = (title + " " + description).lower()
        # Exclude broad roundups, customer stories and research articles that are not
        # actionable product-feature announcements for a learner.
        non_feature_patterns = (
            r"\\b(20\\d{2} highlights|year in review|roundup|customer story|customer stories|case study|case studies)\\b",
            r"\\b(report|research paper|measuring|how we built|beyond your means)\\b",
            r"\\b(disrupting the connectivity|election report)\\b",
        )
        if any(re.search(pattern, title.lower()) for pattern in non_feature_patterns):
            continue
        if not any(word in text for word in config["keywords"]):
            continue
        found.append({
            "title": title,
            "app": config["app"],
            "date": date,
            "status": "Official announcement",
            "importance": "Major" if any(word in text for word in ("launch", "introducing", "available", "rolling out", "release", "new feature")) else "Minor",
            "description": description or "Official announcement. Open the source for full details.",
            "uses": "",
            "steps": "1. Open the official source.\n2. Check whether the feature is available on your account and plan.\n3. Try it in the relevant app.",
            "availability": "India and plan availability have not been independently verified. Check the official announcement and your account.",
            "source": link,
            "video": "",
            "_source": config["name"],
        })
    return found


def find_youtube_tutorials(item):
    query = item.get('app', '') + ' ' + item.get('title', '') + ' beginner tutorial'
    item['youtube_search_url'] = 'https://www.youtube.com/results?' + urlencode({'search_query': query})
    if not YOUTUBE_API_KEY:
        item.setdefault('tutorial_videos', [])
        return item
    params = urlencode({'part':'snippet','q':query,'type':'video','maxResults':3,'regionCode':'IN','relevanceLanguage':'en','safeSearch':'strict','videoEmbeddable':'true','order':'relevance','key':YOUTUBE_API_KEY})
    request = Request('https://www.googleapis.com/youtube/v3/search?' + params, headers={'User-Agent': USER_AGENT})
    try:
        with urlopen(request, timeout=20) as response:
            payload = json.loads(response.read().decode('utf-8'))
        videos = []
        for result in payload.get('items', []):
            video_id = (result.get('id') or {}).get('videoId')
            snippet = result.get('snippet') or {}
            if video_id:
                videos.append({'video_id':video_id,'title':clean_html(snippet.get('title','')),'channel':clean_html(snippet.get('channelTitle','')),'published_at':snippet.get('publishedAt',''),'thumbnail':((snippet.get('thumbnails') or {}).get('medium') or {}).get('url',''),'url':'https://www.youtube.com/watch?v='+video_id})
        item['tutorial_videos'] = videos
        item['tutorial_video_status'] = 'YouTube results found' if videos else 'No matching videos found'
    except Exception as exc:
        item['tutorial_videos'] = []
        item['tutorial_video_status'] = 'YouTube search unavailable'
        item['youtube_search_error'] = type(exc).__name__
    return item

def make_beginner_guide(item):
    """Use an optional Gemini free-tier key; never fabricate a guide on failure."""
    if not GEMINI_API_KEY:
        item["guide_status"] = "Needs tutorial"
        item["uses"] = ""
        item["steps"] = ""
        return item
    prompt = (
        "Create a beginner-friendly guide in plain English using ONLY the announcement facts below. "
        "Never invent menu names, buttons, plan access, country availability or steps. "
        "If the source lacks exact UI instructions, say that clearly. Return valid JSON with string fields "
        "simple_explanation, what_changed, practical_uses, beginner_steps, example_prompt, availability. "
        "App: " + item["app"] + "\\nTitle: " + item["title"] + "\\nDate: " + item.get("date","") +
        "\\nAnnouncement: " + item.get("description","") + "\\nOfficial URL: " + item["source"]
    )
    body = json.dumps({"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"temperature":0.2,"responseMimeType":"application/json"}}).encode()
    req = Request("https://generativelanguage.googleapis.com/v1beta/models/" + GEMINI_MODEL + ":generateContent", data=body, headers={"Content-Type":"application/json","x-goog-api-key":GEMINI_API_KEY}, method="POST")
    try:
        with urlopen(req, timeout=45) as response:
            result = json.loads(response.read().decode())
        guide = json.loads(result["candidates"][0]["content"]["parts"][0]["text"])
        item["description"] = guide.get("simple_explanation") or item.get("description","")
        item["what_changed"] = guide.get("what_changed","")
        item["uses"] = guide.get("practical_uses","")
        item["steps"] = guide.get("beginner_steps","")
        item["example_prompt"] = guide.get("example_prompt","")
        item["availability"] = guide.get("availability","Not stated in the official announcement.")
        item["guide_status"] = "AI guide generated"
    except Exception as exc:
        item["guide_status"] = "Needs tutorial"
        item["uses"] = "The optional free AI service was unavailable or its quota was reached. No tutorial was invented."
        item["steps"] = ""
        item["guide_error"] = type(exc).__name__
    return item


def main():
    existing = {}
    if OUTPUT.exists():
        try:
            existing = json.loads(OUTPUT.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            existing = {}
    previous = existing.get("updates", [])
    by_key = {}
    for item in previous:
        if isinstance(item, dict) and item.get("title") and item.get("app"):
            key = (item["app"].strip().lower(), item["title"].strip().lower(), item.get("date", ""))
            by_key[key] = item

    failures = []
    checked = 0
    for feed in FEEDS:
        try:
            request = Request(feed["url"], headers={"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml"})
            with urlopen(request, timeout=25) as response:
                payload = response.read(4_000_000)
            items = parse_feed(payload, feed)
            checked += 1
            for item in items:
                key = (item["app"].lower(), item["title"].lower(), item["date"])
                by_key[key] = item
        except Exception as exc:
            failures.append(f'{feed["name"]}: {type(exc).__name__}')

    updates = list(by_key.values())
    # Rebuild old placeholder guides and attach YouTube resources.
    youtube_searches = 0
    for item in updates:
        if not item.get("tutorial_videos") and youtube_searches < YOUTUBE_SEARCH_LIMIT:
            find_youtube_tutorials(item)
            if YOUTUBE_API_KEY:
                youtube_searches += 1
        elif not item.get("youtube_search_url"):
            item["youtube_search_url"] = "https://www.youtube.com/results?" + urlencode({"search_query": item.get("app", "") + " " + item.get("title", "") + " beginner tutorial"})
        if (not item.get("uses") or "Read the official announcement" in item.get("uses", "") or "A detailed tutorial is not available yet" in item.get("uses", "") or not item.get("steps")):
            make_beginner_guide(item)
        elif not item.get("guide_status"):
            item["guide_status"] = "Needs tutorial"
    updates.sort(key=lambda item: item.get("date", ""), reverse=True)
    # Keep a manageable history while preserving previously collected entries.
    updates = updates[:250]
    now = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    note = (
        "Automatically collected daily from official publisher feeds. Tap Check Latest Updates in FeatureFlow to import new items. "
        "Automatic feed coverage currently includes OpenAI, Google AI/DeepMind, Canva Engineering and Meta Newsroom (Instagram mentions). "
        "Claude/Anthropic and Runway do not currently have verified official RSS feeds in this collector; their updates are not claimed to be covered. "
        "Without the optional AI key, collected entries contain publisher summaries only; missing tutorial sections are left clearly unfilled rather than replaced with generic instructions. India/plan availability must be checked at the official source."
    )
    result = {"lastUpdated": now, "note": note, "feedsChecked": checked, "feedErrors": failures, "updates": updates}
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Checked {checked}/{len(FEEDS)} feeds; saved {len(updates)} updates; feed errors: {len(failures)}")

if __name__ == "__main__":
    main()
