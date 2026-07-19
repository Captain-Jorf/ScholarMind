"""ID generation utilities."""

import uuid


def make_uuid() -> str:
    """Generate a new UUID4 string."""
    return str(uuid.uuid4())