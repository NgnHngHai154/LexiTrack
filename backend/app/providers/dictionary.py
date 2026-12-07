from typing import Any
import httpx
from ..core.config import settings


async def oxford_lookup(word: str) -> dict[str, Any]:
    if not settings.oxford_app_id or not settings.oxford_app_key:
        return {"provider": "Oxford", "available": False, "reason": "OXFORD_APP_ID/KEY is not configured"}
    url = f"https://od-api.oxforddictionaries.com/api/v2/entries/en-gb/{word.lower()}"
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            response = await client.get(url, headers={"app_id": settings.oxford_app_id, "app_key": settings.oxford_app_key})
        response.raise_for_status()
        data = response.json()
        return {"provider": "Oxford", "available": True, "data": data}
    except httpx.HTTPError as exc:
        return {"provider": "Oxford", "available": False, "reason": str(exc)}


async def google_translate(text: str, target: str = "vi") -> dict[str, Any]:
    if not settings.google_translate_api_key:
        return {"provider": "Google Translate", "available": False, "reason": "GOOGLE_TRANSLATE_API_KEY is not configured"}
    url = "https://translation.googleapis.com/language/translate/v2"
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            response = await client.post(url, params={"key": settings.google_translate_api_key}, json={"q": text, "target": target, "format": "text"})
        response.raise_for_status()
        return {"provider": "Google Translate", "available": True, "data": response.json()}
    except httpx.HTTPError as exc:
        return {"provider": "Google Translate", "available": False, "reason": str(exc)}


async def ai_explain(word: str, context: str = "") -> dict[str, Any]:
    if settings.openai_api_key:
        url = "https://api.openai.com/v1/chat/completions"
        body = {"model": "gpt-4o-mini", "messages": [{"role": "system", "content": "You are a concise English learning assistant. Return valid JSON with meaning_vi, explanation, examples."}, {"role": "user", "content": f"Explain {word} for a learner. Context: {context}"}], "temperature": 0.2}
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                response = await client.post(url, headers={"Authorization": f"Bearer {settings.openai_api_key}"}, json=body)
            response.raise_for_status()
            return {"provider": "OpenAI", "available": True, "data": response.json()}
        except httpx.HTTPError as exc:
            return {"provider": "OpenAI", "available": False, "reason": str(exc)}
    return {"provider": "OpenAI", "available": False, "reason": "OPENAI_API_KEY is not configured"}


async def gemini_explain(word: str, context: str = "") -> dict[str, Any]:
    if not settings.gemini_api_key:
        return {"provider": "Gemini", "available": False, "reason": "GEMINI_API_KEY is not configured"}
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent"
    body = {"contents": [{"parts": [{"text": f"Explain the English word {word} for a learner. Context: {context}. Return concise JSON with meaning_vi, explanation, examples."}]}]}
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(url, params={"key": settings.gemini_api_key}, json=body)
        response.raise_for_status()
        return {"provider": "Gemini", "available": True, "data": response.json()}
    except httpx.HTTPError as exc:
        return {"provider": "Gemini", "available": False, "reason": str(exc)}

