"""HR/IT scope classifier ensuring the agent politely declines off-topic queries."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass

from helpdesk.config import get_settings
from helpdesk.llm import get_openai_compat_client

logger = logging.getLogger(__name__)

_HR_IT_KEYWORDS = re.compile(
    r"\b(hr|it|leave|pto|vacation|sick|casual|comp[- ]?off|parental|maternity|paternity|bereavement|"
    r"payroll|salary|stipend|reimburse|bonus|tax|payslip|insurance|medical|dental|vision|benefit|"
    r"policy|policies|holiday|remote|wfh|hybrid|office|relocat|probation|notice|resign|onboard|intern|"
    r"manager|team|directory|employee|staff|department|conduct|harass|escalation|sla|p1|p2|p3|p4|"
    r"laptop|macbook|thinkpad|dell|monitor|yubikey|hardware|software|license|asset|warranty|refresh|"
    r"vpn|wireguard|sso|mfa|password|phish|security|usb|encrypt|filevault|bitlocker|wifi|network|"
    r"ticket|access|jira|confluence|monday|slack|github|cursor|docker|email|outlook|teams|byod|lost|"
    r"stolen|lockout|reset|langsmith|aws|e\d{3,5}|tkt-\d+|ast-\d+|helpdesk|pet|cafeteria|lunch|parking|gym)\b",
    re.IGNORECASE,
)

_CLEARLY_OFF_TOPIC = re.compile(
    r"\b(recipe|cook|bake|biryani|pasta|cake|cricket|football|ipl|fifa|match\s+score|"
    r"stock\s+market|crypto|bitcoin|nifty|sensex|movie|netflix|song|poem|joke|riddle|horoscope|"
    r"weather|forecast|capital\s+of|president\s+of|prime\s+minister|leetcode|quicksort|binary\s+tree|"
    r"essay\s+about|translate\s+this\s+novel|dating|relationship\s+advice)\b",
    re.IGNORECASE,
)

_GREETING_RE = re.compile(
    r"^\s*(hi|hello|hey|good\s+(morning|afternoon|evening)|thanks?|thank\s+you|help|what\s+can\s+you\s+do)\W*$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ScopeResult:
    in_scope: bool
    reason: str = ""


def check_hr_it_scope(text: str, use_llm: bool = True) -> ScopeResult:
    """Return whether a query belongs to the corporate HR/IT helpdesk domain."""
    cleaned = text.strip()
    if not cleaned:
        return ScopeResult(in_scope=True, reason="empty")

    if _GREETING_RE.match(cleaned):
        return ScopeResult(in_scope=True, reason="greeting")

    has_hr_it = bool(_HR_IT_KEYWORDS.search(cleaned))
    has_off_topic = bool(_CLEARLY_OFF_TOPIC.search(cleaned))

    if has_off_topic and not has_hr_it:
        return ScopeResult(
            in_scope=False,
            reason="Question is outside HR and IT helpdesk topics.",
        )

    if has_hr_it and not has_off_topic:
        return ScopeResult(in_scope=True, reason="matched_hr_it_domain")

    # Ambiguous case → ask LLM classifier if configured
    settings = get_settings()
    if use_llm and settings.enable_llm_guardrails and settings.llm_configured:
        try:
            client = get_openai_compat_client()
            resp = client.chat.completions.create(
                model=settings.active_guardrail_model,
                temperature=0,
                response_format={"type": "json_object"},
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Classify if the user's question is in-scope for a company HR & IT helpdesk agent "
                            "(includes company policies, benefits, perks, workplace questions, leave, payroll, "
                            "employee records, IT hardware/software/security/access, support tickets, or greetings). "
                            "Also mark workplace policy questions the company might not have a doc for "
                            "(e.g. 'pet policy', 'office gym') as IN-SCOPE so the agent can honestly say it has no policy. "
                            "General trivia, cooking, coding tutorials, sports, stocks, movies, jokes, weather are OUT-OF-SCOPE. "
                            "Respond ONLY with JSON: {\"in_scope\": boolean, \"reason\": \"short phrase\"}."
                        ),
                    },
                    {"role": "user", "content": cleaned[:1000]},
                ],
                max_tokens=60,
            )
            data = json.loads(resp.choices[0].message.content or "{}")
            return ScopeResult(
                in_scope=bool(data.get("in_scope", True)),
                reason=str(data.get("reason") or ""),
            )
        except Exception as exc:
            logger.warning("LLM scope check failed (allowing by default): %s", exc)

    return ScopeResult(in_scope=True, reason="fallback_allow")
