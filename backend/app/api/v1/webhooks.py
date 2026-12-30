import json
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.integrations.payments import MockPaymentGateway, get_payment_gateway
from app.models import Membership
from app.schemas.phase3 import MockGatewaySimulateIn
from app.services.phase3 import process_payment_webhook

router = APIRouter(prefix="/api/v1", tags=["webhooks"])


@router.post("/webhooks/payments/{provider}")
async def payment_webhook(
    provider: str,
    request: Request,
    x_webhook_signature: str = Header(default="", alias="X-Webhook-Signature"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    payload = await request.body()
    gateway = get_payment_gateway(provider, settings.payment_webhook_secret)
    event = gateway.verify_webhook(payload, x_webhook_signature)
    return process_payment_webhook(db, event)


@router.post("/mock-gateway/simulate")
def simulate_mock_gateway_callback(
    body: MockGatewaySimulateIn,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """Dev-only mock payment gateway simulator that signs and dispatches a real webhook."""
    if settings.app_env == "production" or not settings.demo_mode or settings.payment_provider != "mock":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not available")

    ms = db.scalar(select(Membership).where(Membership.gateway_order_id == body.order_id))
    if ms is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order nahi mila.")

    gateway = MockPaymentGateway(webhook_secret=settings.payment_webhook_secret)
    payload_bytes = json.dumps(
        {
            "order_id": body.order_id,
            "payment_id": f"mock_pay_{secrets.token_hex(6)}",
            "amount_paise": ms.price_paise,
            "status": body.outcome,
        }
    ).encode("utf-8")
    sig = gateway.sign_payload(payload_bytes)
    event = gateway.verify_webhook(payload_bytes, sig)
    return process_payment_webhook(db, event)
