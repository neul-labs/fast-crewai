def test_from_json_bad_input_raises_value_error():
    import pytest
    from fast_crewai.serialization import AgentMessage

    for bad in ("not json", "[]", '{"id": "1"}'):
        with pytest.raises(ValueError):
            AgentMessage.from_json(bad, use_rust=False)
