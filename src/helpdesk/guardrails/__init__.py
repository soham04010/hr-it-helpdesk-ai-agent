"""Defense-in-depth guardrails: prompt injection, PII redaction, and HR/IT scope gating."""

from helpdesk.guardrails.injection import InjectionResult, check_prompt_injection
from helpdesk.guardrails.pii import PiiResult, redact_pii
from helpdesk.guardrails.scope import ScopeResult, check_hr_it_scope

__all__ = [
    "InjectionResult",
    "PiiResult",
    "ScopeResult",
    "check_prompt_injection",
    "check_hr_it_scope",
    "redact_pii",
]
