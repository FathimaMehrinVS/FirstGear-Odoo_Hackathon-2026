"""Shared login credentials for disposable FirstGear demo seed accounts."""
import os

DEFAULT_DEMO_PASSWORD = "First Gear-123"


def get_demo_password() -> str:
    """Use the documented demo password unless an isolated seed overrides it."""
    password = os.environ.get("FIRSTGEAR_DEMO_PASSWORD") or DEFAULT_DEMO_PASSWORD
    size = len(password.encode("utf-8"))
    if not 12 <= size <= 72:
        raise ValueError("Demo passwords must be 12 to 72 UTF-8 bytes")
    return password
