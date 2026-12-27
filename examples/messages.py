#!/usr/bin/env python3
"""Build, serialize and batch-deserialize AgentMessages."""

from fast_crewai import AgentMessage, RustSerializer


def main() -> None:
    message = AgentMessage(
        id="msg-1",
        sender="planner",
        recipient="writer",
        content="hello",
        timestamp=1_700_000_000,
    )
    print("implementation:", message.implementation)

    payloads = [
        {
            "id": f"msg-{i}",
            "sender": "planner",
            "recipient": "writer",
            "content": f"step {i}",
            "timestamp": 1_700_000_000 + i,
        }
        for i in range(3)
    ]
    serializer = RustSerializer()
    encoded = serializer.serialize_batch(payloads)
    decoded = serializer.deserialize_batch(encoded)
    print("round trip:", [item["content"] for item in decoded])


if __name__ == "__main__":
    main()
