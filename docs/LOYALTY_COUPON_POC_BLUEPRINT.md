# Loyalty, Coupon, and Rewards POC Blueprint

## Goal

Build a realistic ecommerce loyalty platform by reusing existing AEM engagement experiences (spin wheel and scratch card) while making rewards, coupons, and points fully server-authoritative.

## Should We Advertise Loyalty Across The Site?

Yes. In real ecommerce, loyalty messaging is a continuous journey, not a single page.

Recommended placements:

1. Home hero: Join and save with member rewards.
2. Product detail: Earn X points if you buy today.
3. Cart: You are Y points away from next tier benefit.
4. Checkout: Apply points and member coupons.
5. Order confirmation: You earned X points from this order.
6. My Account: Tier progress, points history, coupon wallet.
7. AEM popups and game overlays: Instant rewards tied to membership.

---

## 1) DB Schema SQL

Use this as initial SQL (PostgreSQL compatible) for a new loyalty-coupon service database.

```sql
-- ============================================================
-- loyalty_coupon.sql
-- ============================================================

CREATE TABLE IF NOT EXISTS loyalty_accounts (
    user_id              BIGINT PRIMARY KEY,
    current_points       INTEGER NOT NULL DEFAULT 0,
    lifetime_points      BIGINT NOT NULL DEFAULT 0,
    tier_code            VARCHAR(20) NOT NULL DEFAULT 'SILVER',
    tier_progress_points INTEGER NOT NULL DEFAULT 0,
    created_at           TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at           TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS loyalty_ledger (
    id                   BIGSERIAL PRIMARY KEY,
    user_id              BIGINT NOT NULL,
    transaction_type     VARCHAR(30) NOT NULL, -- EARN, REDEEM, BONUS, REVERSAL, EXPIRE
    points_delta         INTEGER NOT NULL,
    points_balance_after INTEGER NOT NULL,
    source_type          VARCHAR(30) NOT NULL, -- ORDER, SPIN, SCRATCH, MANUAL, BUDGET_GAME
    source_ref           VARCHAR(120),         -- order_id, spin_txn_id, etc.
    idempotency_key      VARCHAR(120) NOT NULL,
    status               VARCHAR(20) NOT NULL DEFAULT 'POSTED', -- POSTED, REVERSED
    metadata_json        JSONB,
    expires_at           TIMESTAMP,
    created_at           TIMESTAMP NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_loyalty_ledger_idempotency UNIQUE (idempotency_key),
    CONSTRAINT fk_loyalty_ledger_account FOREIGN KEY (user_id)
        REFERENCES loyalty_accounts(user_id)
);

CREATE INDEX IF NOT EXISTS idx_loyalty_ledger_user_time
    ON loyalty_ledger(user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS loyalty_tier_rules (
    tier_code            VARCHAR(20) PRIMARY KEY, -- SILVER, GOLD, PLATINUM
    min_lifetime_points  BIGINT NOT NULL,
    earn_multiplier      NUMERIC(5,2) NOT NULL,
    redeem_cap_percent   NUMERIC(5,2) NOT NULL,
    benefits_json        JSONB,
    is_active            BOOLEAN NOT NULL DEFAULT TRUE,
    created_at           TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS loyalty_tier_history (
    id                   BIGSERIAL PRIMARY KEY,
    user_id              BIGINT NOT NULL,
    from_tier            VARCHAR(20) NOT NULL,
    to_tier              VARCHAR(20) NOT NULL,
    reason               VARCHAR(100) NOT NULL,
    created_at           TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS coupon_templates (
    id                   BIGSERIAL PRIMARY KEY,
    template_code        VARCHAR(60) NOT NULL UNIQUE,
    title                VARCHAR(120) NOT NULL,
    discount_type        VARCHAR(20) NOT NULL, -- PERCENT, FIXED, FREE_SHIPPING
    discount_value       NUMERIC(10,2) NOT NULL,
    min_order_amount     NUMERIC(12,2) DEFAULT 0,
    max_discount_amount  NUMERIC(12,2),
    is_stackable         BOOLEAN NOT NULL DEFAULT FALSE,
    per_user_limit       INTEGER NOT NULL DEFAULT 1,
    valid_from           TIMESTAMP NOT NULL,
    valid_to             TIMESTAMP NOT NULL,
    eligibility_json     JSONB,
    created_at           TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at           TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS user_coupons (
    id                   BIGSERIAL PRIMARY KEY,
    user_id              BIGINT,
    session_id           VARCHAR(120),
    coupon_template_id   BIGINT NOT NULL,
    coupon_code          VARCHAR(80) NOT NULL UNIQUE,
    status               VARCHAR(20) NOT NULL DEFAULT 'ISSUED', -- ISSUED, LOCKED, REDEEMED, EXPIRED, RELEASED
    issued_by            VARCHAR(30) NOT NULL, -- SPIN, SCRATCH, BUDGET_GAME, CAMPAIGN
    issued_ref           VARCHAR(120),
    lock_ref             VARCHAR(120), -- checkout quote id / order draft id
    expires_at           TIMESTAMP,
    metadata_json        JSONB,
    created_at           TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at           TIMESTAMP NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_user_coupons_template FOREIGN KEY (coupon_template_id)
        REFERENCES coupon_templates(id)
);

CREATE INDEX IF NOT EXISTS idx_user_coupons_user_status
    ON user_coupons(user_id, status, expires_at);

CREATE TABLE IF NOT EXISTS coupon_redemptions (
    id                   BIGSERIAL PRIMARY KEY,
    user_coupon_id       BIGINT NOT NULL,
    order_id             VARCHAR(80) NOT NULL,
    discount_amount      NUMERIC(12,2) NOT NULL,
    redeemed_at          TIMESTAMP NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_coupon_redeem_once UNIQUE (user_coupon_id, order_id),
    CONSTRAINT fk_coupon_redemptions_user_coupon FOREIGN KEY (user_coupon_id)
        REFERENCES user_coupons(id)
);

CREATE TABLE IF NOT EXISTS engagement_claims (
    id                   BIGSERIAL PRIMARY KEY,
    claim_type           VARCHAR(20) NOT NULL, -- SPIN, SCRATCH
    user_id              BIGINT,
    session_id           VARCHAR(120),
    campaign_id          VARCHAR(120) NOT NULL,
    idempotency_key      VARCHAR(120) NOT NULL,
    outcome_type         VARCHAR(20) NOT NULL, -- COUPON, POINTS, NONE
    outcome_value        VARCHAR(120),
    metadata_json        JSONB,
    created_at           TIMESTAMP NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_engagement_claim UNIQUE (claim_type, campaign_id, idempotency_key)
);

CREATE INDEX IF NOT EXISTS idx_engagement_claim_user_day
    ON engagement_claims(claim_type, user_id, created_at DESC);

-- Initial tier setup
INSERT INTO loyalty_tier_rules (tier_code, min_lifetime_points, earn_multiplier, redeem_cap_percent, benefits_json)
VALUES
  ('SILVER', 0, 1.00, 20.00, '{"benefits":["base_earn"]}'),
  ('GOLD', 10000, 1.20, 30.00, '{"benefits":["boosted_earn","monthly_coupon"]}'),
  ('PLATINUM', 30000, 1.50, 40.00, '{"benefits":["max_earn","priority_campaigns","shipping_coupon"]}')
ON CONFLICT (tier_code) DO NOTHING;
```

