def test_agent_message_to_dict_and_from_dict():
    from fast_crewai.serialization import AgentMessage

    original = AgentMessage("1", "alice", "bob", "hello", 123, use_rust=False)
    assert original.to_dict() == {
        "id": "1",
        "sender": "alice",
        "recipient": "bob",
        "content": "hello",
        "timestamp": 123,
    }
    restored = AgentMessage.from_dict(original.to_dict(), use_rust=False)
    assert restored == original


def test_agent_messages_compare_by_fields():
    from fast_crewai.serialization import AgentMessage

    python_msg = AgentMessage("1", "alice", "bob", "hello", 123, use_rust=False)
    rust_msg = AgentMessage("1", "alice", "bob", "hello", 123, use_rust=True)
    assert python_msg == rust_msg
