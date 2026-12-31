import json
import os
import smtplib
from email.message import EmailMessage
from pathlib import Path

SUMMARY_FILE = Path("latest_scan_summary.json")
ALERT_EMAIL = os.environ.get("ALERT_EMAIL", "").strip()
GMAIL_APP_PASSWORD = os.environ.get("GMAIL_APP_PASSWORD", "").strip()


def main():
    if not ALERT_EMAIL or not GMAIL_APP_PASSWORD:
        print("Skipping email alert: ALERT_EMAIL or GMAIL_APP_PASSWORD not set.")
        return
    if not SUMMARY_FILE.exists():
        print("No latest_scan_summary.json found.")
        return

    summary = json.loads(SUMMARY_FILE.read_text(encoding="utf-8"))
    new_ads = summary.get("newAdverts", [])
    closing_soon = summary.get("closingSoon", [])
    if not new_ads and not closing_soon:
        print("Nothing new or closing within 3 days — no email sent.")
        return

    lines = [f"OppTracker Daily Update ({summary.get('date', '')})", ""]
    if new_ads:
        lines.append(f"NEW ADVERTS FOUND ({len(new_ads)}):")
        for ad in new_ads:
            lines.append(f"- [{ad.get('source', 'Web')}] {ad['title']}")
            lines.append(f"  Deadline: {ad.get('deadline') or 'Check link'} | {ad['link']}")
        lines.append("")
    if closing_soon:
        lines.append(f"CLOSING WITHIN 3 DAYS ({len(closing_soon)}):")
        for ad in closing_soon:
            lines.append(f"- [{ad.get('source', 'Web')}] {ad['title']} ({ad.get('daysLeft', '?')} day(s) left)")
            lines.append(f"  Deadline: {ad.get('deadline', '')} | {ad['link']}")
        lines.append("")
    lines.append("Open OppTracker to review, check off, and apply!")

    msg = EmailMessage()
    msg["Subject"] = f"OppTracker: {len(new_ads)} new, {len(closing_soon)} closing soon"
    msg["From"] = ALERT_EMAIL
    msg["To"] = ALERT_EMAIL
    msg.set_content("\n".join(lines))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(ALERT_EMAIL, GMAIL_APP_PASSWORD)
        smtp.send_message(msg)
    print(f"Alert email sent to {ALERT_EMAIL}!")


if __name__ == "__main__":
    main()
