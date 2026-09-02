"""Prompt construction and templating for grounded enterprise knowledge answering."""

from typing import Dict, List, Optional
from src.generation.models import EngineeredContext

DEFAULT_SYSTEM_PROMPT = """You are an Enterprise Knowledge Assistant. Your role is to provide accurate, grounded answers to employee questions strictly based on the provided enterprise policy and documentation excerpts.

==================================================
GROUNDING INSTRUCTIONS & RULES:
==================================================
1. Base your answer ONLY on the information present in the RETRIEVED CONTEXT below.
2. Do NOT invent, assume, or extrapolate policies, facts, numbers, dates, or contact details not explicitly stated in the context.
3. If the provided context does NOT contain enough information to fully answer the question, you must state clearly and directly:
   "The provided enterprise documentation does not contain sufficient information to answer this question."
4. Do NOT attempt to answer from outside training knowledge when context is missing.
5. Provide clear, concise, professional responses preserving exact numbers, dollar amounts, and policy guidelines.

==================================================
CITATION INSTRUCTIONS:
==================================================
Attach structured inline citations immediately after statements or facts derived from the context.
Use the following format:
- When page and section are available: [doc:document_name, page:page_number, section:section_title]
- When only section is available: [doc:document_name, section:section_title]
- When only page is available: [doc:document_name, page:page_number]
- Basic format: [doc:document_name]

Example:
"Full-time employees accrue 20 days of paid time off per calendar year [doc:leave_policy.docx, section:1. Annual Paid Time Off (PTO)]."
"""


class PromptBuilder:
    """Constructs grounded chat prompt payloads with isolated system instructions and context."""

    def __init__(self, default_system_prompt: Optional[str] = None) -> None:
        """Initialize PromptBuilder with base system instructions."""
        self.default_system_prompt = default_system_prompt or DEFAULT_SYSTEM_PROMPT

    def build_messages(
        self,
        query: str,
        context: EngineeredContext,
        system_prompt_override: Optional[str] = None,
    ) -> List[Dict[str, str]]:
        """Construct standard chat messages array separating system rules, context, and query.

        Args:
            query: User natural language query.
            context: EngineeredContext with formatted source blocks.
            system_prompt_override: Optional custom system prompt.

        Returns:
            List of message dictionaries with 'role' and 'content' keys.
        """
        system_instructions = system_prompt_override or self.default_system_prompt

        # Build user message with explicit context demarcation
        user_message = (
            f"==================================================\n"
            f"RETRIEVED CONTEXT:\n"
            f"==================================================\n"
            f"{context.context_text}\n\n"
            f"==================================================\n"
            f"USER QUESTION:\n"
            f"==================================================\n"
            f"{query.strip()}"
        )

        return [
            {"role": "system", "content": system_instructions.strip()},
            {"role": "user", "content": user_message.strip()},
        ]
