import streamlit as st

from graph import build_graph


st.set_page_config(
    page_title="Churn Risk HITL",
    page_icon="🤝",
    layout="wide",
)


# ---------------------------------------------------------
# Session state
# ---------------------------------------------------------

if "graph" not in st.session_state:
    st.session_state.graph = build_graph()

if "config" not in st.session_state:
    st.session_state.config = None

graph = st.session_state.graph


# ---------------------------------------------------------
# Constants
# ---------------------------------------------------------

ACTIONS = [
    "send_email",
    "offer_discount",
    "priority_support",
    "increase_credit_limit",
    "retention_call",
]


# ---------------------------------------------------------
# Helper functions
# ---------------------------------------------------------

def confidence_label(confidence: float) -> str:
    if confidence >= 0.85:
        return "High"
    if confidence >= 0.70:
        return "Medium"
    return "Low"


def confidence_status(confidence: float):
    if confidence >= 0.85:
        st.success(f"Confidence: {confidence:.2f} · High")
    elif confidence >= 0.70:
        st.warning(f"Confidence: {confidence:.2f} · Medium")
    else:
        st.error(f"Confidence: {confidence:.2f} · Low")

def get_review_context(state):
    action = state["proposed_action"]
    confidence = state["confidence_score"]

    if action == "increase_credit_limit":
        return "HIGH", "High-risk financial action requires human approval."

    if confidence < 0.85:
        return "HIGH", "Agent confidence is below the auto-execution threshold."

    return "LOW", "Action meets the auto-execution confidence threshold."


# ---------------------------------------------------------
# Sidebar
# ---------------------------------------------------------

with st.sidebar:
    st.header("Review Controls")

    customer_id = st.text_input(
        "Customer ID",
        value="CUST002",
    )

    evaluate_clicked = st.button(
        "Evaluate Customer",
        use_container_width=True,
        type="primary",
    )

    st.divider()

    st.caption("Workflow")
    st.write("Agent → Policy → Human Review → Execution → Audit")


# ---------------------------------------------------------
# Evaluate customer
# ---------------------------------------------------------

if evaluate_clicked:
    config = {
        "configurable": {
            "thread_id": f"customer-{customer_id}",
        }
    }

    initial_state = {
        "customer_id": customer_id,
        "proposed_action": "",
        "action_parameters": {},
        "confidence_score": 0.0,
        "reasoning": "",
        "human_decision": None,
    }

    try:
        graph.invoke(initial_state, config)
    except Exception as e:
        st.error(
            "Unable to evaluate this customer right now. "
            "The AI service may be temporarily unavailable."
        )
        st.caption(f"Error: {e}")
    else:
        st.session_state.config = config
        st.rerun()

# ---------------------------------------------------------
# Main page
# ---------------------------------------------------------

st.title("Customer Churn Risk Review")
st.caption(
    "Human-in-the-Loop decision interface for churn-risk actions"
)


if st.session_state.config is None:
    st.info(
        "Enter a customer ID in the sidebar and evaluate the customer "
        "to start a review."
    )
    st.stop()


config = st.session_state.config
snapshot = graph.get_state(config)


# ---------------------------------------------------------
# Pending review
# ---------------------------------------------------------

