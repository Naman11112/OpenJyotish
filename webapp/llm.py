"""Modular LLM hook for the OpenJyotish chat assistant.

The web edition ships with a deterministic, rule-based Vedic astrology
assistant.  No paid API is ever contacted implicitly.  A future LLM provider
can be plugged in here by implementing :class:`LLMProvider`; when no provider
is configured every request falls back to the rule-based engine and the UI
clearly identifies the assistant as rule-based.

This module intentionally performs no network calls on import or by default.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional, Protocol


class LLMProvider(Protocol):
    """Minimal provider contract for optional, explicitly configured LLMs."""

    name: str

    def available(self) -> bool:  # pragma: no cover - protocol definition
        ...

    def complete(self, prompt: str, context: Dict[str, Any]) -> Optional[str]:  # pragma: no cover
        ...


@dataclass(frozen=True)
class EngineStatus:
    engine: str
    provider: str
    model: Optional[str]
    llm_connected: bool
    note: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "engine": self.engine,
            "provider": self.provider,
            "model": self.model,
            "llm_connected": self.llm_connected,
            "note": self.note,
        }


#: No provider is registered in the default deployment.  Registering one is
#: an explicit code/config decision rather than an implicit paid API call.
_PROVIDER: Optional[LLMProvider] = None


def set_provider(provider: Optional[LLMProvider]) -> None:
    """Register (or clear) an optional LLM provider."""
    global _PROVIDER
    _PROVIDER = provider


def get_provider() -> Optional[LLMProvider]:
    provider = _PROVIDER
    if provider is not None and provider.available():
        return provider
    return None


def status() -> EngineStatus:
    provider = get_provider()
    if provider is None:
        return EngineStatus(
            engine="rule-based",
            provider="built-in",
            model=None,
            llm_connected=False,
            note=(
                "No LLM is connected. The assistant uses transparent, "
                "rule-based intent handling and the existing jhora astrology engines."
            ),
        )
    return EngineStatus(
        engine="llm",
        provider=provider.name,
        model=getattr(provider, "model", None),
        llm_connected=True,
        note="Optional LLM provider connected; calculations still come from jhora.",
    )
