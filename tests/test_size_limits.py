"""Size limits are measured in UTF-8 bytes, as their error messages say (#52)."""

import json

import pytest

from fast_crewai import is_rust_available
from fast_crewai.memory import MAX_MEMORY_VALUE_SIZE, AcceleratedMemoryStorage
from fast_crewai.serialization import MAX_JSON_SIZE, AgentMessage

# The ids avoid the word "rust": conftest.py would otherwise mark these tests
# rust_required.
_BACKENDS = pytest.mark.parametrize(
    "use_rust",
    [
        pytest.param(False, id="pure-python"),
        pytest.param(
            True,
            id="native-extension",
            marks=pytest.mark.skipif(not is_rust_available(), reason="Rust extension not built"),
        ),
    ],
)


def _message_json(content):
    message = {"id": "1", "sender": "a", "recipient": "b", "content": content, "timestamp": 1}
    return json.dumps(message, ensure_ascii=False)


@_BACKENDS
def test_memory_value_of_exactly_the_limit_is_accepted(use_rust):
    storage = AcceleratedMemoryStorage(use_rust=use_rust)

    storage.save("a" * MAX_MEMORY_VALUE_SIZE)

    assert len(storage) == 1


@_BACKENDS
@pytest.mark.parametrize(
    "value",
    ["a" * (MAX_MEMORY_VALUE_SIZE + 1), "é" * (MAX_MEMORY_VALUE_SIZE // 2 + 1)],
    ids=["ascii", "two-byte"],
)
def test_memory_value_over_the_limit_is_rejected(use_rust, value):
    storage = AcceleratedMemoryStorage(use_rust=use_rust)

    with pytest.raises(ValueError, match="exceeds maximum allowed size"):
        storage.save(value)

    assert len(storage) == 0


@_BACKENDS
def test_memory_value_with_a_lone_surrogate_is_accepted(use_rust):
    storage = AcceleratedMemoryStorage(use_rust=use_rust)

    storage.save("broken \ud800 text")

    assert storage.get_all()[0]["value"] == "broken \ud800 text"


@_BACKENDS
def test_json_of_exactly_the_limit_is_accepted(use_rust):
    content = "a" * (MAX_JSON_SIZE - len(_message_json("")))
    json_str = _message_json(content)
    assert len(json_str) == MAX_JSON_SIZE

    assert AgentMessage.from_json(json_str, use_rust=use_rust).content == content


@_BACKENDS
@pytest.mark.parametrize(
    "content",
    ["a" * MAX_JSON_SIZE, "é" * (MAX_JSON_SIZE // 2 + 1)],
    ids=["ascii", "two-byte"],
)
def test_json_over_the_limit_is_rejected(use_rust, content):
    with pytest.raises(ValueError, match="exceeds maximum allowed size"):
        AgentMessage.from_json(_message_json(content), use_rust=use_rust)


def test_json_given_as_bytes_is_still_measured_and_parsed():
    data = _message_json("é").encode("utf-8")

    assert AgentMessage.from_json(data, use_rust=False).content == "é"
