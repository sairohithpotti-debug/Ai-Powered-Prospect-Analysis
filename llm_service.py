import json
import httpx
from app.config import settings
from app.schemas import LocationInfo, QueryIntent


class LLMService:
    def __init__(self) -> None:
        self.api_key = settings.llm_api_key
        self.model = settings.llm_model
        self.timeout = settings.request_timeout_seconds

    async def parse_query(self, raw_query: str) -> QueryIntent:
        if not self.api_key:
            return self._fallback_intent(raw_query)

        prompt = (
            "Extract JSON with keys: interest, audience, "
            "location (city, state, country), target_type (individual or business). "
            "Do not invent facts not implied by the query.\n"
            f"Query: {raw_query}"
        )
        payload = await self._call_gemini_json(prompt)
        if not isinstance(payload, dict) or not payload:
            return self._fallback_intent(raw_query)

        loc = payload.get("location")
        if not isinstance(loc, dict):
            loc = {}

        return QueryIntent(
            interest=str(payload.get("interest") or "").strip(),
            audience=str(payload.get("audience") or raw_query).strip(),
            location=LocationInfo(
                city=loc.get("city"),
                state=loc.get("state"),
                country=loc.get("country"),
            ),
            target_type=str(payload.get("target_type") or "individual").strip(),
        )

    async def is_relevant_candidate(
        self, candidate: dict, intent: QueryIntent
    ) -> bool:
        if not isinstance(candidate, dict):
            return False

        if not self.api_key:
            text = f"{candidate.get('snippet') or ''} {candidate.get('title') or ''}".lower()
            tokens = [
                t.lower()
                for t in [
                    intent.interest,
                    intent.location.city,
                    intent.location.country,
                ]
                if t
            ]
            return any(tok in text for tok in tokens)

        prompt = (
            "Decide if this public result matches the target interest/audience and/or "
            "location based ONLY on the provided snippet and title. "
            "Return JSON: {\"relevant\": true/false}.\n"
            f"Intent: {intent.model_dump_json()}\n"
            f"Candidate: {json.dumps(candidate, default=str)}"
        )
        result = await self._call_gemini_json(prompt)
        return bool(result.get("relevant")) if isinstance(result, dict) else False

    async def _call_gemini_json(self, prompt: str) -> dict:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={self.api_key}"
        )
        body = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"},
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(url, json=body)
                resp.raise_for_status()
                data = resp.json()
                if not isinstance(data, dict):
                    return {}
                candidates = data.get("candidates")
                if not isinstance(candidates, list) or not candidates:
                    return {}
                raw_text = (
                    candidates[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "")
                )
                parsed = json.loads(raw_text)
                if isinstance(parsed, dict):
                    return parsed
                if isinstance(parsed, list) and parsed and isinstance(parsed[0], dict):
                    return parsed[0]
                return {}
        except Exception:
            return {}

    @staticmethod
    def _fallback_intent(raw_query: str) -> QueryIntent:
        parts = raw_query.split(" in ")
        interest = parts[0].strip() if parts else raw_query
        location_str = parts[1].strip() if len(parts) > 1 else ""
        city = location_str.split(",")[0].strip() if location_str else None
        country = (
            location_str.split(",")[-1].strip()
            if "," in location_str
            else (location_str or None)
        )
        return QueryIntent(
            interest=interest,
            audience=raw_query,
            location=LocationInfo(city=city, country=country),
            target_type="individual",
        )
