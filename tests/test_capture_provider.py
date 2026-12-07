import pytest

from app.providers.base import OutgoingSms, ProviderResult
from app.providers.capture import CaptureProvider


def _sms(to: str) -> OutgoingSms:
    return OutgoingSms(to=to, header="ABCDEF", text="hi", dlt_template_id="1107160000000000001",
                       pe_id="1101234567890123456")


@pytest.mark.parametrize(
    "to, status",
    [("+919000000002", "failed"), ("+919000000003", "pending"), ("+919876543210", "delivered")],
)
def test_simulated_status(to, status):
    result = CaptureProvider().send(_sms(to))
    assert isinstance(result, ProviderResult)
    assert result.delivery_status == status
