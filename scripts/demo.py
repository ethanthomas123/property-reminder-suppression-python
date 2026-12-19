import argparse
import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.property_mail import InspectionReminder, load_client


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("recipient", help="email address that should receive the reminder")
    args = parser.parse_args()
    reminder = InspectionReminder(
        inspection_id="inspection-204",
        tenant_email=args.recipient,
        due_date="2026-11-03",
    )
    result = load_client().send_inspection_reminder(reminder)
    print(result)


if __name__ == "__main__":
    main()
