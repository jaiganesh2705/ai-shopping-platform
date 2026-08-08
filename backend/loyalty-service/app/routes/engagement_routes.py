import random
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session

from app.database import get_db
from app.identity import resolve_member_key
from app.models import EngagementClaim
from app.reward_service import issue_coupon, post_points
from app.schemas import RewardClaimRequest, RewardClaimResponse

router = APIRouter(prefix="/api/v1/engagement", tags=["engagement"])


def _load_existing_claim(db: Session, claim_type: str, campaign_id: str, idempotency_key: str) -> EngagementClaim | None:
    return (
        db.query(EngagementClaim)
        .filter(
            EngagementClaim.claim_type == claim_type,
            EngagementClaim.campaign_id == campaign_id,
            EngagementClaim.idempotency_key == idempotency_key,
        )
        .first()
    )


@router.post("/rewards/spin/claim", response_model=RewardClaimResponse)
def claim_spin_reward(
    payload: RewardClaimRequest,
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    existing = _load_existing_claim(db, "SPIN", payload.campaign_id, payload.idempotency_key)
    if existing:
        points = int(existing.outcome_value) if existing.outcome_type == "POINTS" and existing.outcome_value else None
        coupon_code = existing.outcome_value if existing.outcome_type == "COUPON" else None
        return RewardClaimResponse(
            status="CLAIMED",
            outcome_type=existing.outcome_type,
            points=points,
            coupon_code=coupon_code,
            message="Reward already claimed",
        )

    member_key = payload.user_id or resolve_member_key(x_user_id, payload.session_id or x_session_id)
    session_id = payload.session_id or x_session_id

    roll = random.random()
    if roll < 0.35:
        coupon = issue_coupon(
            db,
            template_code="SPIN20",
            issued_by="SPIN",
            issued_ref=payload.campaign_id,
            user_id=member_key,
            session_id=session_id,
            prefix="SPIN20",
        )
        outcome_type = "COUPON"
        outcome_value = coupon.coupon_code
        message = "You won 20% off"
        points = None
        coupon_code = coupon.coupon_code
    elif roll < 0.80:
        points = random.choice([100, 150, 200, 300, 500])
        post_points(
            db,
            user_id=member_key,
            points_delta=points,
            transaction_type="BONUS",
            source_type="SPIN",
            source_ref=payload.campaign_id,
            idempotency_key=f"spin:{payload.idempotency_key}",
            metadata_json={"campaign_id": payload.campaign_id},
        )
        outcome_type = "POINTS"
        outcome_value = str(points)
        message = f"You won {points} bonus points"
        coupon_code = None
    else:
        points = None
        outcome_type = "NONE"
        outcome_value = None
        message = "Better luck next spin"
        coupon_code = None

    db.add(
        EngagementClaim(
            claim_type="SPIN",
            user_id=member_key,
            session_id=session_id,
            campaign_id=payload.campaign_id,
            idempotency_key=payload.idempotency_key,
            outcome_type=outcome_type,
            outcome_value=outcome_value,
            metadata_json={"claimed_at": datetime.now(timezone.utc).isoformat()},
        )
    )
    db.commit()

    return RewardClaimResponse(
        status="CLAIMED",
        outcome_type=outcome_type,
        points=points,
        coupon_code=coupon_code,
        message=message,
    )


@router.post("/rewards/scratch/claim", response_model=RewardClaimResponse)
def claim_scratch_reward(
    payload: RewardClaimRequest,
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    existing = _load_existing_claim(db, "SCRATCH", payload.campaign_id, payload.idempotency_key)
    if existing:
        points = int(existing.outcome_value) if existing.outcome_type == "POINTS" and existing.outcome_value else None
        return RewardClaimResponse(
            status="CLAIMED",
            outcome_type=existing.outcome_type,
            points=points,
            message="Scratch reward already claimed",
        )

    member_key = payload.user_id or resolve_member_key(x_user_id, payload.session_id or x_session_id)
    session_id = payload.session_id or x_session_id

    won = random.random() < 0.6
    points = random.choice([100, 150, 200, 300, 500]) if won else 0
    outcome_type = "POINTS" if won else "NONE"
    outcome_value = str(points) if won else None

    if won:
        post_points(
            db,
            user_id=member_key,
            points_delta=points,
            transaction_type="BONUS",
            source_type="SCRATCH",
            source_ref=payload.campaign_id,
            idempotency_key=f"scratch:{payload.idempotency_key}",
            metadata_json={"campaign_id": payload.campaign_id},
        )

    db.add(
        EngagementClaim(
            claim_type="SCRATCH",
            user_id=member_key,
            session_id=session_id,
            campaign_id=payload.campaign_id,
            idempotency_key=payload.idempotency_key,
            outcome_type=outcome_type,
            outcome_value=outcome_value,
            metadata_json={"claimed_at": datetime.now(timezone.utc).isoformat()},
        )
    )
    db.commit()

    return RewardClaimResponse(
        status="CLAIMED",
        outcome_type=outcome_type,
        points=points if won else None,
        message="Scratch reward credited" if won else "No reward this time",
    )
