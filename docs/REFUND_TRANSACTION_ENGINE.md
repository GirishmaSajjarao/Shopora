# Refund transaction engine

A proposal binds product IDs, quantity, captured unit price, currency, policy version, amount and order ID. The order row serializes proposal and review operations. Conditional updates cap cumulative refunds at capture and returned quantities at purchases. A unique refund transaction per request prevents duplicate execution. Financial events are appended with their transaction identifiers. Inventory remains unchanged until a separate physical return workflow exists.

Current checkout does not levy tax, shipping or discounts, so these example orders have no corresponding refundable components. Legacy paid orders without the new ledger keep their existing manual review workflow.