---

## 2) API Contracts (Request and Response Examples)

### 2.1 Loyalty APIs

### GET /loyalty/v1/me

Response:

```json
{
  "user_id": 1024,
  "current_points": 4280,
  "lifetime_points": 15420,
  "tier": "GOLD",
  "next_tier": "PLATINUM",
  "points_to_next_tier": 14580,
  "benefits": ["boosted_earn", "monthly_coupon"]
}
```

### GET /loyalty/v1/me/ledger?limit=20&offset=0

Response:

```json
{
  "items": [
    {
      "id": 9901,
      "transaction_type": "EARN",
      "points_delta": 120,
      "source_type": "ORDER",
      "source_ref": "ORD-7A10B",
      "created_at": "2026-08-08T09:10:00Z"
    },
    {
      "id": 9902,
      "transaction_type": "BONUS",
      "points_delta": 200,
      "source_type": "SCRATCH",
      "source_ref": "SCR-9D33",
      "created_at": "2026-08-08T09:12:00Z"
    }
  ],
  "total": 2
}
```

### POST /loyalty/v1/redeem/quote

Request:

```json
{
  "cart_id": 321,
  "requested_points": 500,
  "currency": "JPY",
  "subtotal": 8600
}
```

Response:

```json
{
  "allowed": true,
  "redeemable_points": 500,
  "discount_amount": 500,
  "remaining_points": 3780,
  "rule_notes": ["tier_cap_ok", "min_step_ok"]
}
```

### POST /loyalty/v1/redeem/commit

Request:

```json
{
  "order_id": "ORD-7A10B",
  "cart_id": 321,
  "points_to_redeem": 500,
  "idempotency_key": "redeem-ord-7a10b-v1"
}
```

Response:

```json
{
  "status": "POSTED",
  "points_debited": 500,
  "current_points": 3780,
  "ledger_txn_id": 9910
}
```

### POST /loyalty/v1/earn/order

Request:

