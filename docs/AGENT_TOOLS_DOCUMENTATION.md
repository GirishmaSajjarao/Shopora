# Refund assistant tools

| Tool | Result |
| --- | --- |
| `get_customer_orders` | Last six owned order IDs, statuses and totals |
| `get_order_details` | Owned purchase lines and demo payment amounts |
| `retrieve_refund_policy` | Versioned rules and approval requirements |
| `check_refund_eligibility` | Exact minor-unit proposal and risk factors |
| `create_refund_request` | Pending proposal with user consent and server idempotency key |
| `get_refund_status` | Recent proposals for an owned order |

Input is validated by Pydantic after provider function-call parsing. The server derives identity from the authenticated session. Diagnostics expose tool names, outcome and latency to administrators.
