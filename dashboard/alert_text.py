"""What an alert card may say, and what its repair prompt may carry to a coding agent.

Private agents' words go on neither. Work whose agent nobody recorded is shown to EG, with credentials
withheld, but not sent on. Whatever is withheld, the card still says which record holds the full text.
"""
from __future__ import annotations

from typing import Any

from monitoring.agent_progress import redact
from monitoring.request_privacy import is_private_agent

LIMIT = 1500


def where_to_read(task_id: Any = None, request_id: Any = None) -> str:
    if request_id:
        return f'Read it with request_status ({request_id}).'
    if str(task_id or '').startswith('t_'):
        return f'Read the full error with get_agent_task_result ({task_id}).'
    return f'Read the full error in the post office result for {task_id}.' if task_id else 'Read it at its source.'


def alert_text(agents: list[Any] | None, text: Any, where: str, *, limit: int = LIMIT) -> tuple[str, str]:
    """(card text, prompt text). ``agents`` are those the alert is about; none named counts as private in the prompt.
    None means the text is about no agent's work at all."""
    nobodys = agents is None
    agents = agents or []
    named = [agent for agent in agents if isinstance(agent, str) and agent.strip()]
    if any(is_private_agent(agent) for agent in named):
        withheld = f'What went wrong is withheld here: this is private work. {where}'
        return withheld, withheld
    shown = redact(text, limit)
    if shown != str(text or ''):
        shown = f'{shown} {where}'
    if not named and not nobodys:
        return shown, f'What went wrong is withheld: the alert does not say whose work this is. {where}'
    return shown, shown
