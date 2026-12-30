import hashlib
import hmac
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass

from fastapi import HTTPException, status


@dataclass(frozen=True)
class GatewayOrder:
    order_id: str
    amount_paise: int
    currency: str = "INR"
    provider: str = "mock"


@dataclass(frozen=True)
class VerifiedPaymentWebhook:
    order_id: str
    payment_id: str
    amount_paise: int
    status: str  # "paid" | "failed" | "cancelled"


class PaymentGateway(ABC):
    @abstractmethod
    def create_order(self, amount_paise: int, receipt_ref: str) -> GatewayOrder:
        """Create a payment order with the gateway."""

    @abstractmethod
    def verify_webhook(self, payload: bytes, signature: str) -> VerifiedPaymentWebhook:
        """Verify webhook signature and extract normalized payment event."""


class MockPaymentGateway(PaymentGateway):
    """Local mock payment gateway using real HMAC-SHA256 webhook signature verification."""

    def __init__(self, webhook_secret: str) -> None:
        self.webhook_secret = webhook_secret

    def create_order(self, amount_paise: int, receipt_ref: str) -> GatewayOrder:
        return GatewayOrder(order_id=f"mock_order_{receipt_ref}", amount_paise=amount_paise)

    def sign_payload(self, payload: bytes) -> str:
        return hmac.new(self.webhook_secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()

    def verify_webhook(self, payload: bytes, signature: str) -> VerifiedPaymentWebhook:
        if not signature:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Webhook signature missing.",
            )
        expected = self.sign_payload(payload)
        if not hmac.compare_digest(expected, signature.strip()):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid webhook signature.",
            )
        try:
            data = json.loads(payload.decode("utf-8"))
            order_id = str(data["order_id"])
            payment_id = str(data["payment_id"])
            amount_paise = int(data["amount_paise"])
            event_status = str(data["status"])
        except (ValueError, KeyError, TypeError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid webhook payload.",
            ) from exc

        if event_status not in {"paid", "failed", "cancelled"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported webhook payment status.",
            )

        return VerifiedPaymentWebhook(
            order_id=order_id,
            payment_id=payment_id,
            amount_paise=amount_paise,
            status=event_status,
        )


def get_payment_gateway(provider: str, webhook_secret: str) -> PaymentGateway:
    if provider == "mock":
        return MockPaymentGateway(webhook_secret=webhook_secret)
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Unknown payment provider '{provider}'.",
    )
