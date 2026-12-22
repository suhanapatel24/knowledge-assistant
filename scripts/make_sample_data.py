"""Writes the synthetic documents for the fictional shop "Lumen Bikes"."""
import json
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate

OUT = Path(__file__).resolve().parent.parent / "sample_data"

MARKDOWN = {
    "returns-v1.md": [
        ("Return window", "You may return an unused bike or accessory within 14 days of delivery."),
        ("Return shipping", "The customer pays return shipping for all returns."),
        ("Refund timing", "Refunds are paid within 10 business days after we receive the item."),
        ("Opened accessories", "Opened accessories cannot be returned."),
    ],
    "returns-v2.md": [
        ("Return window", "You may return an unused bike or accessory within 30 days of delivery."),
        ("Return shipping", "Return shipping is free for faulty items. For all other returns a fee of 25 dollars is deducted from the refund."),
        ("Refund timing", "Refunds are paid within 5 business days after we receive the item."),
        ("Opened accessories", "Opened accessories may be returned if they are complete and undamaged, except helmets and inner tubes."),
    ],
    "shipping.md": [
        ("Delivery times", "Standard delivery takes 3 to 6 business days. Express delivery takes 1 to 2 business days and costs 18 dollars."),
        ("Free delivery", "Standard delivery is free for orders over 75 dollars. Below that it costs 7 dollars."),
        ("Damaged parcels", "If a parcel arrives damaged, photograph the box and the item and report it within 48 hours of delivery."),
        ("Where we ship", "We ship to Canada and the United States. We do not ship to post office boxes."),
        ("Changing an address", "The delivery address can be changed until the order is marked as packed."),
    ],
    "account-security.md": [
        ("Passwords", "Passwords need at least 12 characters. We never ask for your password by email or phone."),
        ("Password reset", "A password reset link stays valid for 30 minutes and can be used once."),
        ("Two-step sign-in", "Two-step sign-in uses a code from an authenticator app. We do not send codes by text message."),
        ("Locked accounts", "After 5 failed sign-in attempts an account is locked for 15 minutes."),
    ],
    "ride-plus.md": [
        ("Price", "Ride Plus costs 9 dollars per month or 90 dollars per year."),
        ("Benefits", "Members get one free tune-up each year, free express delivery and 10 percent off accessories."),
        ("Cancelling", "You can cancel at any time. Access continues until the end of the paid period. Monthly fees are not refunded."),
        ("Annual refunds", "An annual plan cancelled within 14 days of purchase is refunded in full."),
    ],
    "error-codes.md": [
        ("Error E-14", "Code E-14 on the handlebar display means the motor is overheating. Stop, switch off and wait 20 minutes."),
        ("Error E-22", "Code E-22 means the speed sensor is not reading. Check that the wheel magnet is within 5 millimetres of the sensor."),
        ("Error E-31", "Code E-31 means a battery communication fault. Remove the battery, clean the contacts and reinsert it."),
    ],
    "refund-approvals.md": [
        ("Approval limits", "Support agents may approve refunds up to 100 dollars. Refunds from 100 to 500 dollars need a team lead. Above 500 dollars needs the finance manager."),
        ("Goodwill credit", "Agents may offer up to 20 dollars of store credit for late delivery without approval."),
        ("Fraud checks", "Three or more refund requests from one account in 30 days are sent for fraud review before payment."),
    ],
}

PDFS = {
    "warranty.pdf": [
        [("Frame warranty", "The frame is covered for 5 years against defects in materials and workmanship."),
         ("Motor and electronics", "The motor, display and wiring are covered for 2 years.")],
        [("What is not covered", "Warranty does not cover wear parts such as tyres, brake pads and chains, crash damage, or modifications to the motor."),
         ("Making a claim", "Send your order number, the frame serial number and photos to the support team.")],
    ],
    "battery-safety.pdf": [
        [("Charging", "Charge the battery indoors between 10 and 30 degrees Celsius, using only the supplied charger. A full charge takes about 5 hours."),
         ("Storage", "For storage longer than a month, keep the battery at about 60 percent charge.")],
        [("Damaged batteries", "Do not charge a swollen, cracked or wet battery. Move it away from anything flammable and contact support."),
         ("Battery warranty", "The battery is covered for 2 years or 500 charge cycles, whichever comes first.")],
    ],
}

# doc_id, file, title, version, current, audience
MANIFEST = [
    ("returns-2025", "returns-v1.md", "Returns policy", "2025", False, "public"),
    ("returns-2026", "returns-v2.md", "Returns policy", "2026", True, "public"),
    ("shipping", "shipping.md", "Shipping", "1", True, "public"),
    ("account-security", "account-security.md", "Account security", "1", True, "public"),
    ("ride-plus", "ride-plus.md", "Ride Plus membership", "1", True, "public"),
    ("error-codes", "error-codes.md", "Display error codes", "1", True, "public"),
    ("warranty", "warranty.pdf", "Warranty", "1", True, "public"),
    ("battery-safety", "battery-safety.pdf", "Battery safety", "1", True, "public"),
    ("refund-approvals", "refund-approvals.md", "Refund approval rules", "1", True, "staff"),
]


def main() -> None:
    OUT.mkdir(exist_ok=True)
    titles = {m[1]: f"{m[2]} ({m[3]})" for m in MANIFEST}
    for name, sections in MARKDOWN.items():
        body = "".join(f"\n## {head}\n\n{text}\n" for head, text in sections)
        (OUT / name).write_text(f"# {titles[name]}\n{body}", encoding="utf-8")
    styles = getSampleStyleSheet()
    for name, pages in PDFS.items():
        story = []
        for number, page in enumerate(pages):
            if number:
                story.append(PageBreak())
            for head, text in page:
                story += [Paragraph(head, styles["Heading2"]), Paragraph(text, styles["BodyText"])]
        SimpleDocTemplate(str(OUT / name), pagesize=A4, invariant=1).build(story)
    keys = ("doc_id", "file", "title", "version", "current", "audience")
    rows = ",\n".join("  " + json.dumps(dict(zip(keys, m))) for m in MANIFEST)
    (OUT / "manifest.json").write_text(f"[\n{rows}\n]\n", encoding="utf-8")


if __name__ == "__main__":
    main()
