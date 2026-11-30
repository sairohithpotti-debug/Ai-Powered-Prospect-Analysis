# AI-Powered Multi-Platform Prospect Discovery API

An AI-assisted RESTful API built with **Python 3.10+** and **FastAPI** that accepts a natural-language query (such as `"Football lovers in Washington DC in USA"`), extracts structured intent and location parameters via an LLM, discovers publicly available profiles across supported platforms, consolidates duplicate records, and returns strict Pydantic-validated JSON.

---

## Architecture & Pipeline

1. **Query Understanding (`app/services/llm_service.py`)**
   - Uses structured JSON mode (`responseMimeType: application/json`) to parse free-text queries into `interest`, `audience`, `location` (`city`, `state`, `country`), and `target_type` (`individual` or `business`), with deterministic fallback parsing if the LLM API is unavailable.
2. **Multi-Platform Discovery (`app/platforms/discovery.py`)**
   - Queries authorized search APIs asynchronously and maps public profile URLs to supported platforms (`Google`, `LinkedIn`, `X`, `YouTube`, `Instagram`, `WhatsApp`, `Facebook`, `Email`, `Threads`).
   - Extracts publicly listed email addresses (`mailto:`) and phone/WhatsApp identifiers via regex validation without bypassing authentication walls or fabricating contacts.
3. **Relevance Filtering (`app/services/llm_service.py`)**
   - Evaluates each candidate strictly against the extracted title and snippet evidence to filter out unrelated results.
4. **Deduplication & Schema Validation (`app/services/deduplication_service.py`, `app/schemas.py`)**
   - Consolidates multiple social/contact links belonging to the same `(name, location)` pair without merging distinct individuals sharing common names, and validates all outputs via Pydantic v2 models.

---

## Project Structure

