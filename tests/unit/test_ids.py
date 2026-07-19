"""Unit tests for id utilities."""

from scholarmind.utils.ids import make_uuid


def test_make_uuid_is_unique():
    a = make_uuid()
    b = make_uuid()
    assert a != b
    assert len(a) == 36