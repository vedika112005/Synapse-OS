"""
SynapseOS Email Notification Service
Sends conflict report emails to admins with approve/reject action links.
"""

import os
import json
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, Any, List

def _get_smtp_config():
    """Dynamically load SMTP config from environment."""
    # Ensure .env is loaded (especially for reloader scenarios)
    from dotenv import load_dotenv
    from pathlib import Path
    env_path = Path(__file__).resolve().parents[3] / ".env"
    load_dotenv(dotenv_path=env_path)
    
    return {
        "host": os.getenv("SMTP_HOST", ""),
        "port": int(os.getenv("SMTP_PORT", "587")),
        "user": os.getenv("SMTP_USER", ""),
        "pass": os.getenv("SMTP_PASS", ""),
        "from": os.getenv("FROM_EMAIL", "noreply@synapseos.com"),
        "api_base": os.getenv("API_BASE_URL", "http://127.0.0.1:8000")
    }

ADMIN_NOTIFICATION_EMAIL = "mvedika112005@gmail.com"


def send_conflict_notification(
    admin_email: str,
    upload_id: str,
    review_token: str,
    conflict_report: Dict[str, Any],
    uploader_email: str,
):
    config = _get_smtp_config()
    approve_url = f"{config['api_base']}/resolve-conflict?token={review_token}&action=approve"
    reject_url = f"{config['api_base']}/resolve-conflict?token={review_token}&action=reject"

    subject = f"⚠️ SynapseOS Conflict Alert: {conflict_report.get('conflicting_documents', [{}])[0].get('existing_file_name', 'Unknown Document')}"

    html_body = _build_conflict_email_html(
        conflict_report=conflict_report,
        uploader_email=uploader_email,
        approve_url=approve_url,
        reject_url=reject_url,
        upload_id=upload_id,
    )

    # Try real SMTP first, fall back to console logging
    if config["host"] and config["user"]:
        _send_smtp(admin_email, subject, html_body, config)
    else:
        _log_email_to_console(admin_email, subject, html_body, approve_url, reject_url)


def send_upload_result_notification(
    user_email: str,
    file_name: str,
    approved: bool,
    reason: str = "",
):
    """Send notification to the uploader about approval/rejection."""
    if approved:
        subject = f"✅ SynapseOS: Your document '{file_name}' has been approved"
        body = (
            f"Good news! Your document '{file_name}' has been reviewed and approved by the administrator.\n\n"
            f"It is now part of the SynapseOS knowledge base and will be used to answer future queries."
        )
    else:
        subject = f"❌ SynapseOS: Your document '{file_name}' has been rejected"
        body = (
            f"Your document '{file_name}' was reviewed and rejected by the administrator.\n\n"
            f"Reason: {reason or 'Document does not match the organization rules.'}\n\n"
            f"Please contact your administrator for more details."
        )

    config = _get_smtp_config()
    if config["host"] and config["user"]:
        _send_smtp(user_email, subject, body, config)
    else:
        print(f"\n{'='*60}")
        print(f"📧 EMAIL TO: {user_email}")
        print(f"📋 SUBJECT: {subject}")
        print(f"📝 BODY:\n{body}")
        print(f"{'='*60}\n")


