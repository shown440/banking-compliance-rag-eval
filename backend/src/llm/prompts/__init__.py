"""Prompt text, grouped by role.

``system/`` holds the instructions that define a model's behaviour,
``tasks/`` the per-request prompts built around one question or answer, and
``templates/`` any reusable fragment.

This module re-exports them flat, so a caller writes
``prompts.answer_system_prompt(...)`` without needing to know which file it
came from — the grouping is for the reader, not a burden for the caller.
"""

from src.llm.prompts.system.answering import answer_system_prompt
from src.llm.prompts.system.judging import judge_system_prompt
from src.llm.prompts.tasks.answering import answer_user_prompt
from src.llm.prompts.tasks.golden_suggestion import golden_suggestion_prompt
from src.llm.prompts.tasks.judging import judge_user_prompt

__all__ = [
    "answer_system_prompt",
    "answer_user_prompt",
    "golden_suggestion_prompt",
    "judge_system_prompt",
    "judge_user_prompt",
]
