"""Sends one test text through the SMS Service, to check the gateway phone works.

    .venv/bin/python run_test_sms.py 09171234567
    .venv/bin/python run_test_sms.py 09171234567 "Your own message"

Uses SMS_PROVIDER from backend/.env (mock unless it says smsgate). Nothing is saved in the database.
"""

import sys
import time

import config  # noqa: F401  (loads backend/.env)
from services.sms import get_sms_service

if len(sys.argv) < 2:
    sys.exit(__doc__)

phone = sys.argv[1]
text = sys.argv[2] if len(sys.argv) > 2 else "SAKA test: if you got this, SMS alerts work."

sms = get_sms_service()
print(f"Sender: {sms.name}")
result = sms.send(phone, text)
if not result.ok:
    sys.exit(f"Not sent: {result.error}")
print(f"Accepted. Gateway id: {result.gateway_id}, state: {result.state}")

# Ask a few times how it is going (Pending -> Processed -> Sent -> Delivered).
for _ in range(6):
    time.sleep(5)
    state = sms.state(result.gateway_id) if result.gateway_id else None
    print(f"State: {state}")
    if state in ("Sent", "Delivered", "Failed", "Cancelled"):
        break
