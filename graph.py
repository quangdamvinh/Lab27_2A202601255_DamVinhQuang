import os
from dotenv import load_dotenv
from google import genai
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
import json
from datetime import datetime, timezone
from pathlib import Path

from models import AuditEntry, AgentDecision

CUSTOMER_DATA_FILE = Path("customers.json")
AUDIT_LOG_FILE = Path("audit_log.json")

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

class GraphState(TypedDict):
    customer_id: str
    proposed_action: str
    action_parameters: dict
    confidence_score: float
    reasoning: str
    human_decision: str | None

def load_customers():
    with CUSTOMER_DATA_FILE.open("r", encoding="utf-8") as file:
        return json.load(file)

def evaluate_customer(state: GraphState):
    customer_id = state["customer_id"]

    customers = load_customers()

    customer = next(
        (
            customer
            for customer in customers
            if customer["customer_id"] == customer_id
        ),
        None,
    )

    if customer is None:
        raise ValueError(
            f"Customer '{customer_id}' not found."
        )

    prompt = f"""
You are a customer churn risk assessment agent.

Analyze the following customer profile:

Customer ID: {customer["customer_id"]}
Total Operating Income: {customer["toi"]}
Churn Probability: {customer["churn_probability"]}
Account Age (months): {customer["account_age_months"]}
Transaction Frequency: {customer["transaction_frequency"]}
Credit Utilization: {customer["credit_utilization"]}
Support Tickets: {customer["support_tickets"]}

Choose exactly one of the following actions:

- send_email: Send a personalized retention email to the customer. This is a communication-based intervention and does not directly change the customer's financial terms.
- offer_discount: Offer a temporary discount or promotional incentive to encourage the customer to remain engaged.
- priority_support: Provide the customer with prioritized support or proactive assistance to address potential service-related concerns.
- increase_credit_limit: Increase the customer's available credit limit. This is a financial intervention that changes the customer's credit terms.
- retention_call: Escalate the customer to a human representative for a direct retention conversation.

Choose the action that best fits the customer's overall profile.
Consider all available customer information.

Do not select an action based on a single field alone.
Do not use a fixed rule based only on churn probability.
Do not make policy decisions about whether the action is allowed.
The application will enforce business policies separately.

If the selected action requires parameters, provide the relevant parameter values in action_parameters. Set unrelated parameters to null.
The confidence score should represent your confidence in the recommendation based on the available customer information.

Provide concise reasoning explaining the main factors behind your recommendation.
"""

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config={
            "response_mime_type": "application/json",
            "response_schema": AgentDecision,
        },
    )

    decision = AgentDecision.model_validate_json(response.text)

    return {
        "proposed_action": decision.proposed_action,
        "action_parameters": decision.action_parameters.model_dump(exclude_none=True),
        "confidence_score": decision.confidence_score,
        "reasoning": decision.reasoning,
    }

HIGH_RISK_ACTIONS = {
    "increase_credit_limit",
    "retention_call",
}

LOW_RISK_ACTIONS = {
    "send_email",
    "priority_support",
    "offer_discount",
}

CONFIDENCE_THRESHOLD = 0.85

def route_action(state: GraphState):
    action = state["proposed_action"]
    confidence = state["confidence_score"]

    if action in HIGH_RISK_ACTIONS:
        return "execute_high_risk_action"

    if action in LOW_RISK_ACTIONS and confidence >= CONFIDENCE_THRESHOLD:
        return "execute_low_risk_action"

    return "execute_high_risk_action"

def execute_low_risk_action(state: GraphState):
    action = state["proposed_action"]
    parameters = state["action_parameters"]

    print(
        f"Executing low-risk action: {action}"
    )

    if action == "send_email":
        email_type = parameters.get(
            "email_type",
            "general_retention",
        )
        print(
            f"Sending email: {email_type}"
        )

    elif action == "offer_discount":
        discount = parameters.get(
            "discount_percentage",
            0,
        )
        print(
            f"Offering {discount}% discount"
        )

    elif action == "priority_support":
        priority = parameters.get(
            "support_priority",
            "standard",
        )
        print(
            f"Setting support priority: {priority}"
        )

    write_audit_log(state)

    return {}

def execute_high_risk_action(state: GraphState):
    action = state["proposed_action"]
    parameters = state["action_parameters"]
    decision = state["human_decision"]

    if decision == "approve":
        print(
            f"Approved and executing: {action}"
        )
        print(
            f"Parameters: {parameters}"
        )

    elif decision == "reject":
        print(
            f"Rejected action: {action}"
        )

    elif decision == "edit":
        print(
            f"Executing edited action: {action}"
        )
        print(
            f"Edited parameters: {parameters}"
        )

    write_audit_log(state)

    return {}

def build_graph():
    builder = StateGraph(GraphState)

    builder.add_node("evaluate_customer", evaluate_customer)
    builder.add_node("execute_low_risk_action", execute_low_risk_action)
    builder.add_node("execute_high_risk_action", execute_high_risk_action)

    builder.add_edge(START, "evaluate_customer")

    builder.add_conditional_edges(
        "evaluate_customer",
        route_action,
        {
            "execute_low_risk_action": "execute_low_risk_action",
            "execute_high_risk_action": "execute_high_risk_action",
        },
    )

    builder.add_edge("execute_low_risk_action", END)
    builder.add_edge("execute_high_risk_action", END)

    memory = MemorySaver()

    return builder.compile(
        checkpointer=memory,
        interrupt_before=["execute_high_risk_action"],
    )

def write_audit_log(state: GraphState):
    entry = AuditEntry(
        timestamp=datetime.now(timezone.utc).isoformat(),
        customer_id=state["customer_id"],
        agent_id="churn-risk-agent",
        action=state["proposed_action"],
        confidence=state["confidence_score"],
        reviewer_id=("operator_01" if state["human_decision"] else "system"),
        decision=state["human_decision"] or "auto_execute",
    )

    if AUDIT_LOG_FILE.exists():
        try:
            logs = json.loads(AUDIT_LOG_FILE.read_text())
        except json.JSONDecodeError:
            logs = []
    else:
        logs = []

    logs.append(entry.model_dump())

    AUDIT_LOG_FILE.write_text(
        json.dumps(logs, indent=2),
        encoding="utf-8",
    )