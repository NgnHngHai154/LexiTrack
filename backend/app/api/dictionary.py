from fastapi import APIRouter, Query
from ..api.deps import CurrentUser
from ..providers.dictionary import ai_explain, gemini_explain, google_translate, oxford_lookup

router = APIRouter(prefix="/dictionary", tags=["dictionary"])


@router.get("/search")
async def search(q: str = Query(min_length=1, max_length=160), user: CurrentUser = None):
    word = q.strip()
    oxford, translation = await oxford_lookup(word), await google_translate(word)
    return {"word": word, "sources": [oxford, translation], "verified": ["Oxford", "Google Translate"]}


@router.post("/explain")
async def explain(payload: dict, user: CurrentUser = None):
    word, context = str(payload.get("word", "")), str(payload.get("context", ""))
    provider = str(payload.get("provider", "openai")).lower()
    return await (gemini_explain(word, context) if provider == "gemini" else ai_explain(word, context))

