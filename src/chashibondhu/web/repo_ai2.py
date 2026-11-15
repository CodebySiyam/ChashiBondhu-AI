"""Conversations per assistant (Fosholi / Dr. Krishi). Messages use the existing ai_messages table."""
from __future__ import annotations

from chashibondhu.web.db import fetch_all, fetch_one

ASSISTANTS = ("fosholi", "drkrishi")


def new_conversation(user_id: int, assistant: str) -> int:
    return int(fetch_one("INSERT INTO ai_conversations (user_id, assistant) VALUES (%s, %s) RETURNING id",
                         (user_id, assistant))["id"])


def owns(conv_id: int, user_id: int, assistant: str) -> bool:
    return fetch_one("SELECT 1 AS x FROM ai_conversations WHERE id = %s AND user_id = %s AND assistant = %s",
                     (conv_id, user_id, assistant)) is not None


def messages(conv_id: int, user_id: int, assistant: str, limit: int = 40) -> list[dict]:
    """Messages of the user's own conversation of THIS assistant (oldest first)."""
    return fetch_all("SELECT m.id, m.role, m.kind, m.content, m.sources, m.status, m.created_at FROM ai_messages m "
                     "JOIN ai_conversations c ON c.id = m.conversation_id "
                     "WHERE c.id = %s AND c.user_id = %s AND c.assistant = %s "
                     "ORDER BY m.id DESC LIMIT %s", (conv_id, user_id, assistant, limit))[::-1]
