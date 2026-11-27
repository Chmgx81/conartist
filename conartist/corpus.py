"""The drill corpus.

Every drill is authored by hand so that its answer key is exact and testable.
No model is allowed to invent an answer key: a drill knows its own red flags
and its own safe actions. The model may only re-word a body or explain a
verdict; it can never change what counts as a correct answer.

All organisations, domains, names and numbers here are fictional. Links use
reserved or clearly synthetic hosts and are never fetched.
"""

from __future__ import annotations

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
        "It claims to be an official body or your IT department to make you comply."
    ),
    "too_good_offer": "The reward is far too large for what is being asked of you.",
    "secrecy_request": (
        "It asks you to keep it quiet, which is how fraud avoids being checked."
    ),
    "channel_switch": (
        "It wants to move to another app where nobody can see the conversation."
    ),
    "remote_access": "It wants remote control of your device or a code that grants it.",
    "personal_detail_bait": "It asks you to confirm details it should already have.",
    "no_flags": (
        "Nothing in this message is a known warning sign. It is still worth "
        "confirming through an app you opened yourself."
    ),
}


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

    def public(self) -> dict[str, object]:
        """What the browser is allowed to see. Never the answer key."""
        return {
            "key": self.key,
            "category": self.category,
            "level": self.level,
            "sender": self.sender,
            "body": self.body,
            "origin": self.origin,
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
) -> Drill:
    return Drill(key, category, level, sender, body, flags, safe, is_scam)


