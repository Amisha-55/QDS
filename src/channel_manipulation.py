import base64
from copy import deepcopy

from qiskit import QuantumCircuit
from qiskit_aer import AerSimulator

from classical_signature import sign_data
from secure_packet import canonical_json


def prepare_state(qc, state, bit=0):
    """
    Prepare a Pauli eigenstate. bit=1 selects the orthogonal state.

    Z basis:
        |0>

    X basis:
        |+>

    Y basis:
        |+i>
    """

    if bit == 1:
        qc.x(0)

    if state == "Z":
        pass

    elif state == "X":
        qc.h(0)

    elif state == "Y":
        qc.h(0)
        qc.s(0)

    else:
        raise ValueError("State must be Z, X, or Y")


def apply_attack(qc, attack):
    """Apply a simulated Pauli channel manipulation."""

    if attack == "bit_flip":
        qc.x(0)

    elif attack == "phase_flip":
        qc.z(0)

    elif attack == "bit_phase_flip":
        qc.y(0)

    elif attack is None:
        pass

    else:
        raise ValueError("Unknown attack")


def measure_in_basis(qc, basis):
    """Perform projective measurement in X, Y, or Z basis."""

    if basis == "X":
        qc.h(0)

    elif basis == "Y":
        qc.sdg(0)
        qc.h(0)

    elif basis == "Z":
        pass

    else:
        raise ValueError("Basis must be X, Y, or Z")

    qc.measure(0, 0)


def run_experiment(state, attack=None, measurement_basis=None, shots=1000, bit=0):

    qc = QuantumCircuit(1, 1)

    prepare_state(qc, state, bit)

    apply_attack(qc, attack)

    if measurement_basis is None:
        measurement_basis = state

    measure_in_basis(qc, measurement_basis)

    simulator = AerSimulator()

    result = simulator.run(
        qc,
        shots=shots
    ).result()

    return result.get_counts()


def probabilities(counts, shots=1000):

    p0 = counts.get("0", 0) / shots
    p1 = counts.get("1", 0) / shots

    return p0, p1


def disturb_quantum_signature(quantum_sig, attack="bit_flip"):
    """
    Re-measure every element of a quantum signature, in place, after a Pauli
    attack on its qubit. Each element keeps its own basis and bit.

    A Pauli operator leaves its own eigenstates unchanged, so about 1/3 of the
    randomly chosen bases show no error.
    """
    elements = quantum_sig["elements"]

    for element in elements:
        shots = element["shots"]
        counts = run_experiment(
            state=element["basis"],
            attack=attack,
            shots=shots,
            bit=element["bit"],
        )
        element["measurement_results"] = counts
        element["correct_shots"] = counts.get(str(element["bit"]), 0)
        element["accuracy"] = element["correct_shots"] / shots

    quantum_sig["overall_accuracy"] = (
        sum(e["correct_shots"] for e in elements)
        / sum(e["shots"] for e in elements)
    )


def manipulate_packet(packet, private_key, attack="bit_flip"):
    """
    Return a copy of a packet whose qubits were disturbed by a Pauli attack
    before measurement.

    The packet is signed again with the signer's key: this models a disturbance
    of the quantum channel, not tampering with the finished packet.
    """
    manipulated = deepcopy(packet)
    disturb_quantum_signature(
        manipulated["payload"]["qds_signature"]["quantum_signature"], attack
    )

    manipulated["classical_signature"] = base64.b64encode(
        sign_data(private_key, canonical_json(manipulated["payload"]))
    ).decode("ascii")

    return manipulated


if __name__ == "__main__":

    print("========================================")
    print("  PAULI EIGENSTATE CHANNEL EXPERIMENT")
    print("========================================")

    states = ["Z", "X", "Y"]
    attacks = [None, "bit_flip", "phase_flip", "bit_phase_flip"]


    for state in states:

        print(f"\n{'=' * 40}")
        print(f"STATE: {state}-EIGENSTATE")
        print(f"{'=' * 40}")

        for attack in attacks:

            name = "LEGITIMATE" if attack is None else attack.upper()

            counts = run_experiment(
                state=state,
                attack=attack,
                measurement_basis=state
            )

            p0, p1 = probabilities(counts)

            print(f"\n{name}")
            print("Measurement:", counts)
            print(f"P(0): {p0:.3f}")
            print(f"P(1): {p1:.3f}")
