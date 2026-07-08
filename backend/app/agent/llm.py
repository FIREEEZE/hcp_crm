"""
Thin wrapper around Groq-hosted LLMs (via langchain-groq).

Primary model: gemma2-9b-it        (fast, cheap -> used for structured extraction / summarization)
Fallback model: llama-3.3-70b-versatile (used if the primary model errors out or for
                                          more nuanced free-text responses)
"""
import json
import re
from typing import Any, Dict

from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage

from app.config import settings


def _get_llm(model: str, temperature: float = 0.0) -> ChatGroq:
    return ChatGroq(
        api_key=settings.GROQ_API_KEY,
        model=model,
        temperature=temperature,
    )


def _strip_code_fences(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```(json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    return text


def call_llm(system_prompt: str, user_prompt: str, use_fallback: bool = False) -> str:
    """Plain text completion call."""
    model = settings.GROQ_FALLBACK_MODEL if use_fallback else settings.GROQ_MODEL
    llm = _get_llm(model)
    try:
        response = llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        return response.content
    except Exception:
        if not use_fallback:
            return call_llm(system_prompt, user_prompt, use_fallback=True)
        raise


def call_llm_json(system_prompt: str, user_prompt: str, use_fallback: bool = False) -> Dict[str, Any]:
    """
    Calls the LLM and parses the response as JSON. Falls back to the larger model
    if the primary model errors out or returns malformed JSON.
    """
    model = settings.GROQ_FALLBACK_MODEL if use_fallback else settings.GROQ_MODEL
    llm = _get_llm(model)
    try:
        response = llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        raw = _strip_code_fences(response.content)
        return json.loads(raw)
    except json.JSONDecodeError:
        if not use_fallback:
            return call_llm_json(system_prompt, user_prompt, use_fallback=True)
        # Last resort: return an empty structured payload rather than crashing the graph
        return {}
    except Exception:
        if not use_fallback:
            return call_llm_json(system_prompt, user_prompt, use_fallback=True)
        raise
