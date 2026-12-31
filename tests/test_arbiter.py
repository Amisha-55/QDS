"""
Integration Tests: 3-Party Non-Repudiation Arbiter Protocol
Tests dispute resolution between Alice (Signer), Bob (Receiver), and Charlie (Arbiter).
"""

import base64
import os
import sys
import pytest

SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from arbiter_protocol import QDSArbiterProtocol
from classical_signature import sign_data
from secure_packet import canonical_json


def test_arbiter_upheld_valid_signature():
    """Valid signature submitted by Bob must be upheld by Arbiter Charlie."""
    protocol = QDSArbiterProtocol(channel_noise=0.02)
    sim = protocol.simulate_dispute_scenario("CONFIRMED_COMMERCIAL_TRANSACTION")
    
    assert sim["bob_verification"]["decision"] == "ACCEPTED"
    assert sim["charlie_arbitration"]["ruling"] == "UPHELD_VALID_SIGNATURE"
    assert sim["non_repudiation_guaranteed"] is True
    assert sim["charlie_arbitration"]["repudiation_probability_bound"] <= 1.0


def test_arbiter_dual_threshold_invariance():
    """Arbiter threshold s_a must be strictly greater than Bob's threshold s_v."""
    protocol = QDSArbiterProtocol(channel_noise=0.03, safety_margin=0.08)
    assert protocol.s_v < protocol.s_a
    assert protocol.s_a < 0.50


def _set_error(protocol, packet, error):
    """Rewrite the measurement counts to a given error rate and re-sign."""
    for element in packet["payload"]["qds_signature"]["quantum_signature"]["elements"]:
        wrong = int(1000 * error)
        bit = element["bit"]
        element["measurement_results"] = {str(bit): 1000 - wrong, str(1 - bit): wrong}
    signature = sign_data(protocol.suite.priv_key, canonical_json(packet["payload"]))
    packet["classical_signature"] = base64.b64encode(signature).decode("ascii")
    return packet


@pytest.mark.parametrize("error, bob, charlie", [
    (0.05, "ACCEPTED", "UPHELD_VALID_SIGNATURE"),
    (0.15, "REJECTED", "UPHELD_VALID_SIGNATURE"),
    (0.30, "REJECTED", "REJECTED_UNVERIFIABLE"),
])
def test_arbiter_uses_measured_error(error, bob, charlie):
    """Bob and Charlie must apply their thresholds (0.10 / 0.18) to the real error."""
    protocol = QDSArbiterProtocol(channel_noise=0.02)
    packet = _set_error(protocol, protocol.alice_signs_and_transmits("DEAL"), error)

    transcript = protocol.bob_verifies(packet)
    assert transcript["bob_error"] == pytest.approx(error)
    assert transcript["decision"] == bob
    assert protocol.charlie_arbitrates(transcript)["ruling"] == charlie
