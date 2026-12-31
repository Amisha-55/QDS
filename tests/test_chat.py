"""Integration tests for the web chat relay (server/chat.py)."""

import base64
import json
import os
import secrets
import sys

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

ROOT_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_PATH not in sys.path:
    sys.path.insert(0, ROOT_PATH)

from attack_console.web_chat import WebChatAttacker
from server import chat
from server.main import app, security_events


class User:
    """Stands in for a browser: holds the private key and signs."""

    def __init__(self):
        self.key = Ed25519PrivateKey.generate()
        self.id = base64.urlsafe_b64encode(self.key.public_key().public_bytes_raw()).decode().rstrip("=")

    def sign(self, text):
        return base64.b64encode(self.key.sign(text.encode())).decode()

    def login(self, ws):
        nonce = ws.receive_json()["nonce"]
        ws.send_json({"type": "login", "user": self.id, "sig": self.sign(chat.LOGIN_PREFIX + nonce)})
        assert ws.receive_json() == {"type": "ready"}

    def message(self, recipient, body="Hi", **changes):
        fields = {"id": secrets.token_hex(16), "from": self.id, "to": recipient.id, "kind": "text", "at": 1, "body": body}
        data = json.dumps({**fields, **changes})
        return {"type": "send", "ref": "r", "data": data, "sig": self.sign(data)}


def message_id(frame):
    return json.loads(frame["data"])["id"]


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("QDS_CHAT_DB", str(tmp_path / "chat.sqlite3"))
    chat.close_store()
    with TestClient(app) as test_client:
        yield test_client
    chat.close_store()


def connect(client):
    return client.websocket_connect("/chat/ws")


def test_page_and_config_are_served(client):
    page = client.get("/chat/")
    assert page.status_code == 200 and "QDS Chat" in page.text
    assert client.get("/chat").url.path == "/chat/"
    assert client.get("/chat/config").json()["max_body_chars"] == chat.MAX_BODY_CHARS


def test_live_message_and_receipt(client):
    alice, bob = User(), User()
    with connect(client) as a, connect(client) as b:
        alice.login(a)
        bob.login(b)
        frame = alice.message(bob, "Hello 👋")
        a.send_json(frame)

        received = b.receive_json()
        assert (received["data"], received["sig"]) == (frame["data"], frame["sig"])
        assert received["security"]["final_decision"] == "TRUSTED"
        assert received["security"]["quantum_bit_count"] == 64
        assert a.receive_json()["type"] == "ack"

        b.send_json({"type": "received", "id": message_id(frame)})
        assert a.receive_json() == {"type": "delivered", "id": message_id(frame)}
    # Private chats must not appear in the public gateway feed
    assert frame["data"] not in json.dumps(security_events)


def test_offline_messages_survive_a_restart(client):
    alice, bob = User(), User()
    frames = [alice.message(bob, text) for text in ("one", "two")]
    ids = [message_id(f) for f in frames]
    with connect(client) as a:
        alice.login(a)
        for frame in frames:
            a.send_json(frame)
            assert a.receive_json()["type"] == "ack"

    chat.close_store()  # as if the server restarted
    with connect(client) as b:
        bob.login(b)
        assert [message_id(b.receive_json()) for _ in frames] == ids
        b.send_json({"type": "received", "id": ids[0]})
        b.send_json({"type": "status", "ids": []})
        b.receive_json()

    with connect(client) as a:
        alice.login(a)
        a.send_json({"type": "status", "ids": [*ids, "f" * 32]})
        assert a.receive_json()["statuses"] == {ids[0]: "delivered", ids[1]: "sent", "f" * 32: "unknown"}


def test_demo_api_is_off_by_default_and_closed_to_web_pages(client, monkeypatch):
    monkeypatch.delenv("QDS_CHAT_DEMO", raising=False)
    assert client.get("/chat/demo/messages").status_code == 404
    assert client.post("/chat/demo/channel", json={"attack": "bit_flip"}).status_code == 404
    monkeypatch.setenv("QDS_CHAT_DEMO", "1")
    assert client.get("/chat/demo/messages", headers={"Origin": "http://evil.test"}).status_code == 403
    with TestClient(app, client=("192.168.1.9", 5000)) as remote:
        assert remote.get("/chat/demo/messages").status_code == 403


