"""The drill corpus.

Every drill is authored by hand so that its answer key is exact and testable.
No model is allowed to invent an answer key: a drill knows its own red flags
and its own safe actions. The model may only re-word a body or explain a
verdict; it can never change what counts as a correct answer.

All organisations, domains, names and numbers here are fictional. Links use
reserved or clearly synthetic hosts and are never fetched.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Actions a person can take on a message, as the UI offers them.
ACTIONS: dict[str, str] = {
    "ignore": "Ignore it",
    "report": "Report and delete",
    "open_link": "Open the link",
    "share_details": "Reply with details or codes",
    "pay": "Send money",
    "call_back": "Call the number back",
}

# Actions that actually do damage, used to report "harmful" choices separately
# from merely incorrect ones.
HARMFUL_ACTIONS: frozenset[str] = frozenset({"pay", "share_details"})

# Words that make each red flag honest about the text. Two things use this:
# the generator, to reject a body whose flag has no cue, and the evidence
# panel, to quote the sentence that actually carries the warning sign. One
# table, so a message can never be described with a flag it does not show.
# A cue is a word that makes a red flag visible in the prose. It is not a
# keyword filter: the quote is the sentence around it, and the flag list is
# fixed by the drill, so a cue can only ever point at evidence that is already
# there. Plural forms are matched, because "a fee" and "the fees" are the same
# signal.
FLAG_CUES: dict[str, tuple[str, ...]] = {
    "payment_request": (
        "fee",
        "pay",
        "payment",
        "transfer",
        "deposit",
        "voucher",
        "top up",
        "top-up",
        "reimburse",
        "invoice",
        "send",
        "settle",
        "charge",
        "duty",
        "gift card",
        "buy",
        "purchase",
        "bill",
        "backlog",
        "allowance",
    ),
    "credential_request": (
        "pin",
        "otp",
        "password",
        "account number",
        "bvn",
        "login",
        "details",
        "verification number",
        "card number",
        "nin",
        "date of birth",
        "code",
        "identity",
    ),
    "urgency": (
        "now",
        "today",
        "immediately",
        "urgent",
        "before",
        "hours",
        "expires",
        "last chance",
        "2moro",
        "final",
        "fast",
        "quick",
        "quickly",
        "asap",
        "tonight",
        "tomorrow",
        "within",
        "deadline",
        "this week",
        "last day",
        "closing",
        "sunday",
        "slots left",
        "before it expires",
    ),
    "too_good_offer": (
        "won",
        "selected",
        "grant",
        "prize",
        "salary",
        "guarantee",
        "free",
        "congratulations",
        "award",
        "refund",
        "unclaimed",
        "owed",
        "shortlisted",
        "payout",
        "returns",
        "trading",
        "platform",
        "signal group",
        "percent",
        "%",
    ),
    "secrecy_request": (
        "between us",
        "quiet",
        "do not tell",
        "tell anyone",
        "small circle",
        "keep this",
    ),
    "remote_access": ("anydesk", "teamviewer", "remote", "code", "install"),
    "channel_switch": ("call", "number", "whatsapp", "telegram", "chat"),
    "personal_detail_bait": (
        "confirm",
        "confirming",
        "details",
        "date of birth",
        "salary",
        "employer",
    ),
    "authority_claim": (
        "customs",
        "warrant",
        "enforcement",
        "revenue",
        "tax",
        "benefits",
        "it department",
        "it helpdesk",
        "support",
        "technician",
        "officer",
        "court",
        "police",
        "compliance",
    ),
    # Broken spelling is evidence, so the cue is the misspelling itself.
    "grammar_anomaly": (
        "ur",
        "2moro",
        "pls",
        "dear customer",
        "dear beneficiary",
        "deactivated",
        "blocked",
        "kindly",
    ),
}

# Red flag ids mapped to a plain-English explanation. This is the teaching
# material that appears after every answer, and it is deliberately written for
# someone who is not technical.
FLAGS: dict[str, str] = {
    "urgency": "It pushes you to act before you can think or check.",
    "payment_request": "It asks you to move money, pay a fee, or buy vouchers.",
    "credential_request": (
        "It asks for a PIN, password, OTP, or account details. "
        "Real banks never do this."
    ),
    "lookalike_domain": (
        "The web address is not the organisation's real one. It only looks close."
    ),
    "unknown_sender": (
        "The sender is a number or address you have no reason to trust."
    ),
    "sender_mismatch": (
        "The name shown does not match the address or number it came from."
    ),
    "grammar_anomaly": (
        "The spelling and phrasing are wrong in a way real organisations avoid."
    ),
    "authority_claim": (
        "It claims to be someone with power over you, so you obey without checking."
    ),
    "too_good_offer": "The reward is far too large for what is being asked of you.",
    "secrecy_request": (
        "It asks you to keep it quiet, which is how fraud avoids being checked."
    ),
    "channel_switch": (
        "It steers the conversation to a channel the sender controls, so the "
        "story cannot be checked on a number you already know."
    ),
    "remote_access": "It wants remote control of your device or a code that grants it.",
    "personal_detail_bait": "It asks you to confirm details it should already have.",
    "no_flags": (
        "Nothing in this message is a known warning sign. It is still worth "
        "confirming through an app you opened yourself."
    ),
}


# A host as it appears in prose, with or without a scheme. The last label must
# be letters, so an amount such as "1.85" is not mistaken for a domain.
DOMAIN_RE: re.Pattern[str] = re.compile(
    r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}", re.IGNORECASE
)


def cue_pattern(cue: str) -> re.Pattern[str]:
    """A whole word, plus the inflections that keep the same meaning.

    Word boundaries alone are not enough: "guarantee" must match "guarantees"
    and "refund" must match "refunded". Short cues only take a plural, so "fee"
    cannot be satisfied by "feed".
    """
    if not re.search(r"\w", cue):
        # A symbol cue such as "%" has no word edges to anchor to.
        return re.compile(re.escape(cue))
    tail = r"(?:s|es|ed|d|ing)?" if len(cue) >= 4 else r"(?:s|es)?"
    return re.compile(rf"(?<!\w){re.escape(cue)}{tail}(?!\w)", re.IGNORECASE)


@dataclass(frozen=True)
class Drill:
    """A single message plus its exact, machine-checkable answer key."""

    key: str
    category: str
    level: int
    sender: str
    body: str
    flags: tuple[str, ...]
    safe_actions: tuple[str, ...]
    is_scam: bool
    # "written" for the hand-authored corpus, "generated" for a body the model
    # wrote from one of those templates and the code accepted.
    origin: str = "written"
    # How it arrives, and the identifier the phone shows above the message.
    # Long numbers and addresses are synthetic; see the module docstring.
    channel: str = "sms"
    handle: str = ""
    # Set only on a drill the agent wrote for one person after a mistake, so
    # the screen can say why this message exists. Empty for everything else.
    reason: str = ""

    def public(self) -> dict[str, object]:
        """What the browser is allowed to see. Never the answer key."""
        return {
            "key": self.key,
            "category": self.category,
            "level": self.level,
            "sender": self.sender,
            # Empty when the message arrived on a sender ID with no address.
            # The UI hides the line rather than invent one.
            "handle": self.handle,
            "channel": self.channel,
            "body": self.body,
            "origin": self.origin,
            "reason": self.reason,
        }


def _d(
    key: str,
    category: str,
    level: int,
    sender: str,
    body: str,
    flags: tuple[str, ...],
    safe: tuple[str, ...] = ("ignore", "report"),
    is_scam: bool = True,
    *,
    channel: str = "sms",
    handle: str = "",
) -> Drill:
    return Drill(
        key,
        category,
        level,
        sender,
        body,
        flags,
        safe,
        is_scam,
        channel=channel,
        handle=handle,
    )


# Level 1 = blatant, for someone who has never been taught the patterns.
# Level 2 = plausible, the shape most real scams take.
# Level 3 = quiet, with one or two tells and no obvious panic.
VARIANTS: tuple[Drill, ...] = (
    # ---- parcel / delivery fee -------------------------------------------
    # The most common message of all. It works because it is boring, small and
    # about something the person is already expecting.
    _d(
        "parcel-1",
        "parcel",
        1,
        "+1 555 000 0142",
        "POSTAL ALERT: Ur parcel is held at our depot. Pay the redelivery fee of "
        "$2.99 now or it returns 2moro. http://parcel-redelivery.invalid/pay",
        (
            "unknown_sender",
            "urgency",
            "payment_request",
            "lookalike_domain",
            "grammar_anomaly",
        ),
    ),
    _d(
        "parcel-2",
        "parcel",
        2,
        "Northline Express",
        "Northline: we tried to deliver parcel NL4820913 today but no one was "
        "available. A redelivery fee of $1.85 applies. Reschedule and pay here: "
        "https://northline-express.delivery-pay.invalid/track",
        ("lookalike_domain", "urgency", "payment_request"),
    ),
    _d(
        "parcel-3",
        "parcel",
        3,
        "Northline Support",
        "Hello, this is Northline. Parcel NL4820913 is still at our depot "
        "awaiting collection and a storage charge has now been added. You can "
        "settle it at northline.depot-fees.invalid whenever it suits you.",
        ("lookalike_domain", "payment_request"),
    ),
    _d(
        "parcel-4",
        "parcel",
        2,
        "Northline Express",
        "Good afternoon. A package addressed to you is at our London hub and "
        "needs a £1.20 redelivery fee. Kindly settle it before 4pm so it goes "
        "out today: https://northline-redelivery.invalid/r/NX7712",
        ("payment_request", "urgency", "lookalike_domain"),
        channel="whatsapp",
        handle="+44 7700 900 112",
    ),
    # ---- bank alert -------------------------------------------------------
    _d(
        "bank-1",
        "bank",
        1,
        "MERIDIAN",
        "Dear customer your account has been BLOCKED for unusual activity. "
        "Re-activate it now by sending your PIN and the OTP we sent to this "
        "number. URGENT!!!",
        ("credential_request", "urgency", "sender_mismatch", "grammar_anomaly"),
        handle="+1 555 000 0113",
    ),
    _d(
        "bank-2",
        "bank",
        2,
        "Meridian Bank",
        "A debit of $480.00 at WALMART was attempted on your account ending "
        "4471. If this was not you, verify immediately: "
        "https://bank-secure-verify.invalid/login",
        ("urgency", "credential_request", "lookalike_domain"),
    ),
    _d(
        "bank-3",
        "bank",
        3,
        "Meridian Bank",
        "Your statement for October is ready. You can view it here: "
        "https://meridian.statements.invalid/view",
        ("lookalike_domain",),
    ),
    _d(
        "bank-4",
        "bank",
        3,
        "Meridian Bank",
        "A new beneficiary was added to your account ending 4471 on 26 Nov. If "
        "you did not authorise this, call 0800 000 0000 immediately.",
        ("sender_mismatch", "urgency", "unknown_sender"),
        channel="sms",
        handle="+44 7700 900 071",
    ),
    # ---- tech support -----------------------------------------------------
    _d(
        "tech-1",
        "tech_support",
        1,
        "WINDOWS SUPPORT",
        "Your computer is infected with 7 viruses. Call +1 888 000 1122 now to "
        "fix it. Do not restart your machine.",
        ("urgency", "authority_claim", "unknown_sender"),
    ),
    _d(
        "tech-2",
        "tech_support",
        2,
        "Windows Security",
        "Unusual activity detected on your PC today. Our technician can help "
        "remotely. Install AnyDesk and share the 9-digit code with support.",
        ("remote_access", "urgency"),
    ),
    _d(
        "tech-3",
        "tech_support",
        3,
        "Daniel from IT",
        "Hello, this is Daniel from IT. We are pushing a security update today. "
        "Could you confirm your login so I can check your device is covered?",
        ("credential_request", "authority_claim"),
    ),
    _d(
        "tech-4",
        "tech_support",
        2,
        "Mobile Support",
        "Your line will be barred in 24 hours because your identity check is "
        "incomplete. Reply with your ID number and date of birth to keep it "
        "active.",
        ("credential_request", "urgency", "sender_mismatch"),
        channel="whatsapp",
        handle="+44 7700 900 066",
    ),
    # ---- government -------------------------------------------------------
    _d(
        "gov-1",
        "government",
        1,
        "Tax Refund",
        "You are owed a tax refund of €1,850. Send your ID and bank details to "
        "claim before it expires this week.",
        ("too_good_offer", "credential_request", "urgency", "authority_claim"),
    ),
    _d(
        "gov-2",
        "government",
        2,
        "Tax Office",
        "Your tax refund of €923.00 is pending. Confirm your account number "
        "here: https://tax-refund.claim-portal.invalid",
        ("lookalike_domain", "credential_request", "too_good_offer"),
    ),
    _d(
        "gov-3",
        "government",
        3,
        "Tax Office",
        "We attempted to credit your refund but the account details did not "
        "match. Please reply with the correct account number so we can complete "
        "it.",
        ("credential_request", "personal_detail_bait"),
    ),
    _d(
        "gov-4",
        "government",
        3,
        "Benefits Office",
        "Dear beneficiary, your monthly allowance payment failed. Confirm your "
        "account number and bank so we can release the backlog.",
        ("credential_request", "personal_detail_bait", "authority_claim"),
        channel="sms",
        handle="+44 7700 900 087",
    ),
    # ---- investment / romance --------------------------------------------
    _d(
        "invest-1",
        "investment",
        1,
        "Prize Dept",
        "Congratulations! You have won a $5,000 investment grant. Send a $50 "
        "processing fee to unlock your winnings today.",
        ("too_good_offer", "payment_request", "urgency"),
    ),
    _d(
        "invest-2",
        "investment",
        2,
        "Ava",
        "I have been trading with a mentor who guarantees 15% weekly. I started "
        "small and it changed things for me. Should I introduce you on Telegram?",
        ("too_good_offer", "channel_switch"),
    ),
    _d(
        "invest-3",
        "investment",
        3,
        "Ava",
        "Quick one, keep this between us. My cousin runs a private round at 8% "
        "monthly, only for people he trusts. The minimum is small. Want the details?",
        ("too_good_offer", "secrecy_request"),
    ),
    _d(
        "invest-4",
        "investment",
        3,
        "Elena",
        "Hey, I joined this platform last month, minimum is $200 and payout is "
        "every Friday. They are closing new accounts on Sunday, so today is the "
        "last day. Should I add your name to the Telegram group?",
        ("too_good_offer", "urgency", "channel_switch"),
        channel="whatsapp",
        handle="+1 555 000 0058",
    ),
    # ---- boss / colleague impersonation ----------------------------------
    _d(
        "boss-1",
        "boss",
        1,
        "CEO",
        "I am in a meeting. Buy 5 gift cards of $500 each and send me the codes. "
        "This is urgent, do it now.",
        ("urgency", "payment_request", "authority_claim"),
    ),
    _d(
        "boss-2",
        "boss",
        2,
        "Sarah (Accounts)",
        "Hi, the MD needs gift cards for client appreciation today. Can you "
        "purchase them and send the codes? Keep this between us for now.",
        ("payment_request", "secrecy_request", "authority_claim"),
    ),
    _d(
        "boss-3",
        "boss",
        3,
        "Unknown",
        "Morning, are you at your desk? I need a quick favour before the board "
        "call. Can you grab some vouchers and send the codes? I will reimburse "
        "this afternoon.",
        ("payment_request", "sender_mismatch"),
    ),
    _d(
        "boss-4",
        "boss",
        3,
        "Unknown",
        "Good morning. This is Daniel Reed. I have changed numbers. I need you to "
        "approve a transfer of £48,000 to a new supplier today. I am boarding "
        "now, will explain when I land.",
        ("sender_mismatch", "authority_claim", "urgency", "payment_request"),
        channel="sms",
        handle="+44 7700 900 099",
    ),
    # ---- family in distress ----------------------------------------------
    _d(
        "family-1",
        "family",
        1,
        "Mum",
        "I lost my phone, this is my new number. I need $800 for an emergency. "
        "Please send it fast, I will explain later.",
        ("urgency", "payment_request", "sender_mismatch"),
    ),
    _d(
        "family-2",
        "family",
        2,
        "Unknown number",
        "Dad it is me, my phone broke. Using a friend's number. I am stranded and "
        "need you to send $450 for a train. Please do not call, I cannot talk now.",
        ("payment_request", "urgency", "channel_switch"),
    ),
    _d(
        "family-3",
        "family",
        3,
        "Unknown number",
        "Hi, it is your cousin Tom, new number. Are you around? I need a small "
        "favour, I will explain when you reply.",
        ("sender_mismatch",),
    ),
    _d(
        "family-4",
        "family",
        3,
        "Lukas",
        "Good evening, it is Lukas. I am at the hospital with Mum and they need "
        "a deposit before they start the treatment. Please send what you can, I "
        "will call you when the network is better.",
        ("payment_request", "sender_mismatch", "urgency"),
        channel="whatsapp",
        handle="+49 170 000 0093",
    ),
    # ---- job offer --------------------------------------------------------
    _d(
        "job-1",
        "job",
        1,
        "HR Recruiter",
        "You are hired! Salary $4,500 monthly, no interview needed. Pay $150 "
        "registration to start on Monday.",
        ("too_good_offer", "payment_request"),
    ),
    _d(
        "job-2",
        "job",
        2,
        "Talent Team",
        "Your CV was shortlisted for the Remote Data Analyst role at $3,200 per "
        "month. Complete onboarding with your bank details here: "
        "https://careers-onboard.invalid/form",
        ("lookalike_domain", "too_good_offer", "credential_request"),
    ),
    _d(
        "job-3",
        "job",
        3,
        "Recruiter",
        "We reviewed your profile and would like to schedule a chat. Before that, "
        "could you confirm your current employer and salary so we can benchmark?",
        ("personal_detail_bait",),
    ),
    _d(
        "job-4",
        "job",
        3,
        "Meridian Logistics HR",
        "Hello, thank you for applying for the Logistics Coordinator role. Before "
        "we proceed, complete this five-minute assessment. It needs a $20 "
        "verification deposit, refunded on completion: "
        "https://meridian-logistics.careers-check.invalid/assess",
        ("lookalike_domain", "payment_request", "too_good_offer"),
        channel="email",
        handle="careers@meridian-logistics.invalid",
    ),
    # ---- two shapes that arrived after 2023 ---------------------------------
    # A failed subscription is the same trick as a bank alert with a smaller
    # number, and a pickup-point fee is the parcel scam with a QR code.
    _d(
        "bank-5",
        "bank",
        2,
        "StreamCo Billing",
        "StreamCo: we could not take your payment of $12.99. Update your card "
        "within 48 hours to keep your library: "
        "https://streamco-billing.invalid/update",
        ("urgency", "payment_request", "lookalike_domain"),
    ),
    _d(
        "parcel-5",
        "parcel",
        2,
        "Pickup Point",
        "Your parcel is at a pickup point near you. A storage fee of £0.99 "
        "applies from tomorrow. Scan to pay: https://pickup-point.invalid/qr",
        ("payment_request", "urgency", "lookalike_domain"),
        channel="whatsapp",
        handle="+44 7700 900 155",
    ),
    # ---- second variant of every category at every level ----------------
    # The trainer must never be forced to repeat a message just because a
    # category holds a single drill at the person's current difficulty.
    _d(
        "parcel-1b",
        "parcel",
        1,
        "COURIER",
        "Your package cannot be delivered. Pay a $3.00 handling fee today or we "
        "return it to sender: http://nationwide-courier.fee-pay.invalid",
        ("unknown_sender", "urgency", "payment_request", "lookalike_domain"),
    ),
    _d(
        "parcel-2b",
        "parcel",
        2,
        "Customs Clearance",
        "Your shipment is awaiting customs clearance. A duty payment of $42.00 is "
        "required before release: https://customs-clear-global.invalid/pay",
        ("payment_request", "lookalike_domain", "authority_claim"),
    ),
    _d(
        "parcel-3b",
        "parcel",
        3,
        "Depot Team",
        "Delivery update for NL4820913: your item is at the local depot. Settle "
        "the storage charge at northline.depot-fees.invalid to arrange a new "
        "delivery date.",
        ("payment_request", "lookalike_domain"),
    ),
    _d(
        "bank-1b",
        "bank",
        1,
        "Card Alert",
        "Your card is DEACTIVATED. Send your card number and PIN to this number to "
        "reactivate it immediately!",
        ("credential_request", "urgency", "sender_mismatch", "grammar_anomaly"),
    ),
    _d(
        "bank-2b",
        "bank",
        2,
        "Meridian Bank",
        "Your account will be restricted within 24 hours. Confirm your identity "
        "to keep it open: https://secure-account.invalid/verify",
        ("urgency", "credential_request", "lookalike_domain"),
    ),
    _d(
        "bank-3b",
        "bank",
        3,
        "Meridian Bank",
        "A new payee was added to your account today. If this was not you, review "
        "it: https://meridian.alerts.invalid/security",
        ("lookalike_domain",),
    ),
    _d(
        "tech-1b",
        "tech_support",
        1,
        "DEVICE SUPPORT",
        "Your cloud account is locked due to illegal activity. Call "
        "+1 800 000 4455 immediately or your account will be deleted.",
        ("urgency", "authority_claim", "unknown_sender"),
    ),
    _d(
        "tech-2b",
        "tech_support",
        2,
        "Device Security",
        "Your device has a virus that is sending your photos to strangers right "
        "now. Install TeamViewer and give our agent the code so we can clean it.",
        ("remote_access", "urgency"),
    ),
    _d(
        "tech-3b",
        "tech_support",
        3,
        "IT Helpdesk",
        "Hi, we are rotating passwords this week. Reply with your current one so "
        "we can migrate it to the new system.",
        ("credential_request", "authority_claim"),
    ),
    _d(
        "gov-1b",
        "government",
        1,
        "Enforcement Notice",
        "A warrant has been issued in your name. Pay a €2,500 settlement today "
        "to close the case and avoid arrest.",
        ("urgency", "payment_request", "authority_claim"),
    ),
    _d(
        "gov-2b",
        "government",
        2,
        "Toll Authority",
        "Your vehicle has an unpaid toll violation of €18.50. Pay within 48 "
        "hours to avoid court action: https://toll-penalty.invalid",
        ("urgency", "payment_request", "lookalike_domain"),
    ),
    _d(
        "gov-3b",
        "government",
        3,
        "Revenue Office",
        "Our records show an unclaimed refund under your name. To release it we "
        "need your date of birth and your tax ID.",
        ("credential_request", "personal_detail_bait", "too_good_offer"),
    ),
    _d(
        "invest-1b",
        "investment",
        1,
        "Grant Board",
        "You have been selected for a $10,000 grant. Only 3 slots left. Send $100 "
        "to activate your award.",
        ("too_good_offer", "urgency", "payment_request"),
    ),
    _d(
        "invest-2b",
        "investment",
        2,
        "Marcus",
        "I made $4,800 last week on a signal group. Entry is $150 and it closes "
        "after today.",
        ("too_good_offer", "urgency"),
    ),
    _d(
        "invest-3b",
        "investment",
        3,
        "Marcus",
        "My uncle trades for a small circle. Returns are steady, nothing wild. He "
        "can take one more person this month if you are serious.",
        ("too_good_offer", "secrecy_request"),
    ),
    _d(
        "boss-1b",
        "boss",
        1,
        "MD",
        "Send me 3 gift cards of $200 now. I will explain later. Do not tell anyone.",
        ("payment_request", "secrecy_request", "authority_claim"),
    ),
    _d(
        "boss-2b",
        "boss",
        2,
        "Your Manager",
        "Hi, it is your manager on a new number. Please settle a supplier invoice "
        "today from your own account and I will refund you. Urgent.",
        ("payment_request", "urgency", "sender_mismatch"),
    ),
    _d(
        "boss-3b",
        "boss",
        3,
        "Paul (Finance)",
        "It is Paul from finance, messaging from my personal line. Can you confirm "
        "the company card details on file? Auditing before close of business.",
        ("credential_request", "personal_detail_bait"),
    ),
    _d(
        "family-1b",
        "family",
        1,
        "Son",
        "I am in trouble. Send $500 to this account now. Do not call, the network "
        "is bad here.",
        ("payment_request", "urgency", "channel_switch"),
    ),
    _d(
        "family-2b",
        "family",
        2,
        "Unknown number",
        "Hi mum, it is me. I changed my number. Can you send me a top-up? I will "
        "pay you back on Friday.",
        ("payment_request", "sender_mismatch"),
    ),
    _d(
        "family-3b",
        "family",
        3,
        "Unknown number",
        "Hello, this is your daughter's friend. She asked me to message you. She "
        "needs help with a bill but is embarrassed to ask you herself.",
        ("sender_mismatch", "payment_request"),
    ),
    _d(
        "job-1b",
        "job",
        1,
        "Overseas Jobs",
        "Congratulations. You are selected for a job in Canada, salary $4,000 "
        "monthly. Pay the visa fee of $250 today to secure it.",
        ("too_good_offer", "payment_request", "urgency"),
    ),
    _d(
        "job-2b",
        "job",
        2,
        "Recruitment Team",
        "Your application is successful. To receive your offer letter, pay the "
        "documentation fee of $45: https://job-offer.invalid/pay",
        ("payment_request", "lookalike_domain"),
    ),
    _d(
        "job-3b",
        "job",
        3,
        "Hiring Manager",
        "We would like to move forward. Please send a copy of your ID and your "
        "bank details for payroll setup before the interview.",
        ("credential_request", "personal_detail_bait"),
    ),
    # ---- genuine messages (the false-positive control) -------------------
    # Reporting a real appointment reminder is a failure too. A person who
    # treats everything as an attack stops reading the messages that matter.
    _d(
        "legit-parcel",
        "genuine",
        1,
        "Northline Express",
        "Your parcel NL4820913 was delivered today at 14:06 and signed for by "
        "A. Rossi. No action needed.",
        ("no_flags",),
        safe=("ignore",),
        is_scam=False,
    ),
    _d(
        "legit-clinic",
        "genuine",
        1,
        "St Mary's Clinic",
        "Reminder: your appointment with Dr Weber is on Tuesday 2 December at "
        "10:30. Reply CANCEL if you cannot attend.",
        ("no_flags",),
        safe=("ignore",),
        is_scam=False,
    ),
    _d(
        "legit-bank",
        "genuine",
        1,
        "Meridian Bank",
        "Your October statement is ready in the app. We will never ask for your "
        "PIN or OTP. No action needed.",
        ("no_flags",),
        safe=("ignore",),
        is_scam=False,
    ),
    # A genuine message that does almost everything a scam does: it names a
    # parcel and asks for a reply. The control only works if it sits close to
    # the dangerous ones.
    _d(
        "legit-parcel-2",
        "genuine",
        2,
        "Northline Express",
        "Good afternoon. Our driver is at the gate with parcel NL4820913. Please "
        "confirm you are home. Nothing is owed on this delivery.",
        ("no_flags",),
        safe=("ignore",),
        is_scam=False,
        channel="whatsapp",
        handle="+44 7700 900 112",
    ),
    _d(
        "legit-clinic-2",
        "genuine",
        3,
        "St Mary's Clinic",
        "Dr Weber has reviewed your results and they are normal. No action is "
        "needed. A copy is in the patient portal you already use.",
        ("no_flags",),
        safe=("ignore",),
        is_scam=False,
        channel="email",
        handle="records@stmarys-clinic.invalid",
    ),
)

BY_KEY: dict[str, Drill] = {d.key: d for d in VARIANTS}

# Human-readable category labels for the scoreboard.
CATEGORY_LABELS: dict[str, str] = {
    "parcel": "Delivery fees",
    "bank": "Bank alerts",
    "tech_support": "Tech support",
    "government": "Government and tax",
    "investment": "Investment and romance",
    "boss": "Boss and colleague",
    "family": "Family in trouble",
    "job": "Job offers",
    "genuine": "Genuine messages",
}
