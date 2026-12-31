"""
Web chat relay.

A user ID is the user's Ed25519 public key (base64url). The private key never
leaves the browser: the browser signs every message, the server checks and relays
it, and the receiving browser checks the signature again. The server also runs
the simulated quantum layer and attaches its result.

Frames from the browser: login, send, received, status
Frames from the server:  challenge, ready, ack, message, confirmed, delivered,
                         statuses, error
"""

import asyncio
import base64
import json
import logging
import re
import secrets
import socket
from typing import Any, Dict, Optional

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from server import chat_demo
from server.chat_store import ChatStore
from server.handlers import DEFAULT_THRESHOLD  # noqa: F401  (also puts src/ on the path)
from channel_manipulation import disturb_quantum_signature
from classical_signature import verify_data
from qds_signature import generate_signature
from qds_verify import verify_signature

logger = logging.getLogger("qds_gateway.chat")

LOGIN_PREFIX = "qds-chat-login:"
MESSAGE_KINDS = {"text", "hello"}
MAX_BODY_CHARS = 2000
MAX_FRAME_CHARS = 20_000
MAX_PENDING = 500
MAX_STATUS_IDS = 1000
# Bits of each message put through the quantum simulation. Ed25519 covers the
# whole message; this cap keeps sending fast.
QUANTUM_BITS = 64

CLOSE_REPLACED = 4001
CLOSE_LOGIN_FAILED = 4003

_KEY_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")
_ID_PATTERN = re.compile(r"[0-9a-f]{32}")

router = APIRouter()
connections: Dict[str, WebSocket] = {}
_store: Optional[ChatStore] = None


def get_store() -> ChatStore:
    global _store
    if _store is None:
        _store = ChatStore()
    return _store


def close_store() -> None:
    global _store
    if _store is not None:
        _store.close()
        _store = None


def load_public_key(user_id: Any) -> Optional[Ed25519PublicKey]:
    """Decode a user ID into its public key, or None if it is not one."""
    if not isinstance(user_id, str) or not _KEY_PATTERN.fullmatch(user_id):
        return None
    try:
        return Ed25519PublicKey.from_public_bytes(base64.urlsafe_b64decode(user_id + "="))
    except ValueError:
        return None


def signature_valid(user_id: Any, data: str, signature: Any) -> bool:
    public_key = load_public_key(user_id)
    if public_key is None or not isinstance(signature, str):
        return False
    try:
        raw = base64.b64decode(signature, validate=True)
    except ValueError:
        return False
    return verify_data(public_key, data, raw)


def quantum_check(text: str, attack: Optional[str] = None) -> Dict[str, Any]:
    """
    Run the simulated quantum signature over the start of a message.
    In demo mode an attack can disturb the qubits before they are measured.
    """
    signature = generate_signature(text, max_bits=QUANTUM_BITS)
    if attack:
        disturb_quantum_signature(signature["quantum_signature"], attack)
    result = verify_signature(signature, text, threshold=DEFAULT_THRESHOLD)
    valid = result["decision"] == "VALID"
    return {
        "classical_signature_valid": True,
        "qds_valid": valid,
        "verification_accuracy": round(result["verification_accuracy"], 4),
        "quantum_bit_count": result["quantum_bit_count"],
        "total_shots": result["total_shots"],
        "final_decision": "TRUSTED" if valid else "INVALID / SUSPICIOUS",
    }


def parse_message(user_id: str, data: str) -> Dict[str, Any]:
    """Validate a signed message. Raises ValueError with a user-facing reason."""
    try:
        message = json.loads(data)
    except (ValueError, RecursionError):
        raise ValueError("Message is not valid JSON.") from None
    if not isinstance(message, dict):
        raise ValueError("Message must be an object.")
    if not isinstance(message.get("id"), str) or not _ID_PATTERN.fullmatch(message["id"]):
        raise ValueError("Message has an invalid ID.")
    if message.get("from") != user_id:
        raise ValueError("Message sender does not match this connection.")
    if load_public_key(message.get("to")) is None:
        raise ValueError("Message has an invalid recipient.")
    if message.get("kind") not in MESSAGE_KINDS:
        raise ValueError("Unknown message kind.")
    body = message.get("body")
    if not isinstance(body, str) or not body.strip():
        raise ValueError("Message is empty.")
    if len(body) > MAX_BODY_CHARS:
        raise ValueError(f"Message is longer than {MAX_BODY_CHARS} characters.")
    try:
        body.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("Message contains invalid characters.") from None
    return message


async def send_to(user_id: str, frame: str) -> None:
    """Send to a user if online. Undelivered messages stay queued in the store."""
    websocket = connections.get(user_id)
    if websocket is None:
        return
    try:
        await websocket.send_text(frame)
    except (WebSocketDisconnect, RuntimeError):
        logger.info("Chat client went away while sending")


