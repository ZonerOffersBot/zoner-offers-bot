# Digital Shop migration test environment
This branch is isolated from the current deal bot. Do not point it at production data.

## Test deployment
Create a separate Render service using `render-digital-shop-test.yaml` (or configure the same settings manually). Set:
- `BOT_TOKEN`: a dedicated Telegram test-bot token from BotFather, never the live bot token.
- `TEST_DATABASE_URL`: a dedicated PostgreSQL test database URL, never the production database URL.
- `SHOP_TEST_MODE=1`
- `PAYMENTS_ENABLED=0`
- `ADMIN_IDS`: test admin Telegram IDs.

The application refuses to start in test mode without TEST_DATABASE_URL and refuses to use the configured production DATABASE_URL as its test database. Payment gateways remain disabled; no real deposits or charges are processed.

## Current rollout order
1. Refund/replacement foundations.
2. Bulk discounts and purchase summary foundation.
3. Referral tracking foundation.
4. Daily sales reporting foundation.
5. Payment gateway auto-verification intentionally deferred until separate signed-webhook tests and provider sandbox validation.

## Important
The schema and service primitives are staged; not all 300 UI workflows are implemented yet. CI checks syntax and safety unit tests. A green CI run is not a substitute for end-to-end Telegram + PostgreSQL testing.
