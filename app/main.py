from fastapi import FastAPI, HTTPException
from app.platforms.discovery import run_platform_discovery
from app.schemas import ProspectRequest, ProspectResponse
from app.services.deduplication_service import consolidate_prospects
from app.services.llm_service import LLMService

app = FastAPI(
    title="AI-Powered Multi-Platform Prospect Discovery API",
    version="1.0.0",
)
llm_service = LLMService()


@app.post("/prospect-discovery", response_model=ProspectResponse)
async def discover_prospects(payload: ProspectRequest) -> ProspectResponse:
    try:
        intent = await llm_service.parse_query(payload.query)
        raw_candidates = await run_platform_discovery(intent)

        relevant_candidates = []
        for candidate in raw_candidates:
            if await llm_service.is_relevant_candidate(candidate, intent):
                relevant_candidates.append(candidate)

        prospects = consolidate_prospects(relevant_candidates)
        return ProspectResponse(
            success=True,
            query=payload.query,
            total_prospects=len(prospects),
            prospects=prospects,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Prospect discovery failed: {str(exc)}",
        ) from exc
