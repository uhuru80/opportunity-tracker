"""
send_push.py — Sends Firebase Cloud Messaging (FCM) push notifications directly
from the OppTracker icon to all signed-in users who enabled alerts.
"""

import json
import os
from pathlib import Path

import firebase_admin
from firebase_admin import credentials, firestore, messaging

SUMMARY_FILE = Path("latest_scan_summary.json")
SERVICE_ACCOUNT_JSON = os.environ.get("FIREBASE_SERVICE_ACCOUNT", "").strip()
APP_URL = os.environ.get("APP_URL", "./").strip()


def main():
    if not SERVICE_ACCOUNT_JSON:
        print("Skipping push alerts: FIREBASE_SERVICE_ACCOUNT secret not set.")
        return

    if not SUMMARY_FILE.exists():
        print("No latest_scan_summary.json found.")
        return

    summary = json.loads(SUMMARY_FILE.read_text(encoding="utf-8"))
    new_ads = summary.get("newAdverts", [])
    closing_soon = summary.get("closingSoon", [])

    if not new_ads and not closing_soon:
        print("Nothing new or closing within 3 days — no push notification sent.")
        return

    title = f"OppTracker: {len(new_ads)} new, {len(closing_soon)} closing soon"
    if new_ads:
        first_title = new_ads[0].get("title", "New advert")
        body = f"Latest: {first_title}" if len(new_ads) == 1 else f"Latest: {first_title} (+{len(new_ads) - 1} more)"
    else:
        first_title = closing_soon[0].get("title", "Deadline soon")
        body = f"Closing soon: {first_title}"

    cred_dict = json.loads(SERVICE_ACCOUNT_JSON)
    cred = credentials.Certificate(cred_dict)
    if not firebase_admin._apps:
        firebase_admin.initialize_app(cred)

    db = firestore.client()
    tokens = []

    # Collect saved FCM push tokens from users/{uid}/data/fcm
    for doc in db.collection_group("data").stream():
        if doc.id == "fcm":
            data = doc.to_dict() or {}
            token = (data.get("token") or "").strip()
            if token:
                tokens.append(token)

    tokens = list(dict.fromkeys(tokens))
    if not tokens:
        print("No users have enabled push notifications yet.")
        return

    sent = 0
    failed = 0
    for token in tokens:
        msg = messaging.Message(
            notification=messaging.Notification(title=title, body=body),
            data={"url": APP_URL},
            token=token,
        )
        try:
            messaging.send(msg)
            sent += 1
        except Exception as exc:
            print(f"Push failed for token: {exc}")
            failed += 1

    print(f"Push alerts finished: {sent} sent, {failed} failed.")


if __name__ == "__main__":
    main()