async def handle_send(websocket: WebSocket, user_id: str, frame: Dict[str, Any]) -> None:
    data = frame.get("data")
    if not isinstance(data, str):
        raise ValueError("Message data is missing.")
    message = parse_message(user_id, data)
    if not signature_valid(user_id, data, frame.get("sig")):
        raise ValueError("Message signature is invalid.")

    store = get_store()
    message_id, recipient = message["id"], message["to"]
    ack = {"type": "ack", "id": message_id}

    known_sender = store.sender_of(message_id)
    if known_sender == user_id:
        # The browser retried after losing the first ack: accepted once is enough
        await websocket.send_json(ack)
        return
    if known_sender is not None:
        raise ValueError("Message ID was already used.")
    if store.pending_count(recipient) >= MAX_PENDING:
        raise ValueError("This person has too many undelivered messages.")

    security = None
    if message["kind"] == "text":
        security = await asyncio.to_thread(quantum_check, message["body"], chat_demo.take_armed_attack())

    envelope = json.dumps({"type": "message", "data": data, "sig": frame["sig"], "security": security})
    if store.add(message_id, user_id, recipient, envelope):
        if security:
            chat_demo.capture({"data": data, "sig": frame["sig"], "security": security})
        await send_to(recipient, envelope)
    await websocket.send_json({**ack, "security": security})


async def handle_frame(websocket: WebSocket, user_id: str, frame: Dict[str, Any]) -> None:
    kind = frame.get("type")
    if kind == "send":
        await handle_send(websocket, user_id, frame)
    elif kind == "received":
        message_id = frame.get("id")
        if isinstance(message_id, str):
            sender = get_store().mark_delivered(message_id, user_id)
            if sender:
                await send_to(sender, json.dumps({"type": "delivered", "id": message_id}))
            # After this the relay never sends the message again, so the browser
            # can treat any further copy as a replay
            await websocket.send_json({"type": "confirmed", "id": message_id})
    elif kind == "status":
        ids = frame.get("ids")
        if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
            raise ValueError("Status request is malformed.")
        statuses = get_store().statuses(user_id, ids[:MAX_STATUS_IDS])
        await websocket.send_json({"type": "statuses", "statuses": statuses})
    else:
        raise ValueError("Unknown frame type.")


def parse_frame(raw: str) -> Dict[str, Any]:
    if len(raw) > MAX_FRAME_CHARS:
        raise ValueError("Frame is too large.")
    try:
        frame = json.loads(raw)
    except (ValueError, RecursionError):
        raise ValueError("Frame is not valid JSON.") from None
    if not isinstance(frame, dict):
        raise ValueError("Frame must be an object.")
    return frame


async def login(websocket: WebSocket) -> Optional[str]:
    """Challenge the browser to prove it holds the private key for its user ID."""
    nonce = secrets.token_hex(32)
    await websocket.send_json({"type": "challenge", "nonce": nonce})
    try:
        frame = parse_frame(await asyncio.wait_for(websocket.receive_text(), timeout=15))
    except (ValueError, KeyError, asyncio.TimeoutError):
        return None
    if frame.get("type") != "login" or not signature_valid(
        frame.get("user"), LOGIN_PREFIX + nonce, frame.get("sig")
    ):
        return None
    return frame["user"]


@router.websocket("/chat/ws")
async def chat_socket(websocket: WebSocket) -> None:
    await websocket.accept()
    user_id = None
    try:
        user_id = await login(websocket)
        if user_id is None:
            await websocket.close(code=CLOSE_LOGIN_FAILED, reason="Login failed")
            return

        previous = connections.get(user_id)
        connections[user_id] = websocket
        if previous is not None:
            try:
                await previous.close(code=CLOSE_REPLACED, reason="Opened elsewhere")
            except RuntimeError:
                pass  # already closed

        await websocket.send_json({"type": "ready"})
        for envelope in get_store().pending_for(user_id):
            await websocket.send_text(envelope)

        while True:
            raw = await websocket.receive_text()
            frame: Dict[str, Any] = {}
            try:
                frame = parse_frame(raw)
                await handle_frame(websocket, user_id, frame)
            except ValueError as exc:
                await websocket.send_json({"type": "error", "ref": frame.get("ref"), "message": str(exc)})
    except (WebSocketDisconnect, RuntimeError, KeyError):
        pass  # disconnected, replaced by a newer connection, or sent a binary frame
    finally:
        if user_id is not None and connections.get(user_id) is websocket:
            del connections[user_id]


def lan_address() -> Optional[str]:
    """This machine's address on the local network, or None when offline."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            # Connecting a UDP socket sends nothing; it only selects a local address
            probe.connect(("192.0.2.1", 9))
            address = probe.getsockname()[0]
        except OSError:
            return None
    return None if address.startswith("127.") else address


@router.get("/chat/config", tags=["Chat"])
def chat_config() -> Dict[str, Any]:
    """Lets a browser on localhost build invite links that work for other machines."""
    return {"lan_address": lan_address(), "max_body_chars": MAX_BODY_CHARS, "demo": chat_demo.demo_enabled()}
