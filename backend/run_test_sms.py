"""Sends one real test text through the SMS Service and follows its state, to check the gateway works.

    .venv/bin/python run_test_sms.py 09171234567
    .venv/bin/python run_test_sms.py 09171234567 "Your own message"

Uses SMS_MODE from backend/.env (cloud, local or mock). The text is saved in sms_messages, so the
migration 20261208000000_sms_gateway.sql must have been run. The admin screen does the same
(Settings > Test SMS) and so does POST /admin/sms/test.
"""

import sys
import time

import config  # noqa: F401  (loads backend/.env)
from services import sms, sms_texts

if len(sys.argv) < 2:
    sys.exit(__doc__)

phone = sys.argv[1]
text = sms.with_stop_line(sys.argv[2] if len(sys.argv) > 2 else sms_texts.text("en", "test"), "en")

print(f"Mode: {sms.settings().mode}")
print(f"Gateway: {sms.gateway_health()['detail']}")
row = sms.send_sms(phone, text, sms.TEST)
print(f"SMS {row['sms_id']}: {row['status']}" + (f" ({row['error']})" if row.get("error") else ""))

# Ask a few times how it is going (pending -> sent -> delivered).
for _ in range(6):
    if not row.get("gateway_message_id") or row["status"] in (sms.DELIVERED, sms.FAILED, sms.MOCKED):
        break
    time.sleep(5)
    row = sms.check_sms_status(row["gateway_message_id"]) or row
    print(f"State: {row['status']}")
