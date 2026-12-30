import logging
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


class OtpProvider(ABC):
    @abstractmethod
    def send_otp(self, phone_e164: str, otp_code: str, gym_name: str) -> None:
        """Deliver a 4-digit OTP to the given phone number."""


class ConsoleMockOtpProvider(OtpProvider):
    """Development mock OTP provider that logs OTPs and records last OTPs for test inspection."""

    def __init__(self) -> None:
        self.last_sent: dict[str, str] = {}

    def send_otp(self, phone_e164: str, otp_code: str, gym_name: str) -> None:
        self.last_sent[phone_e164] = otp_code
        logger.warning("[MOCK OTP] %s -> %s (OTP: %s)", gym_name, phone_e164, otp_code)


_otp_provider: OtpProvider = ConsoleMockOtpProvider()


def get_otp_provider() -> OtpProvider:
    return _otp_provider