if snapshot.next:
    state = snapshot.values
    risk_level, review_reason = get_review_context(state)

    st.subheader("Pending Review")

    # Customer information
    col1, col2 = st.columns([1, 2])

    with col1:
        st.metric(
            "Customer",
            state["customer_id"],
        )

    with col2:
        confidence_status(state["confidence_score"])

    st.divider()

    st.markdown("### Policy Evaluation")

    policy_col1, policy_col2 = st.columns(2)

    with policy_col1:
        if risk_level == "HIGH":
            st.error(f"Risk Level: {risk_level}")
        else:
            st.success(f"Risk Level: {risk_level}")

    with policy_col2:
        st.info(f"Review: {review_reason}")

    # Proposed action
    st.markdown("### Agent Recommendation")

    action_col, parameter_col = st.columns([1, 1])

    with action_col:
        st.markdown("**Proposed Action**")
        st.info(state["proposed_action"])

    with parameter_col:
        st.markdown("**Action Parameters**")

        parameters = state.get("action_parameters", {})

        if parameters:
            for key, value in parameters.items():
                st.write(f"**{key}:** {value}")
        else:
            st.caption("No parameters")

    # Reasoning
    st.markdown("### Agent Reasoning")
    st.write(state["reasoning"])

    st.divider()

    # Human decision
    st.markdown("### Human Decision")

    approve_col, reject_col = st.columns(2)

    with approve_col:
        if st.button(
            "Approve",
            use_container_width=True,
            type="primary",
        ):
            graph.update_state(
                config,
                {
                    "human_decision": "approve",
                },
            )

            graph.invoke(None, config)

            st.success("Action approved and executed.")
            st.rerun()

    with reject_col:
        if st.button(
            "Reject",
            use_container_width=True,
        ):
            graph.update_state(
                config,
                {
                    "human_decision": "reject",
                },
            )

            graph.invoke(None, config)

            st.warning("Action rejected.")
            st.rerun()

    # Edit section
    st.markdown("### Edit Recommendation")

    edited_action = st.selectbox(
        "Action",
        ACTIONS,
        index=ACTIONS.index(state["proposed_action"])
        if state["proposed_action"] in ACTIONS
        else 0,
    )

    existing_parameters = state.get(
        "action_parameters",
        {},
    )

    edited_parameters = dict(existing_parameters)

    if edited_action == "offer_discount":
        discount = st.number_input(
            "Discount percentage",
            min_value=0.0,
            max_value=100.0,
            value=float(
                existing_parameters.get(
                    "discount_percentage",
                    10.0,
                )
            ),
            step=1.0,
        )

        edited_parameters = {
            "discount_percentage": discount,
        }

    elif edited_action == "increase_credit_limit":
        amount = st.number_input(
            "Credit limit amount",
            min_value=0.0,
            value=float(
                existing_parameters.get(
                    "credit_limit_amount",
                    0.0,
                )
            ),
            step=100000.0,
        )

        edited_parameters = {
            "credit_limit_amount": amount,
        }

    elif edited_action == "send_email":
        email_type = st.text_input(
            "Email type",
            value=existing_parameters.get(
                "email_type",
                "general_retention",
            ),
        )

        edited_parameters = {
            "email_type": email_type,
        }

    elif edited_action == "priority_support":
        priority = st.selectbox(
            "Support priority",
            ["standard", "high", "urgent"],
            index=(
                ["standard", "high", "urgent"].index(
                    existing_parameters.get(
                        "support_priority",
                        "standard",
                    )
                )
                if existing_parameters.get(
                    "support_priority",
                    "standard",
                )
                in ["standard", "high", "urgent"]
                else 0
            ),
        )

        edited_parameters = {
            "support_priority": priority,
        }

    elif edited_action == "retention_call":
        priority = st.selectbox(
            "Call priority",
            ["standard", "high", "urgent"],
            index=(
                ["standard", "high", "urgent"].index(
                    existing_parameters.get(
                        "call_priority",
                        "standard",
                    )
                )
                if existing_parameters.get(
                    "call_priority",
                    "standard",
                )
                in ["standard", "high", "urgent"]
                else 0
            ),
        )

        edited_parameters = {
            "call_priority": priority,
        }

    if st.button(
        "Apply Edit and Execute",
        use_container_width=True,
    ):
        graph.update_state(
            config,
            {
                "proposed_action": edited_action,
                "action_parameters": edited_parameters,
                "human_decision": "edit",
            },
        )

        graph.invoke(None, config)

        st.success("Edited action executed.")
        st.rerun()


# ---------------------------------------------------------
# No pending review
# ---------------------------------------------------------

else:
    st.success("Workflow completed. No pending human review.")

    state = snapshot.values

    st.markdown("### Last Decision")

    st.write(
        f"**Customer:** {state['customer_id']}"
    )

    st.write(
        f"**Action:** {state['proposed_action']}"
    )

    if state.get("action_parameters"):
        st.write(
            f"**Parameters:** {state['action_parameters']}"
        )

    if state.get("human_decision"):
        st.write(
            f"**Decision:** {state['human_decision']}"
        )