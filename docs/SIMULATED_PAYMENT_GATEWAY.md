# Simulated payment gateway

The checkout accepts demo UPI, credit card, debit card, net banking, wallet and cash on delivery. It uses no real card, bank or UPI data.

```mermaid
stateDiagram-v2
  CREATED --> PENDING
  PENDING --> FAILED
  PENDING --> CANCELLED
  PENDING --> AUTHORIZED
  AUTHORIZED --> CAPTURED
  CAPTURED --> PARTIALLY_REFUNDED
  CAPTURED --> REFUNDED
  PARTIALLY_REFUNDED --> REFUNDED
```

Successful checkout creates an order and its recorded payment atomically. Failed and cancelled simulation attempts leave the cart and stock unchanged. Reusing a customer-scoped request key returns its original receipt. The current demo captures immediately on success, including the selected demo cash-on-delivery method.
