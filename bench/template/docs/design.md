# Design notes

- Money is handled as `Decimal` and rounded half-up to cents at the end of each step (`shopkit.money.round_money`).
- Bulk discount tiers: 10 or more units of one line get 5% off, 50 or more get 10% off.
- Coupons are applied after bulk discounts, on the order subtotal.
- Tax is a percentage per region (e.g. 8 means 8%), applied to the discounted subtotal.
- Shipping is free from 100.00 subtotal (after discounts); otherwise a flat 7.50.
- `shopkit.report` is an export helper used by the back office; it is not part of pricing.
