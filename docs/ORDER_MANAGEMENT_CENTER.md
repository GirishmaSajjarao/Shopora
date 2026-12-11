# Order Management Center

Customers open **My orders**. The list shows customer-specific totals and compact order records. Use ID or product search, fulfillment and payment filters, dates, department and amount, then select a sort order. The backend returns 12 summaries per page. Order details are loaded when selected, after the server checks ownership.

Administrators open **Orders** for the corresponding role-protected table, customer email search, details and filtered CSV. The CSV is capped at 500 rows and contains IDs, date, captured minor units and status fields. Addresses remain in the detail response. Capture amounts use integer minor units and historical totals are used only when capture is unrecorded.

The detail drawer uses stored tracking events, original pricing, captured and refunded amounts, and associated request identifiers. Receipt and Buy Again actions use their existing endpoints. The return action opens the preselected current workflow when a recorded payment exists. Older orders retain the legacy return review path.

The API uses GET /api/account/order-center, GET /api/admin/order-center, their corresponding detail routes, and GET /api/admin/order-center/export. Existing fulfillment operations remain in the administrator workflow.
