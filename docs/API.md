# API

The specification is in [openapi.yaml](openapi.yaml). The application serves interactive documentation at `/api/docs/`.

## Connect

1. In **ERP > API et intégrations**, create a client. Link it to a product to limit it to that product's data.
2. Tick only the scopes it needs, then create a key. The key is shown once; only its fingerprint is stored.
3. Send it with every request:

```
curl -H "Authorization: Api-Key <key>" https://codegrowthalive.com/api/v1/products/
```

A missing or revoked key gets 401, a missing scope 403, and a client over its quota per minute 429. Lists return 50 rows per page.

## Webhooks

Each delivery is signed: `HMAC-SHA256(secret, "<timestamp>.<body>")`. Compare the signature in constant time and refuse old timestamps. Failed deliveries are retried by the `deliver-webhooks` task, which needs Celery.
