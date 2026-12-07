# Shopora design system

Shopora pairs midnight campaign photography with cool neutral surfaces, indigo purchase and navigation actions, and separate green and red status treatments. Desktop content uses a constrained column and a four-column catalogue. Mobile uses a two-column catalogue, an independently scrollable department strip, and stacked product details, checkout, and administration sections.

| System element | Implementation |
| --- | --- |
| Type | Local DM Sans variable font, responsive headings, system sans-serif fallback |
| Surface and ink | CSS tokens for page, surfaces, borders, secondary text and shadows |
| Theme | System preference by default and a persisted manual toggle |
| Motion | Short hover and focus transitions with reduced-motion overrides |
| Navigation | Sticky header, a keyboard-operable search combobox and department links |
| Images | Reserved dimensions, compressed WebP, native lazy loading, and a stable local fallback |
| Feedback | Accessible notices, explicit status text, request feedback and empty states |
| Dialogs | Native product-image zoom and catalogue comparison dialogs with Escape handling |

The checkout calls the existing simulated payment endpoint and labels the simulation throughout. Prices, available stock, order history and QA outcomes come from the existing backend.

Price labels use the explicit INR currency code. The measured contrast of white text on the primary action color is 7.34:1 in light mode and 5.49:1 in dark mode. These checks cover that action color pair.
