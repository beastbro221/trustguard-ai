---
sidebar_position: 4
---

# Billing API

Manage subscriptions, view usage, and access invoices via the Stripe-powered billing API.

## Get Plans

```http
GET /api/v1/billing/plans
Authorization: Bearer TOKEN
```

### Response

```json
[
  {
    "tier": "free",
    "name": "Free",
    "mau_limit": 100,
    "api_daily_limit": 1000,
    "apps_limit": 2,
    "price_monthly": 0
  },
  {
    "tier": "pro",
    "name": "Professional",
    "mau_limit": 10000,
    "api_daily_limit": 50000,
    "apps_limit": 20,
    "price_monthly": 99,
    "stripe_price_id": "price_..."
  }
]
```

## Get Usage

```http
GET /api/v1/billing/usage
Authorization: Bearer TOKEN
```

Returns current MAU count, daily API calls, connected apps, webhooks, and Stripe subscription info.

## Create Checkout Session

Redirect users to Stripe Checkout for plan upgrades.

```http
POST /api/v1/billing/create-checkout-session
Authorization: Bearer TOKEN
Content-Type: application/json

{
  "org_id": 1,
  "price_id": "price_..."
}
```

### Response

```json
{
  "checkout_url": "https://checkout.stripe.com/c/pay/...",
  "session_id": "cs_..."
}
```

Redirect the user to `checkout_url`. After payment, they will be redirected back to your app.

## Create Customer Portal Session

Allow users to manage their subscription (cancel, update payment, view invoices).

```http
POST /api/v1/billing/create-portal-session
Authorization: Bearer TOKEN
Content-Type: application/json

{
  "org_id": 1
}
```

### Response

```json
{
  "portal_url": "https://billing.stripe.com/p/session/..."
}
```

## Get Invoices

```http
GET /api/v1/billing/invoices
Authorization: Bearer TOKEN
```

### Response

```json
[
  {
    "id": "in_...",
    "date": "2026-06-01",
    "amount": 9900,
    "currency": "usd",
    "status": "paid",
    "plan": "Pro",
    "pdf_url": "https://pay.stripe.com/invoice/..."
  }
]
```

## Usage Enforcement

The API automatically enforces plan limits:

| Error | Status | Trigger |
|-------|--------|---------|
| `payment_required` | 402 | Subscription is `past_due` |
| `mau_limit_exceeded` | 429 | Monthly Active Users exceed plan limit |
| `api_limit_exceeded` | 429 | Daily API calls exceed plan limit |

```json
{
  "error": "mau_limit_exceeded",
  "message": "Monthly Active User limit exceeded (105/100). Upgrade your plan.",
  "current": 105,
  "limit": 100,
  "plan": "free"
}
```
