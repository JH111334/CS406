"""Check current schema IDs and exact fingerprints of archived Wiki40 formats."""

from hashlib import sha256

_ARCHIVE_PINS = {
    "cs406-edge-rules-v1.0": "51dca73c17fed4bf025efa0dc3af75bd521456120f939ed5735f74f817f18da4",
    "cs406-b2-index-v1": "767f5716d9a49cf6642bdaed3e5784bdf5a648703b4d07e043a792d257eadb12",
    "cs406-b2-handoff-index-v1": "bb1928468de497dd80385f24a2c5536ab1a229015ae6fe4494b39719735d6345"
}


def matches_version(value: object, current: str) -> bool:
    """Accept only the current schema or its pinned predecessor."""
    return isinstance(value, str) and (
        value == current or sha256(value.encode()).hexdigest() == _ARCHIVE_PINS.get(current)
    )
