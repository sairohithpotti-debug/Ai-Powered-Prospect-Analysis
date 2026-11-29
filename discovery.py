import asyncio
import re
from urllib.parse import urlparse
import httpx
from app.config import settings
from app.schemas import QueryIntent, SocialLink, SupportedPlatform

EMAIL_REGEX = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_REGEX = re.compile(r"(?:\+?\d[\d\s\-().]{7,}\d)")


class PlatformSearcher:
    platform: SupportedPlatform

    async def search(self, intent: QueryIntent) -> list[dict]:
        raise NotImplementedError


class GoogleDiscoverySearcher(PlatformSearcher):
    platform: SupportedPlatform = "Google"

    def __init__(self) -> None:
        self.api_key = settings.search_api_key
        self.timeout = settings.request_timeout_seconds

    async def search(self, intent: QueryIntent) -> list[dict]:
        if not self.api_key:
            return []

        loc_parts = [
            p
            for p in [
                intent.location.city,
                intent.location.state,
                intent.location.country,
            ]
            if p
        ]
        location_query = " ".join(loc_parts)
        query_str = f"{intent.audience or intent.interest} {location_query}".strip()

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(
                    "https://google.serper.dev/search",
                    headers={"X-API-KEY": self.api_key, "Content-Type": "application/json"},
                    json={"q": query_str, "num": settings.max_results_per_platform},
                )
                resp.raise_for_status()
                data = resp.json()
                organic = data.get("organic", []) if isinstance(data, dict) else []
                if not isinstance(organic, list):
                    organic = []
        except Exception:
            return []

        candidates: list[dict] = []
        for item in organic:
            if not isinstance(item, dict):
                continue
            link = item.get("link") or ""
            title = item.get("title") or ""
            snippet = item.get("snippet") or ""
            if not isinstance(link, str) or not isinstance(title, str):
                continue
            if not isinstance(snippet, str):
                snippet = str(snippet)

            platform = detect_platform_from_url(link)
            name = extract_candidate_name(title)
            if not name or not link or not platform:
                continue

            links: list[SocialLink] = [SocialLink(platform=platform, link=link)]
            for email in EMAIL_REGEX.findall(snippet):
                links.append(SocialLink(platform="Email", link=f"mailto:{email}"))
            for phone in PHONE_REGEX.findall(snippet):
                cleaned_phone = re.sub(r"[^\d+]", "", phone)
                if len(cleaned_phone) >= 8:
                    links.append(SocialLink(platform="WhatsApp", link=cleaned_phone))

            candidates.append(
                {
                    "name": name,
                    "location": ", ".join(loc_parts) or None,
                    "title": title,
                    "snippet": snippet,
                    "links": links,
                }
            )
        return candidates


def detect_platform_from_url(url: str) -> SupportedPlatform | None:
    host = urlparse(url).netloc.lower()
    mapping: list[tuple[str, SupportedPlatform]] = [
        ("linkedin.com", "LinkedIn"),
        ("x.com", "X"),
        ("twitter.com", "X"),
        ("youtube.com", "YouTube"),
        ("youtu.be", "YouTube"),
        ("instagram.com", "Instagram"),
        ("wa.me", "WhatsApp"),
        ("whatsapp.com", "WhatsApp"),
        ("facebook.com", "Facebook"),
        ("threads.net", "Threads"),
    ]
    for domain, platform in mapping:
        if domain in host:
            return platform
    return "Google" if host else None


def extract_candidate_name(title: str) -> str:
    cleaned = title.split("|")[0].split("-")[0].strip()
    return cleaned if len(cleaned) > 1 else ""


async def run_platform_discovery(intent: QueryIntent) -> list[dict]:
    searchers: list[PlatformSearcher] = [GoogleDiscoverySearcher()]
    tasks = [s.search(intent) for s in searchers]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    merged: list[dict] = []
    for res in results:
        if isinstance(res, list):
            for item in res:
                if isinstance(item, dict):
                    merged.append(item)
    return merged
