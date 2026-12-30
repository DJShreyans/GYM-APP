from abc import ABC, abstractmethod
from dataclasses import dataclass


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
    status: str


class PaymentGateway(ABC):
    @abstractmethod
    def create_order(self, amount_paise: int, receipt_ref: str) -> GatewayOrder:
        """Create a payment order with the gateway."""

    @abstractmethod
    def verify_webhook(self, payload: bytes, signature: str) -> VerifiedPaymentWebhook:
        """Verify webhook signature and extract normalized payment event."""


class MockPaymentGateway(PaymentGateway):
    """Local mock gateway; real signature verification added in Phase 3."""

    def create_order(self, amount_paise: int, receipt_ref: str) -> GatewayOrder:
        return GatewayOrder(order_id=f"mock_order_{receipt_ref}", amount_paise=amount_paise)

    def verify_webhook(self, payload: bytes, signature: str) -> VerifiedPaymentWebhook:
        raise NotImplementedError("Webhook handling will be wired in Phase 3")
