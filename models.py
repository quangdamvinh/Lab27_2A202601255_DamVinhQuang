from pydantic import BaseModel, Field
from typing import Literal


class AuditEntry(BaseModel):
    timestamp: str
    customer_id: str
    agent_id: str
    action: str
    confidence: float
    reviewer_id: str
    decision: str

class ActionParameters(BaseModel):
    discount_percentage: float | None = None
    credit_limit_amount: float | None = None
    email_type: str | None = None
    support_priority: str | None = None
    call_priority: str | None = None

class AgentDecision(BaseModel):
    proposed_action: Literal[
        "send_email",
        "offer_discount",
        "priority_support",
        "increase_credit_limit",
        "retention_call",
    ]

    action_parameters: ActionParameters = Field(
        default_factory=ActionParameters
    )

    confidence_score: float = Field(
        ge=0.0,
        le=1.0,
    )

    reasoning: str