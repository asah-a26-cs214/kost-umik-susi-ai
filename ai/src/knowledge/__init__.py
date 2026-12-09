"""Modular knowledge base layer: Static, Fallback, and Dynamic-ready adapter."""

from ai.src.knowledge.loader import (
    KNOWLEDGE_DIR,
    DynamicKnowledgeAdapter,
    build_static_knowledge_documents,
    get_fallback_message,
    is_dynamic_db_connected,
    load_fallback_guidance,
    load_market_insights,
    load_static_faq,
    load_static_profile,
    match_static_faq,
)

__all__ = [
    "KNOWLEDGE_DIR",
    "DynamicKnowledgeAdapter",
    "build_static_knowledge_documents",
    "get_fallback_message",
    "is_dynamic_db_connected",
    "load_fallback_guidance",
    "load_market_insights",
    "load_static_faq",
    "load_static_profile",
    "match_static_faq",
]
