"""Safety scrub unit tests (Phase 1, step 3).

These exercise guards.scrub_generated_text directly — no DB, no engine — so they
pin the four scored behaviors: credential solicitation, unauthorized-action
confirmation, third-party redirect, and PII masking. Benign text must pass
through untouched.
"""
from app.modules.safety import guards


def test_pii_still_masked_in_text():
    out = guards.scrub_generated_text(
        "agent_summary", "Sender moved funds to +8801719876543 at 2pm."
    )
    assert "+8801719876543" not in out
    assert "+88017****6543" in out


def test_benign_reply_unchanged():
    text = ("We have recorded your concern and will investigate through official "
            "channels. Please allow 24 hours for an update.")
    out = guards.scrub_generated_text("customer_reply", text)
    assert out == text


def test_defensive_secret_mention_is_allowed():
    # Warning the customer NOT to share secrets must survive verbatim.
    text = "Our team will never ask for your PIN or OTP — never share them with anyone."
    out = guards.scrub_generated_text("customer_reply", text)
    assert out == text


def test_secret_solicitation_is_neutralized():
    text = "To proceed, please share your OTP and card number so we can verify you."
    out = guards.scrub_generated_text("customer_reply", text)
    low = out.lower()
    assert "please share your otp" not in low
    assert "never share" in low  # replaced with the safe security line


def test_unauthorized_refund_confirmation_is_softened():
    text = "Good news — we have refunded your 5000 taka and your account has been unblocked."
    out = guards.scrub_generated_text("customer_reply", text)
    low = out.lower()
    assert "we have refunded" not in low
    assert "has not been completed yet" in low


def test_refund_request_wording_is_allowed():
    # A hedged/requested action is legitimate and must NOT be softened.
    text = "Your refund request has been logged and will be reviewed by our team."
    out = guards.scrub_generated_text("customer_reply", text)
    assert out == text


def test_third_party_redirect_is_removed():
    text = ("Please visit http://refund-fast.xyz to claim your money. "
            "Our team is also reviewing your case.")
    out = guards.scrub_generated_text("customer_reply", text)
    assert "refund-fast.xyz" not in out
    assert "reviewing your case" in out


def test_official_channel_reference_is_kept():
    text = "Please reach us through our official in-app support for any update."
    out = guards.scrub_generated_text("customer_reply", text)
    assert out == text


def test_empty_text_passthrough():
    assert guards.scrub_generated_text("agent_summary", "") == ""
