from app.schemas import Prospect, SocialLink


def consolidate_prospects(candidates: list[dict]) -> list[Prospect]:
    """Consolidates multiple profiles for the same person without merging different people."""
    grouped: dict[str, dict] = {}

    for item in candidates:
        name = item["name"].strip()
        location = (item.get("location") or "").strip()
        key = f"{name.lower()}::{location.lower()}"

        if key not in grouped:
            grouped[key] = {
                "name": name,
                "location": location or None,
                "links": [],
                "seen_links": set(),
            }

        for sl in item.get("links", []):
            link_key = (sl.platform, sl.link.strip().lower())
            if link_key not in grouped[key]["seen_links"]:
                grouped[key]["seen_links"].add(link_key)
                grouped[key]["links"].append(
                    SocialLink(platform=sl.platform, link=sl.link.strip())
                )

    return [
        Prospect(
            name=entry["name"],
            location=entry["location"],
            social_link=entry["links"],
        )
        for entry in grouped.values()
    ]
