import uuid

from app.core.security import (
    create_session_token,
    hash_password,
    hash_token,
    make_guest_token,
    read_session_token,
    verify_password,
)
from app.services.guests import name_key, normalize_name, validate_name


def test_password_hash_verifies_and_is_salted():
    first = hash_password("correct-horse-battery")
    second = hash_password("correct-horse-battery")
    assert first != second
    assert verify_password(first, "correct-horse-battery")
    assert not verify_password(first, "wrong")
    assert not verify_password("not-a-hash", "anything")


def test_session_token_round_trip_and_tampering():
    token = create_session_token("user-1", "csrf-1")
    assert read_session_token(token) == {"uid": "user-1", "csrf": "csrf-1", "version": 0}
    assert read_session_token(token + "x") is None
    assert read_session_token("") is None


def test_guest_token_is_stable_and_depends_on_version():
    guest_id = uuid.uuid4()
    assert make_guest_token(guest_id, 0) == make_guest_token(guest_id, 0)
    assert make_guest_token(guest_id, 0) != make_guest_token(guest_id, 1)
    assert make_guest_token(guest_id, 0) != make_guest_token(uuid.uuid4(), 0)


def test_guest_token_is_long_and_url_safe():
    token = make_guest_token(uuid.uuid4(), 0)
    assert len(token) >= 40
    assert all(ch.isalnum() or ch in "-_" for ch in token)


def test_token_hash_is_a_sha256_hex_digest():
    digest = hash_token("abc")
    assert len(digest) == 64
    assert digest == hash_token("abc")
    assert digest != hash_token("abd")


def test_name_helpers():
    assert normalize_name("  Lim \t Sokha\n") == "Lim Sokha"
    assert name_key("ABC") == name_key("abc")
    assert validate_name("  Chan  Dara ") == "Chan Dara"
    assert validate_name("") is None
    assert validate_name("   ") is None
    assert validate_name("x" * 161) is None
    assert validate_name("bad\x07name") is None
