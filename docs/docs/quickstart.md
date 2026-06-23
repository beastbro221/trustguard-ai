---
sidebar_position: 2
---

# Quick Start

Get TrustGuard AI protecting your application in under 5 minutes.

## Prerequisites

- A TrustGuard AI account ([sign up free](https://app.trustguard.ai))
- An application you want to protect

## Step 1: Create an Organization

After registering and verifying your email, create an organization:

```bash
curl -X POST https://api.trustguard.ai/api/v1/orgs \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name": "My Company", "slug": "my-company"}'
```

## Step 2: Register an OAuth Application

```bash
curl -X POST https://api.trustguard.ai/api/v1/apps \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "My Web App",
    "redirect_uris": "https://myapp.com/callback",
    "scopes": "openid profile email",
    "app_type": "web"
  }'
```

Save the `client_id` and `client_secret` from the response.

## Step 3: Integrate the OAuth Flow

Redirect users to the TrustGuard authorization endpoint:

```
https://api.trustguard.ai/oauth/authorize
  ?client_id=YOUR_CLIENT_ID
  &redirect_uri=https://myapp.com/callback
  &response_type=code
  &scope=openid+profile+email
  &state=RANDOM_STATE_VALUE
```

## Step 4: Exchange the Code for Tokens

After the user authorizes, exchange the authorization code:

```bash
curl -X POST https://api.trustguard.ai/oauth/token \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "grant_type=authorization_code\
      &code=AUTHORIZATION_CODE\
      &client_id=YOUR_CLIENT_ID\
      &client_secret=YOUR_CLIENT_SECRET\
      &redirect_uri=https://myapp.com/callback"
```

## Step 5: Set Up Webhooks (Optional)

Register a webhook to receive real-time security events:

```bash
curl -X POST https://api.trustguard.ai/api/v1/webhooks \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://myapp.com/webhooks/trustguard",
    "event_types": "trust_score_changed,session_terminated,anomaly_detected"
  }'
```

## Next Steps

- [API Reference](/api-reference/authentication) — Full endpoint documentation
- [Webhook Schemas](/webhook-schemas/trust_score_changed) — Event payload formats
- [SDK Guides](/sdk-guides/react-sdk) — Framework-specific integration guides
