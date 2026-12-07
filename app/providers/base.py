"""The interface every SMS provider implements.

Stage 1 has only CaptureProvider. A real gateway is a new class with the same
`send` method; the send service and API do not change.
"""

from dataclasses import dataclass
from typing import Literal, Protocol

DeliveryStatus = Literal["delivered", "failed", "pending"]


@dataclass(frozen=True)
class OutgoingSms:
    to: str  # +91XXXXXXXXXX
    header: str
    text: str
    dlt_template_id: str
    pe_id: str


@dataclass(frozen=True)
class ProviderResult:
    delivery_status: DeliveryStatus
    provider_message_id: str | None = None


class SmsProvider(Protocol):
    def send(self, sms: OutgoingSms) -> ProviderResult: ...
