from abc import ABC, abstractmethod
from dataclasses import dataclass
from urllib.parse import quote


@dataclass(frozen=True)
class OutboundMessageResult:
    channel: str
    click_to_chat_url: str | None
    delivered: bool


class MessagingProvider(ABC):
    @abstractmethod
    def prepare_message(self, phone_e164: str, text: str) -> OutboundMessageResult:
        """Prepare or send a WhatsApp message."""


class WhatsAppClickToChatProvider(MessagingProvider):
    """Version 1 provider: generates official wa.me click-to-chat links for tap-through sending."""

    def prepare_message(self, phone_e164: str, text: str) -> OutboundMessageResult:
        digits = phone_e164.lstrip("+")
        url = f"https://wa.me/{digits}?text={quote(text)}"
        return OutboundMessageResult(channel="whatsapp_click", click_to_chat_url=url, delivered=False)
