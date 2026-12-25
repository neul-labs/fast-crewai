"""Tests for AgentMessage.to_dict()/from_dict() and equality."""

import pytest

from fast_crewai.serialization import _RUST_AVAILABLE, AgentMessage

FIELDS = {
    "id": "msg-001",
    "sender": "agent_1",
    "recipient": "agent_2",
    "content": "Analysis complete",
    "timestamp": 1700000000,
}


def test_to_dict_returns_the_five_fields() -> None:
    assert AgentMessage(**FIELDS, use_rust=False).to_dict() == FIELDS


def test_to_dict_round_trips_through_from_dict() -> None:
    message = AgentMessage(**FIELDS, use_rust=False)
    restored = AgentMessage.from_dict(message.to_dict(), use_rust=False)
    assert restored == message
    assert restored.to_dict() == FIELDS


def test_from_dict_ignores_extra_keys() -> None:
    restored = AgentMessage.from_dict({**FIELDS, "extra": "ignored"}, use_rust=False)
    assert restored.to_dict() == FIELDS


def test_from_dict_missing_field_raises_value_error() -> None:
    data = {key: value for key, value in FIELDS.items() if key != "content"}
    with pytest.raises(ValueError, match="content"):
        AgentMessage.from_dict(data, use_rust=False)


def test_from_dict_non_mapping_raises_value_error() -> None:
    with pytest.raises(ValueError):
        AgentMessage.from_dict(["not", "a", "mapping"], use_rust=False)  # type: ignore[arg-type]


def test_equal_messages_compare_equal() -> None:
    assert AgentMessage(**FIELDS, use_rust=False) == AgentMessage(**FIELDS, use_rust=False)


def test_different_field_compares_unequal() -> None:
    other = AgentMessage(**{**FIELDS, "content": "different"}, use_rust=False)
    assert AgentMessage(**FIELDS, use_rust=False) != other


def test_equality_with_other_types_is_false() -> None:
    message = AgentMessage(**FIELDS, use_rust=False)
    assert message != FIELDS
    assert message != "msg-001"


def test_messages_are_unhashable() -> None:
    with pytest.raises(TypeError):
        hash(AgentMessage(**FIELDS, use_rust=False))


@pytest.mark.skipif(not _RUST_AVAILABLE, reason="Rust extension not built")
def test_rust_and_python_messages_with_same_fields_are_equal() -> None:
    python_message = AgentMessage(**FIELDS, use_rust=False)
    rust_message = AgentMessage(**FIELDS, use_rust=True)
    assert python_message.implementation == "python"
    assert rust_message.implementation == "rust"
    assert rust_message == python_message
    assert rust_message.to_dict() == python_message.to_dict()
    assert AgentMessage.from_dict(FIELDS, use_rust=True) == python_message
