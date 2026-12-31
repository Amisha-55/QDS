"""
Gateway Client for Attack Console

Communicates with the running QDS Gateway WebSocket endpoint (`ws://<host>:8000/ws`)
to dispatch legitimate, manipulated, and attack packets, and retrieves real security outputs.
"""

import json
import logging
import secrets
import urllib.request
from typing import Any, Dict, Optional
from urllib.parse import urlsplit
from websockets.sync.client import connect

logger = logging.getLogger("qds_attack_console.client")


class GatewayClient:
    """Client for sending attack payloads to the QDS Gateway."""

    def __init__(self, ws_url: str = "ws://127.0.0.1:8000/ws") -> None:
        self.ws_url = ws_url
        # The attacker connects under its own identity: the gateway does not let
        # it register as a victim that is already online.
        self.attacker_id = f"ATTACKER-{secrets.token_hex(4)}"
        self._client_secret = secrets.token_hex(16)

    @property
    def shares_local_keys(self) -> bool:
        """True when the gateway runs on this machine and uses the same keys folder."""
        return urlsplit(self.ws_url).hostname in {"127.0.0.1", "localhost", "::1"}

    def capture_packet(self, signer_id: str, timeout: float = 10.0) -> Optional[Dict[str, Any]]:
        """
        Return the latest accepted packet signed by signer_id from the gateway's
        event feed, standing in for an attacker who observed it on the network.
        """
        parts = urlsplit(self.ws_url)
        scheme = "https" if parts.scheme == "wss" else "http"
        url = f"{scheme}://{parts.netloc}/security/events"
        with urllib.request.urlopen(url, timeout=timeout) as response:
            events = json.load(response)["events"]

        for event in events:
            if (
                event["security"]["final_decision"] == "TRUSTED"
                and event["packet"]["payload"]["signer_id"] == signer_id
            ):
                return event["packet"]
        return None

    def _register(self, ws: Any) -> None:
        ws.send(json.dumps({
            "type": "register",
            "user_id": self.attacker_id,
            "role": "sender",
            "client_secret": self._client_secret,
        }))
        response = json.loads(ws.recv())
        if response.get("type") == "error":
            raise RuntimeError(f"Registration failed: {response.get('message')}")

    def dispatch_packet(
        self,
        sender_id: str,
        receiver_id: str,
        packet: Dict[str, Any],
        timeout: float = 10.0,
    ) -> Dict[str, Any]:
        """
        Connect to the gateway as the attacker, dispatch the raw packet,
        and wait for the gateway's real cryptographic acknowledgment.
        """
        logger.info("Connecting to gateway at %s", self.ws_url)

        with connect(self.ws_url, close_timeout=timeout) as ws:
            # 1. Register session
            self._register(ws)

            # 2. Dispatch packet
            payload = {
                "type": "packet",
                "sender_id": sender_id,
                "receiver_id": receiver_id,
                "packet": packet,
            }
            ws.send(json.dumps(payload))

            # 3. Await acknowledgment containing the real security verification details
            raw_response = ws.recv()
            ack_response = json.loads(raw_response)
            return ack_response