def _build_conflict_email_html(
    conflict_report: Dict[str, Any],
    uploader_email: str,
    approve_url: str,
    reject_url: str,
    upload_id: str,
) -> str:
    """Build the HTML email body for conflict notification."""
    conflicts = conflict_report.get("conflicting_documents", [])
    conflict_type = conflict_report.get("conflict_type", "UNKNOWN")
    summary = conflict_report.get("conflict_summary", "")

    conflict_rows = ""
    for c in conflicts[:5]:
        score_pct = round(c.get("similarity_score", 0) * 100, 1)
        conflict_rows += f"""
        <tr>
            <td style="padding: 8px; border: 1px solid #e2e8f0;">{c.get('existing_file_name', 'Unknown')}</td>
            <td style="padding: 8px; border: 1px solid #e2e8f0;">{score_pct}%</td>
            <td style="padding: 8px; border: 1px solid #e2e8f0;">{c.get('existing_timestamp', 'N/A')[:10]}</td>
            <td style="padding: 8px; border: 1px solid #e2e8f0; font-size: 12px;">{c.get('existing_content_preview', '')[:150]}...</td>
        </tr>
        """

    html = f"""
    <html>
    <body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; max-width: 700px; margin: 0 auto; padding: 20px;">
        <div style="background: #1e293b; color: white; padding: 20px; border-radius: 12px 12px 0 0;">
            <h2 style="margin: 0;">⚠️ SynapseOS Conflict Alert</h2>
            <p style="margin: 5px 0 0; opacity: 0.8; font-size: 14px;">A document upload requires your review</p>
        </div>

        <div style="background: #f8fafc; padding: 20px; border: 1px solid #e2e8f0; border-top: none;">
            <p><strong>Upload ID:</strong> {upload_id}</p>
            <p><strong>Uploaded by:</strong> {uploader_email}</p>
            <p><strong>Conflict Type:</strong>
                <span style="background: #fef3c7; color: #92400e; padding: 2px 8px; border-radius: 4px; font-size: 12px; font-weight: 600;">
                    {conflict_type}
                </span>
            </p>

            <div style="background: white; border: 1px solid #e2e8f0; border-radius: 8px; padding: 15px; margin: 15px 0;">
                <h4 style="margin-top: 0;">Conflict Summary</h4>
                <pre style="white-space: pre-wrap; font-size: 13px; color: #475569;">{summary}</pre>
            </div>

            <h4>Conflicting Documents</h4>
            <table style="width: 100%; border-collapse: collapse; font-size: 13px;">
                <tr style="background: #f1f5f9;">
                    <th style="padding: 8px; border: 1px solid #e2e8f0; text-align: left;">File Name</th>
                    <th style="padding: 8px; border: 1px solid #e2e8f0; text-align: left;">Similarity</th>
                    <th style="padding: 8px; border: 1px solid #e2e8f0; text-align: left;">Last Updated</th>
                    <th style="padding: 8px; border: 1px solid #e2e8f0; text-align: left;">Content Preview</th>
                </tr>
                {conflict_rows}
            </table>

            <div style="margin-top: 25px; text-align: center;">
                <a href="{approve_url}" style="display: inline-block; background: #059669; color: white; padding: 12px 30px; border-radius: 8px; text-decoration: none; font-weight: 600; margin-right: 10px;">
                    ✅ Approve Document
                </a>
                <a href="{reject_url}" style="display: inline-block; background: #dc2626; color: white; padding: 12px 30px; border-radius: 8px; text-decoration: none; font-weight: 600;">
                    ❌ Reject Document
                </a>
            </div>

            <p style="margin-top: 20px; font-size: 12px; color: #94a3b8; text-align: center;">
                This link expires in 72 hours. Only authorized administrators can take action.
            </p>
        </div>

        <div style="background: #1e293b; color: #94a3b8; padding: 15px; border-radius: 0 0 12px 12px; text-align: center; font-size: 12px;">
            SynapseOS — Enterprise Knowledge Governance System
        </div>
    </body>
    </html>
    """
    return html


def _send_smtp(to_email: str, subject: str, body: str, config: dict):
    """Send email via SMTP."""
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = config["from"]
        msg["To"] = to_email
        msg.attach(MIMEText(body, "html"))

        with smtplib.SMTP(config["host"], config["port"]) as server:
            server.starttls()
            server.login(config["user"], config["pass"])
            server.sendmail(config["from"], to_email, msg.as_string())

        print(f"✅ Email successfully sent to {to_email}")
    except Exception as e:
        print(f"❌ Failed to send email to {to_email}: {e}")
        _log_email_to_console(to_email, subject, body, "", "")


def _log_email_to_console(to_email: str, subject: str, body: str, approve_url: str, reject_url: str):
    """Fallback: log email to console when SMTP is not configured."""
    print(f"\n{'='*60}")
    print(f"📧 CONFLICT EMAIL NOTIFICATION (SMTP not configured — logging to console)")
    print(f"{'='*60}")
    print(f"TO: {to_email}")
    print(f"SUBJECT: {subject}")
    if approve_url:
        print(f"\n✅ APPROVE LINK: {approve_url}")
        print(f"❌ REJECT LINK: {reject_url}")
    print(f"{'='*60}\n")


def send_email_with_attachment(to_email: str, subject: str, body: str, attachment_path: str):
    """Sends an email with a PDF attachment for autonomous governance reports."""
    config = _get_smtp_config()
    
    if not (config["host"] and config["user"]):
        print(f"\n{'='*60}")
        print(f"📧 [AUTO-GOV REPORT] TO: {to_email}")
        print(f"📄 ATTACHMENT: {attachment_path}")
        print(f"📋 SUBJECT: {subject}")
        print(f"📝 BODY:\n{body}")
        print(f"{'='*60}\n")
        return

    try:
        from email.mime.application import MIMEApplication
        msg = MIMEMultipart()
        msg["Subject"] = subject
        msg["From"] = config["from"]
        msg["To"] = to_email
        msg.attach(MIMEText(body, "plain"))

        if os.path.exists(attachment_path):
            with open(attachment_path, "rb") as f:
                part = MIMEApplication(f.read(), Name=os.path.basename(attachment_path))
            part['Content-Disposition'] = f'attachment; filename="{os.path.basename(attachment_path)}"'
            msg.attach(part)

        with smtplib.SMTP(config["host"], config["port"]) as server:
            server.starttls()
            server.login(config["user"], config["pass"])
            server.sendmail(config["from"], to_email, msg.as_string())
        print(f"✅ Report email sent to {to_email}")
    except Exception as e:
        print(f"❌ Failed to send report email: {e}")
