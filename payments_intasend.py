import os, uuid
from typing import Tuple, Dict, Any
from intasend import APIService

PUBLISHABLE_KEY = os.getenv("INTASEND_PUBLISHABLE_KEY")
TEST_ENV = (os.getenv("INTASEND_TEST","true").lower() == "true")

# Only publishable_key is required for checkout link (per docs)
service = APIService(token=None, publishable_key=PUBLISHABLE_KEY, test=TEST_ENV)

def create_checkout(email: str, amount: float, currency: str, redirect_url: str) -> Tuple[str, Dict[str,Any]]:
    """
    Returns (checkout_url, raw_response). We generate our own api_ref so we can reconcile later.
    """
    api_ref = f"ORDER-{uuid.uuid4()}"
    # Optional phone_number can be provided for M-Pesa flows
    resp = service.collect.checkout(
        phone_number=None,
        email=email,
        amount=amount,
        currency=currency,
        comment="Recipe Recommender Premium",
        redirect_url=redirect_url,
        api_ref=api_ref
    )
    return resp.get("url"), {**resp, "api_ref": api_ref}

def validate_webhook(payload: dict) -> bool:
    """ IntaSend sends a 'challenge' field. Compare with our dashboard challenge. """
    expected = os.getenv("INTASEND_WEBHOOK_CHALLENGE")
    return payload.get("challenge") == expected
