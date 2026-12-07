from app.providers.base import DeliveryStatus, OutgoingSms, ProviderResult

# Recipient numbers that simulate a delivery outcome other than "delivered".
SIMULATED_STATUSES: dict[str, DeliveryStatus] = {
    "+919000000002": "failed",
    "+919000000003": "pending",
}


class CaptureProvider:
    """Sends nothing. Decides a simulated delivery status from the recipient number."""

    def send(self, sms: OutgoingSms) -> ProviderResult:
        return ProviderResult(delivery_status=SIMULATED_STATUSES.get(sms.to, "delivered"))
