from src.property_mail import InfraiClient, InspectionReminder


class FakeClient(InfraiClient):
    def __init__(self, suppressed: bool) -> None:
        super().__init__("test-key")
        self.suppressed = suppressed
        self.sent = False

    def suppression_check(self, email: str) -> bool:
        return self.suppressed

    def send_email(self, to: str, subject: str, body: str) -> str:
        self.sent = True
        return "message-204"


def test_hard_bounce_suppression_skips_inspection_reminder() -> None:
    client = FakeClient(suppressed=True)
    result = client.send_inspection_reminder(
        InspectionReminder("inspection-204", "bounced@example.com", "2026-11-03")
    )

    assert result.sent is False
    assert result.reason == "suppressed"
    assert client.sent is False


def test_clear_address_sends_and_returns_message_id() -> None:
    client = FakeClient(suppressed=False)
    result = client.send_inspection_reminder(
        InspectionReminder("inspection-205", "tenant@example.com", "2026-11-03")
    )

    assert result.sent is True
    assert result.message_id == "message-204"
