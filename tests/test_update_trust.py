"""Verify the CNG contract against a test-only, independent signing key."""

import sys

import pytest

TEST_PUBLIC = (
    "RUNTMSAAAAAuLFhEyjmSbv/pwVAQCU8VZDW4MzwvO1bZHgQdiKUWD+ba4snDtOUFYFnQAP90lya2aZ/Cc+xws7sMXhv5Doji"
)
SIG = "Ee01rfTnkE1ibqhqhngDVKkv7HckIWMZvOQPbVC3O1VnV/MNHhTGJnJ6yeJX4l3GXm5mxPA1V5uMbFz9Ywe3dw=="
ARGS = ("1.2.3", 50000000, "a" * 64, SIG, "Release notes\nИзменения")


@pytest.mark.skipif(sys.platform != "win32", reason="Windows CNG")
def test_verify_signed_release(monkeypatch):
    from sky_editor import update_trust

    assert not update_trust.verify(*ARGS)
    monkeypatch.setattr(update_trust, "PUBLIC_KEY", TEST_PUBLIC)
    assert update_trust.verify(*ARGS)
    assert update_trust.verify(*ARGS[:4], "\r\nRelease notes\r\nИзменения\n")
    for pos, replacement in enumerate(("1.2.4", 50000001, "b" * 64, "F" + SIG[1:], "Changed")):
        args = list(ARGS)
        args[pos] = replacement
        assert not update_trust.verify(*args)


@pytest.mark.parametrize("signature", ["", "broken", "!!", "aa==", "\ud800", None])
def test_bad_signatures_fail_closed(signature):
    from sky_editor import update_trust

    assert not update_trust.verify(*ARGS[:3], signature, ARGS[4])
