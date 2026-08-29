# Lab 27: Xây dựng hệ thống Agent Human-in-the-Loop (HITL)

## 1. Giới thiệu

Xây dựng workflow đánh giá rủi ro khách hàng rời bỏ bằng LangGraph, kết hợp:

* Agent reasoning với Gemini API.
* Confidence-based routing.
* Hard policy rules.
* Human approval thông qua Streamlit.
* Audit logging.

Workflow:

Customer Data → Agent Reasoning → Policy Routing → Auto Execute / Human Review → Resume → Audit Log

## 2. Cấu trúc project

```text
day27-hitl/
├── app.py
├── graph.py
├── models.py
├── customers.json
├── audit_log.json
├── requirements.txt
└── .env.example
```

## 3. Cài đặt

Yêu cầu Python 3.10+.
Tạo và kích hoạt virtual environment, sau đó cài dependency.
File `.env` được tạo bằng cách copy từ `.env.example` và điền Gemini API key.

```bash
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

## 4. Chạy LangGraph workflow

Workflow được định nghĩa trong `graph.py`.

Có thể khởi tạo workflow thông qua:

```python
graph = build_graph()
```

Graph sử dụng `MemorySaver` để duy trì state trong quá trình interrupt và resume.

## 5. Confidence Threshold

Confidence threshold được đặt tại:

```text
0.85
```

Quy tắc:

* Confidence >= 0.85 và action không thuộc nhóm high-risk → auto-execute.
* Confidence < 0.85 → yêu cầu human review.

Confidence của agent không thể override hard policy.

## 6. Hard Policy Rule

Action:

```text
increase_credit_limit
và
retention_call
```

luôn được xem là high-risk.

Action này bắt buộc phải qua human review, bất kể confidence của agent là bao nhiêu.

Graph được compile với:

```python
interrupt_before=["execute_high_risk_action"]
```

Do đó high-risk action không được thực thi trước khi human đưa ra quyết định.

## 7. Streamlit UI

Chạy:

```bash
streamlit run app.py
```

UI cho phép nhập Customer ID và yêu cầu agent đánh giá khách hàng.

Khi cần human review, giao diện hiển thị:

* Customer ID.
* Risk level.
* Proposed action.
* Action parameters.
* Confidence.
* Agent reasoning.
* Policy review reason.

### Approve

Nhấn **Approve** để chấp thuận đề xuất của agent. Graph được resume và action được thực thi.

### Reject

Nhấn **Reject** để từ chối action. Graph được resume nhưng action không được thực hiện.

### Edit

Trong phần **Edit Recommendation**, reviewer có thể thay đổi action và các parameters tương ứng, sau đó chọn **Apply Edit and Execute** để resume workflow với quyết định đã chỉnh sửa.

## 8. Audit Log

Audit trail được lưu cục bộ tại:

```text
audit_log.json
```

Mỗi entry ghi lại:

* `timestamp`
* `customer_id`
* `agent_id`
* `action`
* `confidence`
* `reviewer_id`
* `decision`

Các entry mới được append vào lịch sử thay vì ghi đè các quyết định trước đó.

## 9. Dataset

Dữ liệu khách hàng được tách khỏi source code và lưu trong:

```text
customers.json
```

Dataset hiện gồm 20 khách hàng mẫu với các thuộc tính phục vụ đánh giá churn risk như thu nhập, churn probability, account age, transaction frequency, credit utilization và support tickets.

## 10. Công nghệ

* Python
* LangGraph
* Gemini API
* Pydantic
* Streamlit
* JSON