```json
{
  "order_id": "ORD-7A10B",
  "base_points": 86,
  "tier_multiplier": 1.2,
  "idempotency_key": "earn-ord-7a10b-v1"
}
```

Response:

```json
{
  "status": "POSTED",
  "points_credited": 103,
  "current_points": 3883,
  "tier": "GOLD"
}
```

### 2.2 Coupon APIs

### GET /coupon/v1/me?status=ISSUED

Response:

```json
{
  "items": [
    {
      "coupon_code": "SPIN20-X8K2Q",
      "title": "20% off",
      "discount_type": "PERCENT",
      "discount_value": 20,
      "min_order_amount": 3000,
      "status": "ISSUED",
      "expires_at": "2026-08-09T23:59:59Z"
    }
  ]
}
```

### POST /coupon/v1/apply/quote

Request:

```json
{
  "coupon_code": "SPIN20-X8K2Q",
  "cart_id": 321,
  "subtotal": 8600,
  "shipping_fee": 550
}
```

Response:

```json
{
  "valid": true,
  "discount_amount": 1720,
  "discount_type": "PERCENT",
  "stackable_with_points": false,
  "message": "Coupon applied successfully"
}
```

### POST /coupon/v1/lock

Request:

```json
{
  "coupon_code": "SPIN20-X8K2Q",
  "lock_ref": "checkout-321-draft-1",
  "idempotency_key": "lock-checkout-321-draft-1"
}
```

Response:

```json
{
  "status": "LOCKED",
  "coupon_code": "SPIN20-X8K2Q",
  "lock_ref": "checkout-321-draft-1"
}
```

### POST /coupon/v1/redeem

Request:

```json
{
  "coupon_code": "SPIN20-X8K2Q",
  "order_id": "ORD-7A10B",
  "discount_amount": 1720,
  "idempotency_key": "redeem-ord-7a10b-coupon-v1"
}
```

Response:

```json
{
  "status": "REDEEMED",
  "order_id": "ORD-7A10B",
  "coupon_code": "SPIN20-X8K2Q"
}
```

### 2.3 Engagement APIs (Spin and Scratch)

### POST /engagement/v1/rewards/spin/claim

Request:

```json
{
  "campaign_id": "home-wheel-2026-08",
  "user_id": 1024,
  "session_id": "web-abc123",
  "idempotency_key": "spin-1024-20260808-1"
}
```

Response examples:

```json
{
  "status": "CLAIMED",
  "outcome_type": "COUPON",
  "coupon_code": "SPIN20-X8K2Q",
  "message": "You won 20% off"
}
```

```json
{
  "status": "CLAIMED",
  "outcome_type": "POINTS",
  "points": 300,
  "message": "You won 300 bonus points"
}
```

### POST /engagement/v1/rewards/scratch/claim

Request:

```json
{
  "campaign_id": "cart-scratch-2026-08",
  "user_id": 1024,
  "session_id": "web-abc123",
  "idempotency_key": "scratch-1024-20260808-1"
}
```

Response:

```json
{
  "status": "CLAIMED",
  "outcome_type": "POINTS",
  "points": 200,
  "message": "Scratch reward credited"
}
```

---

## 3) Service-to-Service Sequence Diagrams

### 3.1 Spin wheel to coupon issuance

```mermaid
sequenceDiagram
    participant U as User
    participant FE as Frontend AEM Popup
    participant ENG as Engagement API
    participant CPM as Coupon Service
    participant LTY as Loyalty Service

    U->>FE: Click Spin
    FE->>ENG: POST spin/claim (idempotency_key)
    ENG->>ENG: Validate daily and per-user limits
    ENG->>ENG: Resolve outcome from campaign rules
    alt Outcome is coupon
        ENG->>CPM: Issue user coupon
        CPM-->>ENG: coupon_code
        ENG-->>FE: CLAIMED + coupon_code
    else Outcome is points
        ENG->>LTY: Credit bonus points
        LTY-->>ENG: ledger_txn_id + new balance
        ENG-->>FE: CLAIMED + points
    end
```

### 3.2 Scratch card points in cart

```mermaid
sequenceDiagram
    participant U as User
    participant FE as Cart Scratch UI
    participant ENG as Engagement API
    participant LTY as Loyalty Service
    participant CHK as Checkout Service

    U->>FE: Reveal scratch result
    FE->>ENG: POST scratch/claim
    ENG->>LTY: Credit scratch bonus
    LTY-->>ENG: Updated balance
    ENG-->>FE: Points awarded
    FE->>CHK: GET checkout summary
    CHK->>LTY: GET loyalty/me
    LTY-->>CHK: available points
    CHK-->>FE: summary with updated points
```

### 3.3 Checkout lock, redeem, and earn

