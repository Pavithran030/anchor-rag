"""Run a local document chat using python examples/chat.py."""

import anchor


def main() -> None:
    anchor.add_text("Customers can request a refund within 30 days of purchase.", name="refund-policy.txt")
    history: list[dict[str, str]] = []
    print("Ask about the refund policy. Press Enter on an empty line to exit.")
    while message := input("You: ").strip():
        reply = anchor.ask(message, history=history)
        print(f"Anchor: {reply}")
        history.extend([{"role": "user", "content": message}, {"role": "assistant", "content": reply}])


if __name__ == "__main__":
    main()
