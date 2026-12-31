"""
Attacks on the web chat, for a server started in demo mode (run_chat_demo.bat).

Forgery, impersonation and replay reuse the latest message seen in the chat.
Channel manipulation disturbs the next message someone sends.
"""

import base64
import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.request
from typing import Any, Callable, Dict, Optional

# Ensure existing research modules in src/ can be imported
SRC_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))
if SRC_PATH not in sys.path:
    sys.path.insert(0, SRC_PATH)

from classical_signature import generate_key_pair, sign_data

DEFAULT_FAKE_TEXT = "Send 9999 to the attacker"
CHANNEL_WAIT_SECONDS = 60


class WebChatAttacker:
    def __init__(self, base_url: str, fake_text: str = DEFAULT_FAKE_TEXT) -> None:
        self.base_url = base_url
        self.fake_text = fake_text

    def _call(self, path: str, body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        request = urllib.request.Request(
            f"{self.base_url}/chat/demo/{path}",
            data=None if body is None else json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            reason = {
                404: "Demo mode is off. Start the server with run_chat_demo.bat.",
                403: "Demo attacks can only be run from the server's computer.",
            }.get(exc.code, f"Server refused the request ({exc.code}).")
            raise RuntimeError(reason) from None
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Cannot reach {self.base_url}: {exc.reason}") from None

    def _latest(self) -> Dict[str, Any]:
        messages = self._call("messages")["messages"]
        if not messages:
            raise RuntimeError("No chat message seen yet. Send one in the browser, then retry.")
        message = messages[-1]
        print(f"  Captured message : {json.loads(message['data'])['body']!r}")
        return message

    def _inject(self, data: str, sig: str) -> None:
        if not self._call("inject", {"data": data, "sig": sig})["delivered"]:
            raise RuntimeError("The person who received that message is not online.")
        print("  Sent. Look at the receiver's browser: the message should be blocked.")

    def forgery(self) -> None:
        """Change the text but keep the original signature."""
        captured = self._latest()
        message = json.loads(captured["data"])
        message["body"] = self.fake_text
        print(f"  Changed it to    : {self.fake_text!r}, keeping the old signature")
        self._inject(json.dumps(message), captured["sig"])

    def impersonation(self) -> None:
        """Write a new message in the victim's name, signed with another key."""
        message = json.loads(self._latest()["data"])
        message.update(id=secrets.token_hex(16), body=self.fake_text, at=int(time.time() * 1000))
        data = json.dumps(message)
        rogue_key, _ = generate_key_pair()
        print(f"  Wrote as sender  : {self.fake_text!r}, signed with the attacker's key")
        self._inject(data, base64.b64encode(sign_data(rogue_key, data)).decode("ascii"))

    def replay(self) -> None:
        """Send an exact copy of a genuine message again."""
        captured = self._latest()
        print("  Sending an exact copy, with its genuine signature")
        self._inject(captured["data"], captured["sig"])

    def channel(self) -> None:
        """Flip the qubits of the next message while it is being sent."""
        seen = [m["seq"] for m in self._call("messages")["messages"]]
        self._call("channel", {"attack": "bit_flip"})
        print(f"  Waiting: send any message in the chat (within {CHANNEL_WAIT_SECONDS} seconds)...")
        deadline = time.monotonic() + CHANNEL_WAIT_SECONDS
        while time.monotonic() < deadline:
            for message in self._call("messages")["messages"]:
                if message["seq"] > max(seen, default=0) and not message["security"]["qds_valid"]:
                    accuracy = message["security"]["verification_accuracy"]
                    print(f"  Disturbed        : {json.loads(message['data'])['body']!r}")
                    print(f"  Quantum accuracy : {accuracy:.1%} (at least 95% needed)")
                    print("  The message should be marked Suspicious in both browsers.")
                    return
            time.sleep(0.5)
        raise RuntimeError("No message was sent in time. The next message will still be disturbed.")

    @property
    def attacks(self) -> Dict[str, Callable[[], None]]:
        return {
            "forgery": self.forgery,
            "impersonation": self.impersonation,
            "replay": self.replay,
            "channel": self.channel,
        }

    def run(self, name: str) -> bool:
        """Run one attack and report problems. Returns whether it was carried out."""
        attack = self.attacks[name]
        print(f"\n[{name.upper()}] {attack.__doc__}")
        try:
            attack()
        except RuntimeError as exc:
            print(f"  Could not run: {exc}")
            return False
        return True

    def menu(self) -> None:
        names = list(self.attacks)
        while True:
            print(f"\n===== WEB CHAT ATTACKS ({self.base_url}) =====")
            for number, name in enumerate(names, 1):
                print(f"{number}. {name.capitalize()}")
            print("5. Exit")
            try:
                choice = input("\nSelect attack (1-5): ").strip()
            except (KeyboardInterrupt, EOFError):
                return
            if choice == "5":
                return
            if choice in {"1", "2", "3", "4"}:
                self.run(names[int(choice) - 1])
            else:
                print("Please enter a number from 1 to 5.")