```mermaid
sequenceDiagram
    participant FE as Frontend Checkout
    participant CHK as Checkout Service
    participant CPM as Coupon Service
    participant LTY as Loyalty Service
    participant ORD as Order Placement

    FE->>CHK: Get quote with coupon and points
    CHK->>CPM: coupon/apply/quote
    CHK->>LTY: redeem/quote
    CHK-->>FE: final quote

    FE->>CHK: Place order
    CHK->>CPM: coupon/lock
    CHK->>LTY: redeem/commit
    CHK->>ORD: create order
    alt order success
        CHK->>CPM: coupon/redeem
        CHK->>LTY: earn/order
        CHK-->>FE: success
    else order failure
        CHK->>CPM: coupon/release
        CHK->>LTY: redeem/release
        CHK-->>FE: failure
    end
```

---

## 4) Exact File-Level Change Plan For Existing Microservices

This plan maps to current repository files and adds only what is required for a realistic POC.

## 4.1 Product service (existing ads and game logic)

Update:

1. backend/product-service/app/routes/ads_routes.py
2. backend/product-service/app/schemas.py

Add:

1. backend/product-service/app/reward_client.py

Changes:

1. Replace direct coupon string creation in budget game completion with API call to coupon service issue endpoint.
2. Add server claim endpoints for spin and scratch (or create new engagement_routes.py under product-service).
3. Persist claim idempotency and per-day limits via Redis keys plus database fallback.

## 4.2 Checkout service

Update:

1. backend/checkout-service/app/service.py
2. backend/checkout-service/app/schemas.py
3. backend/checkout-service/app/routes/checkout_routes.py

Add:

1. backend/checkout-service/app/loyalty_client.py
2. backend/checkout-service/app/coupon_client.py

Changes:

1. Remove fixed AVAILABLE_POINTS logic and fetch live points from loyalty service.
2. Add checkout quote API with coupon and points calculation.
3. On place-order flow, call coupon lock/redeem and points redeem/commit.

## 4.3 Cart service

Update:

1. backend/cart-service/app/schemas.py
2. backend/cart-service/app/service.py
3. backend/cart-service/app/routes/cart_routes.py

Changes:

1. Keep points_to_earn estimation and expose optional loyalty teaser fields:
   points_to_next_reward and tier_hint.
2. Add optional reward preview call integration if checkout quote is required from cart UI.

## 4.4 User service

Update:

1. backend/user-service/app/routes/user_routes.py
2. backend/user-service/app/schemas.py

Changes:

1. Ensure user profile returns loyalty-segmentation fields needed for eligibility:
   is_new_user, registration_date, locale, marketing_opt_in.

## 4.5 New loyalty-coupon service (recommended as new backend service)

Add new service folder:

1. backend/loyalty-service/app/main.py
2. backend/loyalty-service/app/database.py
3. backend/loyalty-service/app/models.py
4. backend/loyalty-service/app/schemas.py
5. backend/loyalty-service/app/routes/loyalty_routes.py
6. backend/loyalty-service/app/routes/coupon_routes.py
7. backend/loyalty-service/app/routes/engagement_routes.py
8. backend/loyalty-service/requirements.txt
9. backend/loyalty-service/Dockerfile
10. backend/loyalty-service/alembic.ini
11. backend/loyalty-service/alembic/versions/xxxx_init_loyalty_coupon.py

## 4.6 Frontend

Update:

1. frontend/src/components/AemPopupMessage.jsx
2. frontend/src/components/AemCartScratchBanner.jsx
3. frontend/src/pages/CheckoutPage.jsx
4. frontend/src/pages/MyPage.jsx
5. frontend/src/services/api.js

Changes:

1. Spin/scratch components should call server claim APIs and render returned outcome only.
2. Checkout should request quote and display final discount composition:
   coupon discount, points discount, final payable.
3. My page should show loyalty summary, tier progress, coupon wallet, ledger.

## 4.7 Infra and compose

Update:

1. docker-compose.yml
2. k8s/ecommerce-platform.yaml

Changes:

1. Add loyalty-service container and service wiring.
2. Add env vars for inter-service URLs and idempotency timeout settings.

---

## Suggested Milestones

1. Milestone A: Implement SQL + loyalty-service read APIs (me, ledger, coupons list).
2. Milestone B: Add spin/scratch claim APIs and connect frontend engagement components.
3. Milestone C: Integrate checkout quote, lock, commit, redeem flow.
4. Milestone D: Add My Page loyalty wallet and tier progress.

---

## Non-Negotiable Production-like Rules For This POC

1. Reward outcome must be computed in backend, not browser.
2. Every points movement must have a ledger record.
3. Every write endpoint must support idempotency_key.
4. Coupon state must support lock, redeem, release.
5. Order cancellation must reverse points earn and release locks if needed.
