"""
Attack demonstrations for the web chat. Off unless QDS_CHAT_DEMO=1.

Gives the attack console the position of an attacker on the network path: it can
see messages, send altered ones to a recipient, and disturb the next message's
simulated qubits. The endpoints only answer programs on this computer.
"""

import json
import os
from collections import deque
from typing import Any, Deque, Dict, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

LOOPBACK = {"127.0.0.1", "::1", "testclient"}

captured: Deque[Dict[str, Any]] = deque(maxlen=50)
_sequence = 0
_armed_attack: Optional[str] = None


def demo_enabled() -> bool:
    return os.getenv("QDS_CHAT_DEMO") == "1"


def capture(envelope: Dict[str, Any]) -> None:
    """Remember a relayed message, in demo mode only."""
    global _sequence
    if demo_enabled():
        _sequence += 1
        captured.append({"seq": _sequence, **envelope})


def take_armed_attack() -> Optional[str]:
    """Return the channel attack for the next message, once."""
    global _armed_attack
    attack, _armed_attack = _armed_attack, None
    return attack if demo_enabled() else None


def require_local_demo(request: Request) -> None:
    if not demo_enabled():
        raise HTTPException(404)
    # Browsers send Origin on cross-site requests; no web page may use this API
    if request.client is None or request.client.host not in LOOPBACK or "origin" in request.headers:
        raise HTTPException(403, "Demo attacks can only be run from the server's computer.")


class Envelope(BaseModel):
    data: str
    sig: str


class ChannelAttack(BaseModel):
    attack: Literal["bit_flip", "phase_flip", "bit_phase_flip"]


router = APIRouter(prefix="/chat/demo", dependencies=[Depends(require_local_demo)], include_in_schema=False)


@router.get("/messages")
async def list_messages() -> Dict[str, Any]:
    return {"messages": list(captured)}


@router.post("/inject")
async def inject(envelope: Envelope) -> Dict[str, bool]:
    """Deliver an envelope without the relay's checks."""
    from server.chat import connections, send_to  # chat imports this module

    try:
        recipient = json.loads(envelope.data)["to"]
    except (ValueError, KeyError, TypeError):
        raise HTTPException(422, "Envelope has no recipient.") from None
    online = isinstance(recipient, str) and recipient in connections
    if online:
        await send_to(recipient, json.dumps({"type": "message", "security": None, **envelope.model_dump()}))
    return {"delivered": online}


@router.post("/channel")
async def arm_channel_attack(request: ChannelAttack) -> Dict[str, str]:
    """Disturb the qubits of the next chat message."""
    global _armed_attack
    _armed_attack = request.attack
    return {"armed": request.attack}
