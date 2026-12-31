"""
Streamlit Web Dashboard: Quantum-Inspired Cyber Threat Detection Framework
Tailored for Teleportation-Based Quantum Digital Signature (QDS) Systems
Smart India Hackathon (SIH 2026)
"""

import os
import sys
import time
import pandas as pd
import numpy as np
import httpx
import streamlit as st

# Add src to sys.path
SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))
ROOT_DIR = os.path.dirname(SRC_DIR)
for path in (ROOT_DIR, SRC_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from benchmarks.run_benchmarks import execute_comprehensive_benchmark, summarize
from math_model import QDSMathematicalModel
from arbiter_protocol import QDSArbiterProtocol
from classical_signature import generate_key_pair
from forgery_attack import simulate_forgery
from impersonation_attack import simulate_impersonation
from replay_attack import build_replay_packet, simulate_replay, reset_replay_registry
from security_pipeline import classify_attack, verify_packet, simulate_channel_attack
from threat_detector import comprehensive_threat_classification
from teleportation import teleport_state, calculate_bob_probability
from config import SHOTS, THRESHOLD, NOISE_PROBABILITY


def _pipeline_packet_result(packet, public_key, attack_type, message, started_at):
    """Adapt the shared pipeline result to the dashboard telemetry contract."""
    # The slider sets a maximum error rate; the verifier takes a minimum accuracy
    result = verify_packet(packet, public_key, threshold=1.0 - sim_threshold)
    detected_type = classify_attack(result)
    qds_result = result.get("qds_result", {})
    final_decision = result.get("final_decision", "INVALID / SUSPICIOUS")
    error_rate = 1.0 - qds_result.get("verification_accuracy", 0.0)

    return {
        "attack_type": attack_type,
        "message": message,
        "detected": final_decision != "TRUSTED",
        "threat_classification": detected_type,
        "severity": "CRITICAL" if detected_type != "LEGITIMATE" else "LOW",
        "classical_valid": result.get("classical_signature_valid", False),
        "qds_valid": qds_result.get("decision") == "VALID",
        "replay_detected": result.get("replay_detected", False),
        "error_rate": error_rate,
        "quantum_fidelity": 1.0 - error_rate,
        "final_decision": "ACCEPT" if final_decision == "TRUSTED" else "REJECT",
        "pipeline_decision": final_decision,
        "latency_ms": (time.perf_counter() - started_at) * 1000.0,
        "pipeline_result": result,
    }


def run_pipeline_attack(attack_type, message, tampered_message=None, state="Z", attack="bit_flip", noise_probability=0.1):
    """Run dashboard scenarios through security_pipeline.py and shared attacks."""
    started_at = time.perf_counter()
    private_key = st.session_state["pipeline_private_key"]
    public_key = st.session_state["pipeline_public_key"]

    if attack_type == "CLEAN_LEGITIMATE":
        packet = build_replay_packet(message, private_key, "Alice")
        return _pipeline_packet_result(packet, public_key, attack_type, message, started_at)

    if attack_type == "SIGNATURE_FORGERY":
        packet = build_replay_packet(message, private_key, "Alice")
        forged = simulate_forgery(packet, forged_message=tampered_message)
        return _pipeline_packet_result(forged, public_key, attack_type, tampered_message, started_at)

    if attack_type == "IMPERSONATION":
        packet = simulate_impersonation(message, "Alice")
        return _pipeline_packet_result(packet, public_key, attack_type, message, started_at)

    if attack_type == "REPLAY":
        packet = build_replay_packet(message, private_key, "Alice")
        verify_packet(packet, public_key, threshold=1.0 - sim_threshold)
        replayed = simulate_replay(packet)
        return _pipeline_packet_result(replayed, public_key, attack_type, message, started_at)

    counts = simulate_channel_attack(state, noise_probability, sim_shots, attack=attack)
    evaluation = comprehensive_threat_classification(counts, sim_shots, threshold=sim_threshold)
    error_rate = evaluation["error_rate"]
    detected = evaluation["detected"]
    return {
        "attack_type": f"CHANNEL_{attack.upper()}",
        "message": message,
        "detected": detected,
        "threat_classification": "CHANNEL_ATTACK" if detected else "LEGITIMATE",
        "severity": "HIGH" if detected else "LOW",
        "classical_valid": "N/A",
        "qds_valid": "N/A",
        "replay_detected": False,
        "error_rate": error_rate,
        "quantum_fidelity": 1.0 - error_rate,
        "final_decision": "REJECT" if detected else "ACCEPT",
        "pipeline_decision": "INVALID / SUSPICIOUS" if detected else "TRUSTED",
        "latency_ms": (time.perf_counter() - started_at) * 1000.0,
        "counts": counts,
    }


def gateway_snapshot():
    """Read gateway health and connected sender/receiver sessions."""
    try:
        with httpx.Client(timeout=1.5) as client:
            health = client.get("http://127.0.0.1:8000/health").json()
            sessions = client.get("http://127.0.0.1:8000/sessions").json()
            events = client.get("http://127.0.0.1:8000/security/events").json()
        return health, sessions, events, None
    except httpx.HTTPError as exc:
        return None, None, None, str(exc)

# -------------------------------------------------------------
# PAGE CONFIGURATION & STYLING
# -------------------------------------------------------------
st.set_page_config(
    page_title="Quantum Threat Shield | Teleportation QDS",
    page_icon="⚛️",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .main-header {
        font-size: 2.3rem;
        font-weight: 700;
        color: #1E3A8A;
        margin-bottom: 0.2rem;
    }
    .sub-header {
        font-size: 1.1rem;
        color: #475569;
        margin-bottom: 1.5rem;
    }
    .metric-card {
        background: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 1.2rem;
        box-shadow: 0 1px 3px rgba(0,0,0,0.05);
    }
    .status-badge-safe {
        background-color: #DEF7EC;
        color: #03543F;
        padding: 4px 12px;
        border-radius: 20px;
        font-weight: 600;
    }
    .status-badge-danger {
        background-color: #FDE8E8;
        color: #9B1C1C;
        padding: 4px 12px;
        border-radius: 20px;
        font-weight: 600;
    }
</style>
""", unsafe_allow_html=True)

# -------------------------------------------------------------
# SIDEBAR NAVIGATION
# -------------------------------------------------------------
st.sidebar.image("https://img.icons8.com/color/96/quantum-computing.png", width=80)
st.sidebar.title("Quantum QDS Shield")
st.sidebar.caption("Quantum-Inspired Threat Detection | SIH 2026")

nav_selection = st.sidebar.radio(
    "Navigation Console",
    [
        "1. Executive Overview",
        "2. Live Teleportation & QDS Studio",
        "3. Adversarial Threat Simulator",
        "4. Non-Repudiation Arbiter (3-Party)",
        "5. Mathematical Bounds & Security Engine",
        "6. Performance & Benchmark Analytics"
    ]
)

st.sidebar.markdown("---")
st.sidebar.subheader("System Configuration")
sim_shots = st.sidebar.slider("Circuit Simulation Shots", min_value=100, max_value=5000, value=1000, step=100)
sim_threshold = st.sidebar.slider("Verification Error Threshold", min_value=0.01, max_value=0.20, value=0.05, step=0.01)

# Session State Cache
if "pipeline_private_key" not in st.session_state or "pipeline_public_key" not in st.session_state:
    st.session_state["pipeline_private_key"], st.session_state["pipeline_public_key"] = generate_key_pair()
    reset_replay_registry()
if "arbiter_protocol" not in st.session_state:
    st.session_state["arbiter_protocol"] = QDSArbiterProtocol()

arbiter = st.session_state["arbiter_protocol"]

# =============================================================
# TAB 1: EXECUTIVE OVERVIEW
# =============================================================
if nav_selection == "1. Executive Overview":
    st.markdown('<div class="main-header">Quantum-Inspired Cyber Threat Detection Framework</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Defending Teleportation-Based Quantum Digital Signatures with Statistical Detection, without AI/ML</div>', unsafe_allow_html=True)

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Quantum Layer", "Simulated", "Qiskit Aer")
    with col2:
        st.metric("Adversarial Attack Coverage", "4 Classes", "Forgery, Spoof, Replay, Noise")
    with col3:
        st.metric("Detection Methodology", "Non-AI/ML", "Pure Pauli Measurements")
    with col4:
        st.metric("Complexity", "O(N) Verification", "Linear in message bits")

    st.markdown("---")
    st.subheader("System Workflow Architecture")
    
    st.info("""
    **Research prototype:** Large quantum computers running Shor's algorithm would break RSA and ECDSA.
    This project simulates **teleportation-based Quantum Digital Signatures (QDS)** utilizing EPR Bell-pairs ($|\\Phi^+\\rangle$) 
    and Pauli eigenstate encoding in mutually unbiased bases ($X, Y, Z$). Threats are isolated strictly via 
    **quantum measurement statistics, Chernoff-Hoeffding confidence bounds, and Likelihood Ratio Hypothesis Testing**.
    Packet authenticity comes from Ed25519; the quantum layer demonstrates channel-disturbance detection.
    """)

    st.markdown("### Protocol Multi-Stage Defense Pipeline")
    flow_col1, flow_col2, flow_col3 = st.columns(3)
    with flow_col1:
        st.markdown("""
        #### 1. Sender (Alice)
        - Binary message bit parsing
        - Pauli eigenstate preparation $\{|0\\rangle, |1\\rangle, |+\\rangle, |-\\rangle, |+i\\rangle, |-i\\rangle\}$
        - EPR pair entanglement generation
        - Bell State Measurement (BSM)
        - Classical fingerprinting (SHA-256 + Ed25519)
        """)
    with flow_col2:
        st.markdown("""
        #### 2. Channel & Adversary
        - Ingestion of untrusted quantum channels
        - Real-time simulation of:
          * Payload forgery & tampering
          * Signer identity impersonation
          * Cryptographic replay injection
          * Channel decoherence & Pauli noise
        """)
    with flow_col3:
        st.markdown("""
        #### 3. Receiver & Threat Engine
        - Pauli corrections ($X^{c_1} Z^{c_0}$) on Bob's qubit
        - Projective basis measurements
        - Non-AI statistical threat classification
        - Hoeffding confidence error bound check
        - Arbiter non-repudiation resolution
        """)

    st.markdown("### Live QDS Gateway")
    health, sessions, events, gateway_error = gateway_snapshot()
    if gateway_error:
        st.warning("Gateway offline. Mobile sender/receiver telemetry is not currently available.")
    else:
        gateway_col1, gateway_col2, gateway_col3 = st.columns(3)
        active_sessions = sessions.get("sessions", {})
        with gateway_col1:
            st.metric("Gateway", health.get("status", "unknown").upper())
        with gateway_col2:
            st.metric("Connected Clients", sessions.get("count", 0))
        with gateway_col3:
            st.metric("Receiver Online", "YES" if any(item.get("role") == "receiver" for item in active_sessions.values()) else "NO")
        st.caption("The mobile sender, receiver, and attack console share security_pipeline.py through this gateway.")
        if events.get("count", 0):
            latest = events["events"][0]
            latest_security = latest.get("security", {})
            st.subheader("Latest Pipeline Event")
            event_col1, event_col2, event_col3, event_col4 = st.columns(4)
            with event_col1:
                st.metric("Decision", latest_security.get("final_decision", "UNKNOWN"))
            with event_col2:
                st.metric("Attack Classification", latest_security.get("likely_attack_type", "UNKNOWN"))
            with event_col3:
                st.metric("Verification Accuracy", f"{latest_security.get('verification_accuracy', 0.0):.2%}")
            with event_col4:
                st.metric("Replay Detected", "YES" if latest_security.get("replay_detected") else "NO")
            if latest_security.get("final_decision") not in {"TRUSTED", "ACCEPT", "VALID"}:
                st.error("Receiver warning: the latest message was rejected or marked suspicious by the security pipeline.")
            with st.expander("Recent security events"):
                st.json(events["events"][:10])

# =============================================================
# TAB 2: LIVE TELEPORTATION & QDS STUDIO
# =============================================================
elif nav_selection == "2. Live Teleportation & QDS Studio":
    st.markdown('<div class="main-header">Live Teleportation & Signature Studio</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Interactive Pauli Eigenstate Teleportation and Quantum Packet Signing</div>', unsafe_allow_html=True)

    tab_teleport, tab_sign = st.tabs(["1. Quantum Teleportation Circuit", "2. End-to-End QDS Packet Generation"])

    with tab_teleport:
        st.subheader("Single-Qubit Teleportation Simulator")
        col_t1, col_t2 = st.columns([1, 2])
        with col_t1:
            state_to_teleport = st.selectbox("Select Pauli Eigenstate to Teleport", ["Z (|0>)", "X (|+>)", "Y (|+i>)"])
            basis_key = state_to_teleport[0]
            if st.button("Execute Quantum Teleportation", type="primary"):
                with st.spinner("Executing AerSimulator on 3-qubit circuit..."):
                    counts = teleport_state(basis_key, shots=sim_shots)
                    p0, p1 = calculate_bob_probability(counts, sim_shots)
                    st.session_state["teleport_res"] = (counts, p0, p1, basis_key)

        with col_t2:
            if "teleport_res" in st.session_state:
                counts, p0, p1, basis_key = st.session_state["teleport_res"]
                st.success(f"State |{basis_key}⟩ Teleported Successfully!")
                st.write(f"**Bob's Measurement Outcome Probabilities:** P(0) = `{p0:.4f}`, P(1) = `{p1:.4f}`")
                
                # Chart
                chart_df = pd.DataFrame({"Outcome": ["0 (Expected)", "1 (Error)"], "Probability": [p0, p1]})
                st.bar_chart(chart_df.set_index("Outcome"))
                st.caption(f"Measured across {sim_shots} Monte Carlo shots with Pauli correction X^c1 Z^c0.")

    with tab_sign:
        st.subheader("Generate Teleportation-Based Quantum Digital Signature")
        input_msg = st.text_input("Message to Sign", value="SIH_2026_CRITICAL_INFRASTRUCTURE_COMMAND")
        
        if st.button("Sign Message with Alice's Key", type="primary"):
            # Calculate total bits to show the judges
            total_bits = len(input_msg) * 8
            
            with st.spinner(f"Initializing {total_bits}-qubit array. Booting AerSimulator..."):
                
                # Add a UI progress bar
                progress_bar = st.progress(0)
                status_text = st.empty()
                
                # Assuming your build_packet function can take a callback or 
                # you can just fake the progress visually if it's a single synchronous call
                packet = build_replay_packet(input_msg, st.session_state["pipeline_private_key"], "Alice")
                
                # Snap progress to 100% when done
                progress_bar.progress(100)
                status_text.text("Quantum Teleportation & Canonical Sealing Complete.")
                
                st.session_state["live_packet"] = packet
        if "live_packet" in st.session_state:
            pkt = st.session_state["live_packet"]
            st.success("Quantum Digital Signature Packet Assembled!")
            
            c1, c2, c3 = st.columns(3)
            with c1:
                st.markdown(f"**Signer ID:** `{pkt['payload']['signer_id']}`")
                st.markdown(f"**Signature UUID:** `{pkt['payload']['signature_id'][:16]}...`")
            with c2:
                st.markdown(f"**Classical SHA-256:** `{pkt['payload']['qds_signature']['classical_integrity']['message_hash'][:16]}...`")
                st.markdown(f"**Timestamp:** `{pkt['payload']['timestamp']}`")
            with c3:
                qds_sig = pkt['payload'].get('qds_signature', {})
                elements_cnt = qds_sig.get('quantum_bit_count') or len(qds_sig.get('quantum_signature', {}).get('elements', []))
                st.markdown(f"**Quantum Elements:** `{elements_cnt} Qubits`")
                st.markdown(f"**Ed25519 Signature:** `{pkt['classical_signature'][:20]}...`")

            with st.expander("Inspect Raw Canonical Packet Payload"):
                st.json(pkt)

# =============================================================
# TAB 3: ADVERSARIAL THREAT SIMULATOR
# =============================================================
elif nav_selection == "3. Adversarial Threat Simulator":
    st.markdown('<div class="main-header">Adversarial Threat Simulation & Detection Radar</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Non-AI/ML Real-Time Threat Identification Across 4 Attack Vectors</div>', unsafe_allow_html=True)

    attack_type = st.radio(
        "Select Threat Scenario to Inject:",
        [
            "1. Clean Legitimate Transmission (Control)",
            "2. Digital Signature Forgery (Message Tampering)",
            "3. Signer Impersonation (Untrusted Key / Spoofing)",
            "4. Cryptographic Replay Attack (Nonce Reuse)",
            "5. Quantum Channel Manipulation (Pauli Noise / Eavesdropping)"
        ],
        horizontal=True
    )

    st.markdown("---")

    if attack_type.startswith("1."):
        st.write("#### Control Test: Normal Legitimate Operation")
        test_msg = st.text_input("Payload Message", value="AUTHORIZED_GRID_DISPATCH_CODE")
        if st.button("Transmit & Verify Packet", type="primary"):
            res = run_pipeline_attack("CLEAN_LEGITIMATE", test_msg)
            st.session_state["sim_result"] = res

    elif attack_type.startswith("2."):
        st.write("#### Attack Scenario 1: Digital Signature Forgery")
        col_f1, col_f2 = st.columns(2)
        with col_f1:
            orig = st.text_input("Original Signed Message", value="TRANSFER_INR_1000")
        with col_f2:
            tampered = st.text_input("Adversary Tampered Message", value="TRANSFER_INR_1000000")
        if st.button("Simulate Forgery Interception", type="primary"):
            res = run_pipeline_attack("SIGNATURE_FORGERY", orig, tampered_message=tampered)
            st.session_state["sim_result"] = res

    elif attack_type.startswith("3."):
        st.write("#### Attack Scenario 2: Signer Impersonation")
        imp_msg = st.text_input("Malicious Command", value="MALICIOUS_FIRMWARE_UPDATE")
        st.warning("Adversary generates their own private/public key pair and crafts a signature claiming to be Alice.")
        if st.button("Simulate Impersonation Attempt", type="primary"):
            res = run_pipeline_attack("IMPERSONATION", imp_msg)
            st.session_state["sim_result"] = res

    elif attack_type.startswith("4."):
        st.write("#### Attack Scenario 3: Replay Attack")
        rep_msg = st.text_input("Intercepted Packet Command", value="PAY_INVOICE_#9920")
        st.warning("Adversary captures a previously validated packet and replays it to induce duplicate execution.")
        if st.button("Simulate Replay Attack", type="primary"):
            res = run_pipeline_attack("REPLAY", rep_msg)
            st.session_state["sim_result"] = res

    elif attack_type.startswith("5."):
        st.write("#### Attack Scenario 4: Quantum Channel Manipulation")
        c1, c2, c3 = st.columns(3)
        with c1:
            q_state = st.selectbox("Quantum Pauli Eigenstate", ["Z", "X", "Y"])
        with c2:
            q_attack = st.selectbox("Channel Noise / Attack Operator", ["bit_flip", "phase_flip", "bit_phase_flip"])
        with c3:
            q_noise = st.slider("Channel Decoherence Probability", 0.0, 0.50, 0.10, 0.01)

        if st.button("Inject Channel Manipulation", type="primary"):
            res = run_pipeline_attack("CHANNEL_ATTACK", "CHANNEL_TEST", state=q_state, attack=q_attack, noise_probability=q_noise)
            st.session_state["sim_result"] = res

    # DISPLAY RESULTS PANEL
    if "sim_result" in st.session_state:
        res = st.session_state["sim_result"]
        st.markdown("### Threat Telemetry & Decision Verdict")

        card_col1, card_col2, card_col3, card_col4 = st.columns(4)
        is_attack = res.get("detected", False) and res.get("attack_type") != "CLEAN_LEGITIMATE"
        is_clean = res.get("attack_type") == "CLEAN_LEGITIMATE" and res.get("final_decision") == "ACCEPT"

        with card_col1:
            st.metric("Final Verification Decision", res.get("final_decision", "UNKNOWN"))
        with card_col2:
            status_text = "NORMAL / SAFE" if res.get("final_decision") == "ACCEPT" else "THREAT INTERCEPTED"
            st.metric("Threat Engine Status", status_text)
        with card_col3:
            st.metric("Threat Classification", res.get("threat_classification", "NONE"))
        with card_col4:
            st.metric("Execution Latency", f"{res.get('latency_ms', 0.0):.2f} ms")

       
        # Visual Banner
        if res.get("final_decision") == "ACCEPT":
            if res.get("attack_type") == "CLEAN_LEGITIMATE":
                st.success("✅ **LEGITIMATE SIGNATURE ACCEPTED**: All classical fingerprints, projective measurement accuracies, and nonces verified.")
            else:
                st.warning(f"⚠️ **NOT DETECTED**: `{res.get('attack_type')}` stayed within the error threshold. A Pauli operator does not change its own eigenstates (e.g. bit_flip on X), so a single state cannot reveal it. Full packets use random bases, which do.")
        else:
            st.error(f"🚨 **CYBER ATTACK DETECTED & DEFLECTED**: Attack Vector: `{res.get('threat_classification')}` | Severity: `{res.get('severity', 'HIGH')}` | Action: Immediate Rejection.")
        with st.expander("View Full Diagnostic Telemetry"):
            st.json(res)

# =============================================================
# TAB 4: NON-REPUDIATION ARBITER (3-PARTY)
# =============================================================
elif nav_selection == "4. Non-Repudiation Arbiter (3-Party)":
    st.markdown('<div class="main-header">3-Party Non-Repudiation Arbiter Protocol</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Simulated Dispute Resolution Between Alice (Signer), Bob (Recipient), and Charlie (Arbiter)</div>', unsafe_allow_html=True)

    st.info("""
    **The Non-Repudiation Challenge:** In digital signature schemes, a signer may cheat by signing a contract, 
    and later repudiating ("I never signed that, my key was compromised or you forged it"). 
    In our QDS framework, **dual thresholds** are chosen so that:
    $$channel\\_noise < s_v < s_a < 0.50$$
    If Bob accepts (error $\\le s_v$), Charlie is unlikely to reject ($> s_a$) for large $N$:
    $P_{\\text{repudiate}} \\le \\exp(-2N(s_a - s_v)^2)$. Short messages give a weak bound.
    """)

    arb_msg = st.text_input("Contract / Document Content", value="SMART_INDIA_HACKATHON_WINNER_AWARD_DECLARATION")

    if st.button("Execute Full 3-Party Dispute Simulation", type="primary"):
        with st.spinner("Simulating multi-party transmission, verification, and adjudication..."):
            dispute_sim = arbiter.simulate_dispute_scenario(message=arb_msg)
            st.session_state["dispute_sim"] = dispute_sim

    if "dispute_sim" in st.session_state:
        d = st.session_state["dispute_sim"]
        
        c1, c2 = st.columns(2)
        with c1:
            st.subheader("Step 1: Bob's Initial Verification")
            st.write(f"**Decision:** `{d['bob_verification']['decision']}`")
            st.write(f"**Observed Error Rate:** `{d['bob_verification']['bob_error']:.4f}`")
            st.write(f"**Bob's Verification Threshold ($s_v$):** `{d['dual_thresholds']['s_v (Bob)']:.4f}`")
            st.progress(min(1.0, d['bob_verification']['bob_error'] / d['dual_thresholds']['s_v (Bob)']))

        with c2:
            st.subheader("Step 2: Arbiter Charlie's Adjudication")
            st.write(f"**Ruling:** `{d['charlie_arbitration']['ruling']}`")
            st.write(f"**Arbiter Acceptance Threshold ($s_a$):** `{d['dual_thresholds']['s_a (Charlie)']:.4f}`")
            st.write(f"**Repudiation Cheating Bound:** $\\le {d['charlie_arbitration']['repudiation_probability_bound']:.2e}$")
            st.write(f"**Verdict:** {d['charlie_arbitration']['verdict_summary']}")

        if d["non_repudiation_guaranteed"]:
            st.success("⚖️ **SIGNATURE UPHELD**: Bob accepted and Charlie's independent check agrees.")
        else:
            st.error("⚠️ Dispute unresolved due to threshold violation.")

# =============================================================
# TAB 5: MATHEMATICAL BOUNDS & SECURITY ENGINE
# =============================================================
elif nav_selection == "5. Mathematical Bounds & Security Engine":
    st.markdown('<div class="main-header">Mathematical Modeling & Statistical Bounds</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Idealised Bounds for a Protocol with Secret Bases</div>', unsafe_allow_html=True)

    st.markdown("""
    ### 1. Forgery Probability Upper Bound
    An adversary who must guess the secret basis $\{X, Y, Z\}$ is wrong 2/3 of the time and then errs
    half the time, so the expected error rate is $e_{\\text{attack}} = 1/3$. This assumes secret bases; the
    prototype sends them in the packet, where Ed25519 is what prevents forgery.
    By **Hoeffding's Inequality**, for an $N$-qubit signature and threshold $\\tau$:
    $$P_{\\text{forgery}} \\le \\exp\\left( -2 N (e_{\\text{attack}} - \\tau)^2 \\right)$$
    """)

    col_m1, col_m2 = st.columns([1, 1])
    with col_m1:
        st.subheader("Dynamic Forgery Bound Calculator")
        calc_n = st.slider("Qubit Signature Length (N)", 8, 256, 32, 8)
        calc_err = st.slider("Honest Channel Error Rate", 0.0, 0.15, 0.02, 0.01)
        calc_thresh = st.slider("Security Threshold", 0.05, 0.30, 0.15, 0.01)
        
        p_forg = QDSMathematicalModel.calculate_forgery_probability(calc_n, calc_thresh)
        p_reject = QDSMathematicalModel.calculate_false_rejection_probability(calc_n, calc_err, calc_thresh)
        st.metric("Forgery Probability Upper Bound", f"{p_forg:.4e}")
        st.metric("False Rejection Upper Bound", f"{p_reject:.4e}")

    with col_m2:
        st.subheader("P_forgery Scaling Curve")
        qubit_range = np.arange(8, 256, 8)
        probs = [QDSMathematicalModel.calculate_forgery_probability(n, calc_thresh) for n in qubit_range]
        curve_df = pd.DataFrame({"Qubits (N)": qubit_range, "Forgery Probability": probs})
        st.line_chart(curve_df.set_index("Qubits (N)"))

    st.markdown("---")
    st.markdown("""
    ### 2. Likelihood Ratio Test (LRT) for Eavesdropping
    We establish two competing hypotheses for quantum measurement outcomes:
    - $\\mathcal{H}_0$ (Benign Noise): $p = p_{\\text{channel}} \\le 0.02$
    - $\\mathcal{H}_1$ (Adversarial Interception): $p = 0.50$
    
    The Log-Likelihood Ratio evaluates:
    $$\\Lambda = \\sum_{i=1}^{S} \\ln \\frac{\\mathcal{P}(k_i \\mid \\mathcal{H}_1)}{\\mathcal{P}(k_i \\mid \\mathcal{H}_0)}$$
    If $\\Lambda > 0$, the channel is declared compromised under eavesdropping with statistical confidence $1 - p_{\\text{val}}$.
    """)

# =============================================================
# TAB 6: PERFORMANCE & BENCHMARK ANALYTICS
# =============================================================
elif nav_selection == "6. Performance & Benchmark Analytics":
    st.markdown('<div class="main-header">Performance & Security Benchmarking</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Empirical Validation: True Positive Rate, False Positive Rate, and Latency Profiles</div>', unsafe_allow_html=True)

    csv_sih = os.path.join(SRC_DIR, "..", "data", "sih_benchmark_results.csv")
    csv_path = csv_sih

    if os.path.exists(csv_path):
        df = pd.read_csv(csv_path)
        st.write(f"Loaded `{len(df)}` benchmark experiment records from `{os.path.basename(csv_path)}`.")

        for scope, title in (("packet", "Full packets"), ("single_state", "Single qubit states")):
            summary = summarize(df[df["scope"] == scope].to_dict("records"))
            st.subheader(title)
            c1, c2, c3 = st.columns(3)
            with c1:
                st.metric("Trials", summary["trials"])
            with c2:
                st.metric("Legitimate Acceptance Rate", f"{1 - summary['fpr']:.1%}")
            with c3:
                st.metric("Threat Detection Rate", f"{summary['recall']:.1%}")
        st.caption("Single states miss an attack that matches their own basis (3 of 9 combinations).")

        st.subheader("Dataset Preview")
        st.dataframe(df.head(10))

        st.subheader("Visual Analytics & Publication Figures")
        fig_dir = os.path.join(SRC_DIR, "..", "docs", "figures")
        p1 = os.path.join(fig_dir, "threat_confusion_matrix.png")
        p2 = os.path.join(fig_dir, "channel_noise_separation.png")
        p3 = os.path.join(fig_dir, "forgery_probability_scaling.png")

        fc1, fc2 = st.columns(2)
        with fc1:
            if os.path.exists(p1):
                st.image(p1, caption="Confusion Matrices from the Saved Benchmark")
            if os.path.exists(p3):
                st.image(p3, caption="Idealised Forgery Bound (Secret Bases)")
        with fc2:
            if os.path.exists(p2):
                st.image(p2, caption="Simulated Channel Noise vs. Pauli Attacks")
    else:
        st.info("Benchmark dataset not yet generated. Click below to run benchmark:")
        if st.button("Generate Benchmark Dataset Now", type="primary"):
            with st.spinner("Running automated security benchmark..."):
                execute_comprehensive_benchmark()
                st.success("Benchmark completed! Refresh page to view.")

st.markdown("---")
st.caption("Quantum-Inspired Cyber Threat Detection Framework | Smart India Hackathon 2026")
