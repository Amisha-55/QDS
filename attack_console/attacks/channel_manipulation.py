"""
Channel Manipulation Attack Wrapper

Invokes the existing research functions from `src/channel_manipulation.py`
to simulate Pauli channel manipulation (bit flip, phase flip)
across the teleportation signature elements.
"""

import os
import sys
from typing import Any, Dict

# Ensure existing research modules in src/ can be imported
SRC_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
if SRC_PATH not in sys.path:
    sys.path.insert(0, SRC_PATH)

from channel_manipulation import manipulate_packet


def prepare_channel_manipulated_packet(
    legitimate_packet: Dict[str, Any],
    private_key: Any,
    attack_type: str = "bit_flip",
) -> Dict[str, Any]:
    """
    Produce a packet whose qubits were disturbed by a Pauli attack
    (bit_flip, phase_flip, or bit_phase_flip) before measurement.

    The classical Ed25519 signature stays valid, but the measurement
    statistics fail quantum verification.
    """
    return manipulate_packet(legitimate_packet, private_key, attack_type)