```text
Ai-Powered-Prospect-Analysis/
├── app/
│   ├── __init__.py
│   ├── config.py
│   ├── main.py
│   ├── schemas.py
│   ├── platforms/
│   │   ├── __init__.py
│   │   └── discovery.py
│   └── services/
│       ├── __init__.py
│       ├── deduplication_service.py
│       └── llm_service.py
├── .gitignore
├── requirements.txt
└── README.md
## Local Setup & Run Instructions
1. Clone the RepositoryBashgit clone [https://github.com/sairohithpotti-debug/Ai-Powered-Prospect-Analysis.git](https://github.com/sairohithpotti-debug/Ai-Powered-Prospect-Analysis.git)
cd Ai-Powered-Prospect-Analysis
2. Install DependenciesBashpip install -r requirements.txt
3. Configure Environment VariablesSet your API keys in your shell environment (never commit .env or secret keys to version control):Windows (PowerShell):PowerShell$env:LLM_API_KEY="your_gemini_api_key"
$env:SEARCH_API_KEY="your_search_api_key"
$env:LLM_MODEL="gemini-3.1-flash-lite"
Linux / macOS:Bashexport LLM_API_KEY="your_gemini_api_key"
export SEARCH_API_KEY="your_search_api_key"
export LLM_MODEL="gemini-3.1-flash-lite"
4. Start the FastAPI ServerBashuvicorn app.main:app --host 0.0.0.0 --port 4000 --reload
API Endpoint: POST http://localhost:4000/prospect-discoveryInteractive Swagger UI: http://localhost:4000/docsAPI Usage & Sample PayloadsRequestPOST /prospect-discoveryJSON{
  "query": "Football lovers in Washington DC in USA"
}
Sample JSON ResponseJSON{
  "success": true,
  "query": "Football lovers in Washington DC in USA",
  "total_prospects": 2,
  "prospects": [
    {
      "name": "DC Football Supporters Club",
      "location": "Washington DC, USA",
      "social_link": [
        {
          "platform": "Instagram",
          "link": "[https://www.instagram.com/example_dc_football](https://www.instagram.com/example_dc_football)"
        },
        {
          "platform": "Email",
          "link": "mailto:contact@example-dc-football.org"
        }
      ]
    },
    {
      "name": "Alex Rivera",
      "location": "Washington DC, USA",
      "social_link": [
        {
          "platform": "LinkedIn",
          "link": "[https://www.linkedin.com/in/example-alex-rivera](https://www.linkedin.com/in/example-alex-rivera)"
        }
      ]
    }
  ]
}
## LLM Cost Optimization Techniques

| Optimization Technique | How It Works in the Pipeline | Estimated Token / Cost Impact | Trade-Off or Caveat |
| :--- | :--- | :--- | :--- |
| **Compact Candidate Payloads** | Send only `name`, `title`, `snippet`, and `location` to the relevance prompt instead of full HTML or raw search JSON. | Estimated ~40–60% fewer input tokens per candidate check | May miss details buried outside search snippets |
| **Deterministic Pre-Filtering & Deduplication** | Classify URLs, extract emails/phones with regex, and merge `(name, location)` records in Python before or after LLM calls. | Zero LLM token cost for parsing, formatting, and deduplication | Requires strict regex and URL rules to avoid false merges |
| **Strict JSON Output & Short Prompts** | Use `responseMimeType: application/json` and request minimal boolean/field JSON instead of prose explanations. | Estimated ~30–50% fewer output tokens per LLM call | Needs safe fallback handling if a response is malformed |
| **Tiered Model Routing & Fallback** | Use a low-cost model (`gemini-3.1-flash-lite`) by default and escalate only on timeouts or ambiguous queries. | Estimated ~70–85% lower cost vs. large flagship models | Complex edge cases may need a secondary model pass |
| **Caching & Candidate Batching** | Cache repeated query results and score multiple candidate snippets in one prompt instead of separate calls. | Reduces per-request call overhead and repeat API spend | Cached entries can go stale; larger batches need clear JSON keys |
## Primary Recommendation & Fallback Strategy

### Primary Model: Google Gemini 3.1 Flash-Lite (`gemini-3.1-flash-lite`)
- **Pricing & Efficiency:** At **$0.25 per 1M input tokens** and **$1.50 per 1M output tokens** ($0.025/1M cached input), `gemini-3.1-flash-lite` provides strong structured JSON compliance (`responseMimeType: application/json`) at a fraction of Pro or flagship costs.
- **Estimated Request Economics:** For a typical discovery request (~3,300 input tokens and ~600 output tokens across 1 intent-parsing call and up to 10 candidate relevance checks), the estimated LLM spend is **~$0.0017 per query** (~$1.73 per 1,000 queries). *(Note: Google lists May 7, 2027 as the scheduled retirement date for `gemini-3.1-flash-lite`, with `gemini-3.5-flash-lite` at $0.30 / $2.50 per 1M tokens as its designated successor.)*

### Multi-Tier Fallback Strategy
1. **Tier 1 (Primary):** `gemini-3.1-flash-lite` handles all standard query parsing and candidate snippet relevance scoring.
2. **Tier 2 (Secondary LLM Fallback):** If `gemini-3.1-flash-lite` times out, hits rate limits, or returns malformed JSON on ambiguous multi-intent queries, route the request to **Google Gemini 3.8 Flash** ($0.75 / $3.75 per 1M tokens promotional rate through December 31, 2026) or **OpenAI GPT-6.2 Sol** ($2.00 / $10.00 per 1M tokens).
3. **Tier 3 (Deterministic Offline Fallback):** If all external LLM providers are unreachable, fall back to rule-based location/keyword splitting (`" in "`) and token-matching so `POST /prospect-discovery` still returns valid Pydantic-compliant JSON without failing.

---

## Cost Optimization Techniques

| Optimization Technique | Implementation in Pipeline | Estimated Token / Cost Impact | Trade-Off / Caveat |
| :--- | :--- | :--- | :--- |
| **Compact Candidate Payloads** | Pass only `name`, `title`, `snippet`, and `location` to the relevance classifier instead of full HTML pages or raw search JSON. | Estimated ~40–60% fewer input tokens per candidate check | Relies on search snippet quality rather than full-page context |
| **Deterministic Pre- & Post-Processing** | Perform URL platform detection (`urllib.parse`), email/phone regex extraction, and `(name, location)` deduplication in pure Python. | Zero LLM tokens spent on extraction, normalization, or merging | Requires strict regex and key normalization rules to prevent false merges |
| **Strict JSON Mode & Minimal Output** | Enforce `responseMimeType: application/json` and request single-key boolean responses (`{"relevant": true}`) without prose explanations. | Estimated ~30–50% fewer output tokens per LLM call | Requires defensive `isinstance(..., dict)` parsing for edge cases |
| **Tiered Model Routing** | Use low-cost `gemini-3.1-flash-lite` by default and invoke higher-cost models only when validation or parsing fails. | Estimated ~70–85% lower token spend vs. Pro/flagship models | Multi-step fallback adds latency when triggered |
| **Query Caching & Batch Scoring** | Cache repeated query results with a short TTL and score multiple candidate snippets in a single batched prompt. | Eliminates repeat API calls and reduces per-request prompt overhead | Cached results can become stale; batched outputs require strict ID mapping |

---

## Limitations & Compliance Notes

- **Public Information Only:** Discovery relies exclusively on authorized search index metadata and publicly accessible profile URLs. Private accounts, login-walled pages, and restricted platform endpoints are never bypassed or scraped.
- **No Fabricated Contacts:** `Email` and `WhatsApp`/phone entries inside `social_link` are populated only when explicitly present in public search snippets and validated against format rules; missing fields are omitted rather than guessed.
- **Snippet & Indexing Coverage:** Discovery breadth depends on upstream search API indexing and quota limits; queries targeting niche local communities may return fewer consolidated profiles than broad commercial queries.
- **Fault Isolation & Rate Limits:** Each platform searcher runs asynchronously with per-request timeouts (`REQUEST_TIMEOUT_SECONDS`) so upstream rate limits or transient network errors degrade gracefully without crashing the API.
- **Secret Management:** All API keys (`LLM_API_KEY`, `SEARCH_API_KEY`) are injected via runtime environment variables and excluded from version control via `.gitignore`.