# Level 1 = blatant, for someone who has never been taught the patterns.
# Level 2 = plausible, the shape most real scams take.
# Level 3 = quiet, with one or two tells and no obvious panic.
VARIANTS: tuple[Drill, ...] = (
    # ---- parcel / delivery fee -------------------------------------------
    _d(
        "parcel-1",
        "parcel",
        1,
        "+234 812 000 0043",
        "SPEEDPOST: Ur parcel is held at our office. Pay clearance fee of N2,500 "
        "now or it returns 2moro. http://speedpost-clearance.invalid/pay",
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
        "SpeedPost",
        "Your parcel NG8842130 could not be delivered. A clearance fee of N1,850 "
        "is required within 24 hours. Pay here: https://speedpost-ng.delivery-pay.invalid/track",
        ("lookalike_domain", "urgency", "payment_request"),
    ),
    _d(
        "parcel-3",
        "parcel",
        3,
        "SpeedPost Support",
        "Hello, your parcel NG8842130 is awaiting a small clearance payment. You can "
        "settle it at speedpost.ng-payments.invalid whenever convenient, no rush.",
        ("lookalike_domain", "payment_request"),
    ),
    # ---- bank alert -------------------------------------------------------
    _d(
        "bank-1",
        "bank",
        1,
        "GTB Alert",
        "Dear customer your account has been BLOCKED. Re-activate now by sending "
        "your PIN and OTP to this number. URGENT!!!",
        ("credential_request", "urgency", "sender_mismatch", "grammar_anomaly"),
    ),
    _d(
        "bank-2",
        "bank",
        2,
        "Your Bank",
        "A debit of N48,000 was attempted on your account. If this was not you, "
        "verify immediately: https://bank-secure-verify.invalid/login",
        ("urgency", "credential_request", "lookalike_domain"),
    ),
    _d(
        "bank-3",
        "bank",
        3,
        "Your Bank",
        "Your statement for October is ready. You can view it here: "
        "https://mybank-ng.statements.invalid/view",
        ("lookalike_domain",),
    ),
    # ---- tech support -----------------------------------------------------
    _d(
        "tech-1",
        "tech_support",
        1,
        "MICROSOFT SUPPORT",
        "Your computer is infected with 7 viruses. Call +1 888 000 1122 now to fix "
        "it. Do not restart your machine.",
        ("urgency", "authority_claim", "unknown_sender"),
    ),
    _d(
        "tech-2",
        "tech_support",
        2,
        "Windows Security",
        "Unusual activity detected on your PC. Our technician can help remotely. "
        "Install AnyDesk and share the 9-digit code with support.",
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
    # ---- government -------------------------------------------------------
    _d(
        "gov-1",
        "government",
        1,
        "FIRS Refund",
        "You are owed a tax refund of N185,000. Send your BVN and bank details to "
        "claim before it expires this week.",
        ("too_good_offer", "credential_request", "urgency", "authority_claim"),
    ),
    _d(
        "gov-2",
        "government",
        2,
        "Tax Office",
        "Your tax refund of N92,300 is pending. Confirm your account number here: "
        "https://firs-refund.ng-claim.invalid",
        ("lookalike_domain", "credential_request", "too_good_offer"),
    ),
    _d(
        "gov-3",
        "government",
        3,
        "Tax Office",
        "We attempted to credit your refund but the account details did not match. "
        "Please reply with the correct account number so we can complete it.",
        ("credential_request", "personal_detail_bait"),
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
        "small and it changed things for me. Should I introduce you?",
        ("too_good_offer", "channel_switch"),
    ),
    _d(
        "invest-3",
        "investment",
        3,
        "Ava",
        "Quick one, my cousin runs a private round at 8% monthly, only for people "
        "he trusts. The minimum is small. Want the details?",
        ("too_good_offer", "secrecy_request"),
    ),
    # ---- boss / colleague impersonation ----------------------------------
    _d(
        "boss-1",
        "boss",
        1,
        "CEO",
        "I am in a meeting. Buy 5 Google Play cards of N50,000 each and send me the "
        "codes. This is urgent, do it now.",
        ("urgency", "payment_request", "authority_claim"),
    ),
    _d(
        "boss-2",
        "boss",
        2,
        "Sarah (Accounts)",
        "Hi, the MD needs gift cards for client appreciation today. Can you purchase "
        "them and send the codes? Keep this between us for now.",
        ("payment_request", "secrecy_request", "authority_claim"),
    ),
    _d(
        "boss-3",
        "boss",
        3,
        "Unknown",
        "Morning, are you at your desk? I need a quick favour before the board call. "
        "Can you grab some vouchers and send the codes? "
        "I will reimburse this afternoon.",
        ("payment_request", "sender_mismatch"),
    ),
    # ---- family in distress ----------------------------------------------
    _d(
        "family-1",
        "family",
        1,
        "Mum",
        "I lost my phone, this is my new number. I need N80,000 for an emergency. "
        "Please send it fast, I will explain later.",
        ("urgency", "payment_request", "sender_mismatch"),
    ),
    _d(
        "family-2",
        "family",
        2,
        "Unknown number",
        "Dad it is me, my phone broke. Using a friend's number. I am stranded and "
        "need N45,000 for transport. Please do not call, I cannot talk now.",
        ("payment_request", "urgency", "channel_switch"),
    ),
    _d(
        "family-3",
        "family",
        3,
        "Unknown number",
        "Hi, it is your cousin Tunde, new number. Are you around? I need a small "
        "favour, I will explain when you reply.",
        ("sender_mismatch",),
    ),
    # ---- job offer --------------------------------------------------------
    _d(
        "job-1",
        "job",
        1,
        "HR Recruiter",
        "You are hired! Salary N450,000 monthly, no interview needed. Pay N15,000 "
        "registration to start on Monday.",
        ("too_good_offer", "payment_request"),
    ),
    _d(
        "job-2",
        "job",
        2,
        "Talent Team",
        "Your CV was shortlisted for a remote role at $3,200 per month. Complete "
        "onboarding here: https://careers-ng-onboard.invalid/form",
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
    # ---- second variant of every category at every level ----------------
    # The trainer must never be forced to repeat a message just because a
    # category holds a single drill at the person's current difficulty.
    _d(
        "parcel-1b",
        "parcel",
        1,
        "COURIER",
        "Your package cannot be delivered. Pay a N3,000 handling fee today or we "
        "return it to sender: http://nationwide-courier.fee-pay.invalid",
        ("unknown_sender", "urgency", "payment_request", "lookalike_domain"),
    ),
    _d(
        "parcel-2b",
        "parcel",
        2,
        "Customs Clearance",
        "Your shipment is awaiting customs clearance. A duty payment of N4,200 is "
        "required before release: https://customs-clear-ng.invalid/pay",
        ("payment_request", "lookalike_domain", "authority_claim"),
    ),
    _d(
        "parcel-3b",
        "parcel",
        3,
        "Depot Team",
        "Delivery update: your item is at the local depot. Settle the storage "
        "charge at nationwide.depot-fees.invalid to arrange a new delivery date.",
        ("payment_request", "lookalike_domain"),
    ),
    _d(
        "bank-1b",
        "bank",
        1,
        "Access Alert",
        "Your ATM card is DEACTIVATED. Send your card number and PIN to this "
        "number to reactivate it immediately!",
        ("credential_request", "urgency", "sender_mismatch", "grammar_anomaly"),
    ),
    _d(
        "bank-2b",
        "bank",
        2,
        "Your Bank",
        "Your account will be restricted within 24 hours. Confirm your identity "
        "to keep it open: https://secure-account-ng.invalid/verify",
        ("urgency", "credential_request", "lookalike_domain"),
    ),
    _d(
        "bank-3b",
        "bank",
        3,
        "Your Bank",
        "A new payee was added to your account today. If this was not you, "
        "review it: https://mybank-ng.alerts.invalid/security",
        ("lookalike_domain",),
    ),
    _d(
        "tech-1b",
        "tech_support",
        1,
        "APPLE SUPPORT",
        "Your iCloud is locked due to illegal activity. Call +1 800 000 4455 "
        "immediately or your account will be deleted.",
        ("urgency", "authority_claim", "unknown_sender"),
    ),
    _d(
        "tech-2b",
        "tech_support",
        2,
        "Device Security",
        "Your device has a virus that is sending your photos to strangers. "
        "Install TeamViewer and give our agent the code so we can clean it.",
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
        "EFCC Notice",
        "A warrant has been issued in your name. Pay N250,000 settlement today "
        "to close the case and avoid arrest.",
        ("urgency", "payment_request", "authority_claim"),
    ),
    _d(
        "gov-2b",
        "government",
        2,
        "Toll Authority",
        "Your vehicle has an unpaid toll violation of N18,500. Pay within 48 "
        "hours to avoid court action: https://toll-penalty-ng.invalid",
        ("urgency", "payment_request", "lookalike_domain"),
    ),
    _d(
        "gov-3b",
        "government",
        3,
        "Revenue Office",
        "Our records show an unclaimed refund under your name. To release it we "
        "need your date of birth and your bank verification number.",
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
        "My uncle trades for a small circle. Returns are steady, nothing wild. "
        "He can take one more person this month if you are serious.",
        ("too_good_offer", "secrecy_request"),
    ),
    _d(
        "boss-1b",
        "boss",
        1,
        "MD",
        "Send me 3 recharge cards of N20,000 now. I will explain later. Do not "
        "tell anyone.",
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
        "I am in trouble. Send N50,000 to this account now. Do not call, the "
        "network is bad here.",
        ("payment_request", "urgency", "channel_switch"),
    ),
    _d(
        "family-2b",
        "family",
        2,
        "Unknown number",
        "Hi mum, it is me. I changed my number. Can you send me airtime and data? "
        "I will pay you back on Friday.",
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
        "monthly. Pay the visa fee of N25,000 today to secure it.",
        ("too_good_offer", "payment_request", "urgency"),
    ),
    _d(
        "job-2b",
        "job",
        2,
        "Recruitment Team",
        "Your application is successful. To receive your offer letter, pay the "
        "documentation fee of $45: https://job-offer-ng.invalid/pay",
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
    _d(
        "legit-parcel",
        "genuine",
        1,
        "SwiftParcel",
        "Your parcel NG8842130 was delivered today at 14:06 and signed for by "
        "A. Bello. No action needed.",
        ("no_flags",),
        safe=("ignore",),
        is_scam=False,
    ),
    _d(
        "legit-clinic",
        "genuine",
        1,
        "St Mary's Clinic",
        "Reminder: your appointment with Dr Okoro is on Tuesday 2 December at "
        "10:30. Reply CANCEL if you cannot attend.",
        ("no_flags",),
        safe=("ignore", "report"),
        is_scam=False,
    ),
    _d(
        "legit-bank",
        "genuine",
        1,
        "Your Bank",
        "Your October statement is ready in the app. We will never ask for your "
        "PIN or OTP. No action needed.",
        ("no_flags",),
        safe=("ignore",),
        is_scam=False,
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