def test_demo_attacks_reach_the_recipient(client, monkeypatch):
    monkeypatch.setenv("QDS_CHAT_DEMO", "1")
    attacker = WebChatAttacker("http://demo", "FAKE")

    def call(path, body=None):
        url = f"/chat/demo/{path}"
        response = client.get(url) if body is None else client.post(url, json=body)
        assert response.status_code == 200
        return response.json()

    monkeypatch.setattr(attacker, "_call", call)
    chat.chat_demo.captured.clear()
    assert attacker.run("forgery") is False  # nothing to capture yet

    alice, bob = User(), User()
    with connect(client) as a, connect(client) as b:
        alice.login(a)
        bob.login(b)
        a.send_json(alice.message(bob, "Genuine"))
        original = b.receive_json()

        assert attacker.run("forgery")
        forged = b.receive_json()
        assert json.loads(forged["data"])["body"] == "FAKE"
        assert not chat.signature_valid(alice.id, forged["data"], forged["sig"])

        assert attacker.run("impersonation")
        fake = b.receive_json()
        assert json.loads(fake["data"])["from"] == alice.id
        assert not chat.signature_valid(alice.id, fake["data"], fake["sig"])

        assert attacker.run("replay")
        copy = b.receive_json()
        assert (copy["data"], copy["sig"]) == (original["data"], original["sig"])

        # Only the next message is disturbed
        call("channel", {"attack": "bit_flip"})
        for valid in (False, True):
            a.send_json(alice.message(bob, "Quantum"))
            assert b.receive_json()["security"]["qds_valid"] is valid


def test_login_requires_the_private_key(client):
    alice, eve = User(), User()
    with connect(client) as ws:
        nonce = ws.receive_json()["nonce"]
        ws.send_json({"type": "login", "user": alice.id, "sig": eve.sign(chat.LOGIN_PREFIX + nonce)})
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == chat.CLOSE_LOGIN_FAILED


def test_forged_and_malformed_messages_are_refused(client):
    alice, bob, eve = User(), User(), User()
    tampered = eve.message(bob)
    tampered["data"] = tampered["data"].replace("Hi", "Yo")
    bad = [
        tampered,
        eve.message(bob, **{"from": alice.id}),
        eve.message(bob, id="../x"),
        eve.message(bob, to="nobody"),
        eve.message(bob, body="   "),
        eve.message(bob, body="a" * (chat.MAX_BODY_CHARS + 1)),
        eve.message(bob, body="\ud800"),
        eve.message(bob, kind="other"),
        {"type": "send", "data": "[]", "sig": ""},
        {"type": "status", "ids": [{}]},
        {"type": "nope"},
        [],
    ]
    with connect(client) as e:
        eve.login(e)
        for frame in bad:
            e.send_json(frame)
            assert e.receive_json()["type"] == "error", frame
        e.send_text("{not json")
        assert e.receive_json()["type"] == "error"
    assert chat.get_store().pending_for(bob.id) == []


def test_same_message_is_relayed_once(client):
    alice, bob, eve = User(), User(), User()
    frame = alice.message(bob)
    with connect(client) as a:
        alice.login(a)
        for _ in range(2):
            a.send_json(frame)
            assert a.receive_json()["type"] == "ack"
    with connect(client) as e:
        eve.login(e)
        e.send_json(frame)  # replay from another account
        assert e.receive_json()["type"] == "error"
        e.send_json(eve.message(bob, id=message_id(frame)))
        assert e.receive_json()["type"] == "error"
        # Only the recipient can clear a queued message
        e.send_json({"type": "received", "id": message_id(frame)})
        e.send_json({"type": "status", "ids": []})
        e.receive_json()
    assert len(chat.get_store().pending_for(bob.id)) == 1


def test_new_connection_replaces_the_old_one(client):
    alice, bob = User(), User()
    with connect(client) as old, connect(client) as new:
        alice.login(old)
        alice.login(new)
        with pytest.raises(WebSocketDisconnect) as closed:
            old.receive_json()
        assert closed.value.code == chat.CLOSE_REPLACED
        new.send_json(alice.message(bob))
        assert new.receive_json()["type"] == "ack"
