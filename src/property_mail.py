"""Typed property reminders with a suppression decision at the send boundary."""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    """An API envelope with ok=false."""

    def __init__(self, code: str, details: Any, status: int) -> None:
        super().__init__(f"Infrai request rejected: {code}")
        self.code = code
        self.details = details
        self.status = status


@dataclass(frozen=True)
class MaintenanceRequest:
    request_id: str
    unit: str
    summary: str


@dataclass(frozen=True)
class TenantDocument:
    document_id: str
    tenant_email: str
    label: str


@dataclass(frozen=True)
class InspectionReminder:
    inspection_id: str
    tenant_email: str
    due_date: str


@dataclass(frozen=True)
class ReminderResult:
    sent: bool
    reason: str
    message_id: str | None = None


class InfraiClient:
    """Small REST client that decodes the response envelope before status handling."""

    def __init__(self, api_key: str, opener: Callable[..., Any] = urlopen) -> None:
        self.api_key = api_key
        self.opener = opener
        self.base_url = "https://api.infrai.cc"

    def _request(self, method: str, path: str, query: dict[str, str] | None = None,
                 body: dict[str, Any] | None = None) -> dict[str, Any]:
        suffix = f"?{urlencode(query)}" if query else ""
        payload = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        for attempt in range(3):
            request = Request(self.base_url + path + suffix, data=payload, headers=headers, method=method)
            try:
                with self.opener(request, timeout=15) as response:
                    status = response.status
                    envelope = json.loads(response.read().decode("utf-8"))
                    if not envelope.get("ok"):
                        error = envelope.get("error") or {}
                        raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
                    return envelope
            except HTTPError as exc:
                raw = exc.read().decode("utf-8")
                envelope = json.loads(raw)
                if not envelope.get("ok"):
                    error = envelope.get("error") or {}
                    if exc.code != 429:
                        raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, exc.code) from exc
                    delay = float(exc.headers.get("Retry-After", "1"))
                    if attempt == 2:
                        raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, exc.code) from exc
                    time.sleep(delay * (2 ** attempt))
                    continue
                return envelope
            except URLError as exc:
                raise RuntimeError(f"Transport error: {exc.reason}") from exc
        raise RuntimeError("Request retry budget exhausted")

    def suppression_check(self, email: str) -> bool:
        envelope = self._request("GET", f"/v1/email/suppression/check/{email}")
        return bool(envelope.get("data", {}).get("suppressed", False))

    def send_email(self, to: str, subject: str, body: str) -> str:
        envelope = self._request(
            "POST",
            "/v1/email/send",
            body={"to": to, "subject": subject, "body": body},
        )
        return str(envelope["data"]["message_id"])

    def send_inspection_reminder(self, reminder: InspectionReminder) -> ReminderResult:
        if self.suppression_check(reminder.tenant_email):
            return ReminderResult(False, "suppressed")
        message_id = self.send_email(
            reminder.tenant_email,
            f"Inspection reminder for {reminder.due_date}",
            f"Please confirm access for inspection {reminder.inspection_id}.",
        )
        return ReminderResult(True, "sent", message_id)


def infrai_email_suppression_check(client: InfraiClient, email: str) -> bool:
    """Named call-site helper for readers copying the suppression pattern."""
    return client.suppression_check(email)  # infrai.email.suppression.check


def load_client() -> InfraiClient:
    key = os.environ.get("INFRAI_API_KEY")
    if not key:
        raise RuntimeError("INFRAI_API_KEY is required")
    return InfraiClient(key)


def new_request_key() -> str:
    return str(uuid.uuid4())
