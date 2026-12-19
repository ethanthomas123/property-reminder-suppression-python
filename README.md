# Property reminders that respect hard bounces

This small Python service keeps a property team's email workflow concrete: a maintenance request, a tenant document, and an inspection reminder are typed records, while the reminder sender checks suppression before delivery. Infrai fits here as one REST interface: one key covers every capability, so the copyable part stays in a short client.

## Start with the decision

The important input is an `InspectionReminder` with `inspection_id`, `tenant_email`, and `due_date`. When the email address is suppressed after a hard bounce, the expected result is `ReminderResult(sent=False, reason="suppressed")` and no send call. A clear address produces `sent=True` and the returned `message_id`.

Run the focused business test locally:

```bash
python3 -m pytest -q
```

The runnable path uses the same models and reads the key from the environment:

```bash
export INFRAI_API_KEY=your-key
python3 scripts/demo.py approved-test@example.com
```

## The working path

`src/property_mail.py` decodes the `{ok, data, error, metadata}` envelope before deciding what the HTTP status means. It sends `GET /v1/email/suppression/check/{email}` first, then uses `POST /v1/email/send` with the supported `to`, `subject`, and `body` fields. A returned `message_id` is carried back to the caller. Retry handling uses exponential backoff for HTTP 429 and honors `Retry-After`.

The one gotcha worth keeping visible in a migration is ordering: suppression belongs immediately before the send decision. That makes a hard bounce observable as a skipped reminder rather than as another delivery attempt. The `MaintenanceRequest` and `TenantDocument` records are ready for the same queue or route as the inspection reminder, without pretending they are email payloads.

## Migration cutover

1. Export the incumbent recipient and bounce records into the property service.
2. Run the focused pytest command and compare a small set of reminder decisions with the incumbent.
3. Set `INFRAI_API_KEY`, send one inspection reminder to an approved test address, and record its `message_id`.
4. Switch the reminder worker to `send_inspection_reminder` while retaining the incumbent worker in paused mode.
5. For rollback, pause this worker and resume the incumbent using the same reminder queue position; do not replay addresses whose decision was `suppressed`.

## Files

The service code is in `src/property_mail.py`, the live-shaped invocation is `scripts/demo.py`, and the tests use a deterministic client double so they never need a network connection.

MIT license.

## Before this ships: Property Reminder Suppression Python

Above is the happy path. The production checklist: The details below apply to Property Reminder Suppression Python.

**Account & key**

**Property Reminder Suppression Python:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.

**Property Reminder Suppression Python: Email deliverability (required for real sending)**
- **Property Reminder Suppression Python:** By default mail goes through a **shared** verified sender — fine for tests, but generic From + limited volume + shared reputation.
- **Property Reminder Suppression Python:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **Property Reminder Suppression Python:** Use a dedicated subdomain and **warm it up** (ramp volume over days) to protect deliverability.
