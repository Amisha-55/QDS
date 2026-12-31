# Quantum-Inspired Cyber Threat Detection for Digital Signature Security (QDS)

A hybrid quantum-classical security prototype combining **Quantum Digital Signature (QDS) simulation** and **Ed25519 digital-signature authentication** with an asynchronous **FastAPI WebSocket Gateway**, a **Flutter mobile application** (Sender X / Receiver Y), an external adversarial **Python Attack Console**, an interactive **Streamlit Research Dashboard**, and automated **empirical benchmark pipelines**.

---

## 1. Project Overview & Research Objectives

Digital signatures provide authentication, integrity, and non-repudiation in modern communication networks. As quantum computing advances, classical asymmetric schemes face long-term challenges, motivating research into Quantum Digital Signatures (QDS) and hybrid quantum-classical cryptographic architectures.

This project implements an end-to-end prototype addressing the problem statement:

> **Quantum-Inspired Cyber Threat Detection for Digital Signature Security**

The framework explores multi-layer cyber and quantum channel threat detection:
1. **Classical Cryptographic Layer**: Ed25519 digital signatures and SHA-256 message digests ensure packet authenticity and canonical payload integrity.
2. **Quantum-Inspired Layer**: Qiskit and Qiskit Aer simulate quantum state preparation (Pauli $Z$, $X$, and $Y$ eigenstates), EPR-pair quantum teleportation circuits, and projective conjugate measurements evaluated against noise-aware thresholds.
3. **Statistical Threat Engine**: Non-AI statistical classification combining Neyman-Pearson Likelihood Ratio Tests (LRT), Hoeffding statistical confidence intervals (99% CI), quantum state fidelity, and trace distance bounds.
4. **Three-Party Arbiter Dispute Resolution**: A Charlie non-repudiation arbitration protocol using dual-threshold adjudication to resolve Alice-Bob verification disputes.
5. **Session Replay Protection**: In-memory nonce and signature-identifier tracking detect packet reuse across active sessions.
6. **Network Gateway**: An asynchronous FastAPI/Uvicorn WebSocket service mediating full-duplex communication and dispatching payloads to the security engine.
7. **Mobile Client**: A single-APK Flutter mobile application supporting both Sender (X) and Receiver (Y) roles with live cryptographic telemetry and security alerts.
8. **Live Attack Console**: A standalone Python CLI simulating real-world cyber-attacks (forgery, impersonation, replay, and channel disturbance) directly against the network gateway.
9. **Research Operations Dashboard**: A 6-tab Streamlit dashboard providing empirical benchmark visualization, state vector analysis, and attack simulations.

> **Research Prototype Notice:** The quantum signature component is a **QDS-inspired simulation** executed via Qiskit Aer. It does not claim formal unconditional quantum security or physical hardware quantum key distribution. Classical authenticity is provided by Ed25519.

---

## 2. System Architecture

```text
                      ┌────────────────────────────────────────┐
                      │              mobile_app/               │
                      │        (Flutter Mobile Client)         │
                      │  - Single APK (Role X & Role Y)        │
                      │  - Real-time Verification Telemetry    │
                      │  - Security Center & Threat Alerts     │
                      └──────────────────┬─────────────────────┘
                                         │
                                         ▼ WebSocket Protocol
                      ┌────────────────────────────────────────┐
                      │                server/                 │
                      │       (FastAPI WebSocket Gateway)      │
                      │  - Full-duplex connection registry     │
                      │  - Typed envelope serialization        │
                      └──────────────┬───────────────────▲─────┘
                                     │                   │
                                     ▼                   │ WebSocket
                      ┌────────────────────────┐         │ Attack Packets
                      │  QDS RESEARCH/SECURITY │         │
                      │         CORE           │         │
                      │        (src/)          │         │
                      └────────────────────────┘         │
                                     ▲                   │
                                     │                   │
                      ┌──────────────┴─────────┐         │
                      │    attack_console/     │─────────┘
                      │ (Python Adversary CLI) │
                      │ - Signature Forgery    │
                      │ - Identity Spoofing    │
                      │ - Nonce Replay         │
                      │ - Channel Noise        │
                      └────────────────────────┘

    [ backend/qds/ acts as the higher-level Python service facade ]
    [ dashboard/ & benchmarks/ act as research & presentation tooling ]
```

### Architectural Responsibilities:
- **`src/` (Research & Security Core)**: Contains the quantum teleportation circuits, projective measurements, Ed25519 cryptography, threat detector, mathematical bounds, and Charlie arbiter protocol.
- **`backend/qds/` (Service Facade)**: A higher-level Python service layer (`QDSService`, `KeyManager`, dataclass models) wrapping `src/` for clean programmatic integration.
- **`server/` (Network Gateway)**: An asynchronous FastAPI/Uvicorn server managing live WebSocket connections and dispatching payloads for verification.
- **`mobile_app/` (Flutter Client)**: A single-APK Flutter mobile app implementing both Sender (X) and Receiver (Y) roles with real-time telemetry inspection and threat notifications.
- **`attack_console/` (Adversarial CLI)**: A dedicated Python CLI tool generating and transmitting real attack payloads over WebSockets against the live gateway.
- **`dashboard/` & `benchmarks/`**: Streamlit operational dashboard and empirical benchmark runners for jury evaluations and academic presentations.

---

## 3. Empirical Benchmark Evaluation Summary

Produced by `python benchmarks/run_benchmarks.py` (5 trials per scenario, raw rows in `data/sih_benchmark_results.csv`):

| Metric | Full packets (35 trials) | Single qubit states (60 trials) |
| :--- | :--- | :--- |
| **Accuracy** | 100% | 75% |
| **Detection rate (recall)** | 100% (30/30) | 66.7% (30/45) |
| **False positive rate** | 0% (0/5) | 0% (0/15) |
| **Average latency** | ~900 ms | ~4 ms |

**Why single states miss attacks:** a Pauli operator does not change its own eigenstates, so a bit flip on an X state, a phase flip on a Z state and a bit-phase flip on a Y state leave no trace. Full packets use a random basis per bit, so some qubits always reveal the attack.

These are small simulated samples, and clean packets are generated without channel noise. Verification time is linear in message length.

---

## 4. Repository Structure

```text
QDS/
├── src/                        # Core quantum simulation & security implementation
│   ├── classical_signature.py  # Ed25519 key generation, signing & verification
│   ├── qds_signature.py        # Quantum state preparation & teleportation
│   ├── qds_verify.py           # Projective measurement & verification
│   ├── secure_packet.py        # Envelope structure & serialization
│   ├── trusted_keys.py         # Registry of trusted public keys
│   ├── security_pipeline.py    # Multi-layer evaluation & threat classification
│   ├── math_model.py           # Analytical bounds, Hoeffding bounds & LRT
│   ├── arbiter_protocol.py     # 3-party dispute resolution (Alice-Bob-Charlie)
│   ├── attack_suite.py         # Offline benchmarking attack suite
│   ├── replay_attack.py        # Replay attack simulation & session nonce tracking
│   ├── forgery_attack.py       # Message tampering & signature forgery simulation
│   ├── impersonation_attack.py # Unregistered key impersonation simulation
│   ├── channel_manipulation.py # Pauli noise & quantum channel perturbation
│   ├── threat_detector.py      # Noise-calibrated threshold detection
│   └── config.py               # Constants, shot counts & threshold settings
│
├── backend/                    # High-level QDS service facade
│   └── qds/
│       ├── __init__.py         # Package entry points
│       ├── service.py          # QDSService high-level orchestration
│       ├── key_manager.py      # Session key lifecycle management
│       ├── models.py           # Dataclass models & verification results
│       └── exceptions.py       # Custom exception hierarchy
│
├── dashboard/                  # Streamlit Web Research Operations Center
│   └── app.py                  # 6-tab interactive demonstration dashboard
│
├── benchmarks/                 # Automated performance & benchmark scripts
│   ├── run_benchmarks.py       # Automated benchmark runner (TPR, FPR, F1)
│   └── generate_plots.py       # Publication-grade plot generator
│
├── server/                     # FastAPI WebSocket network gateway
│   ├── main.py                 # Application entry point & lifecycle
│   ├── websocket_manager.py    # Active participant connection registry
│   ├── handlers.py             # Pipeline dispatch & key provisioning
│   ├── protocol.py             # Typed wire-protocol envelopes
│   ├── chat.py                 # Web chat relay
│   └── chat_store.py           # Undelivered web chat messages (SQLite)
│
├── web_chat/                   # Browser chat client (no build step)
│
├── attack_console/             # Live WebSocket adversarial CLI tool
│   ├── __main__.py             # Executable module entry point
│   ├── main.py                 # CLI parser & attack dispatcher
│   ├── client.py               # WebSocket client for gateway interaction
│   └── attacks/                # Live attack payload generators
│
├── mobile_app/                 # Flutter mobile client (single APK)
│   ├── lib/
│   │   ├── app/                # Themes, routing, application shell
│   │   ├── core/               # Models, services, storage, telemetry parser
│   │   └── features/           # Onboarding, Identity, Messaging, Security Center
│   ├── test/                   # Automated unit, widget, and integration tests
│   └── android/                # Native Android build & manifest configuration
│
├── tests/                      # Python automated test suite
│   ├── test_circuits.py        # Quantum teleportation circuit unit tests
│   ├── test_detection.py       # Non-AI statistical engine unit tests
│   ├── test_attacks.py         # Research attack suite unit tests
│   ├── test_arbiter.py         # 3-party dispute arbitration tests
│   ├── test_qds_service.py     # QDSService integration tests
│   ├── test_gateway.py         # FastAPI WebSocket & REST tests
│   ├── test_attack_console.py  # Attack CLI & payload integration tests
│   └── test_e2e_integration.py # Full multi-client end-to-end integration tests
│
├── data/                       # Experimental & benchmark datasets
│   ├── sih_benchmark_results.csv
│   └── pipeline_security_dataset.csv
│
├── docs/                       # Technical specifications & presentation guides
│   ├── ARCHITECTURE.md         # Detailed architectural documentation
│   ├── SIH_PITCH_GUIDE.md      # Hackathon defense & jury pitch guide
│   ├── mathematical_formulation.md # Formal security proofs & mathematical bounds
│   └── demo.md                 # Live demonstration runbook
│
├── run_demo.py                 # Standalone interactive CLI demo for judges
├── run_dashboard.bat           # 1-Click launcher for Streamlit dashboard
├── run_all.bat                 # 1-Click test suite + benchmarks + demo runner
├── requirements.txt            # Python dependencies (Qiskit, FastAPI, Streamlit, etc.)
└── README.md                   # Unified project documentation
```

---

## 5. Requirements & Setup

### Environment Prerequisites
- **Python**: 3.10+ (tested on Python 3.10, 3.11, 3.12, 3.13, 3.14)
- **Flutter**: Flutter SDK 3.x stable with Dart 3.x
- **Android SDK & ADB**: For physical Android phone testing or Android emulator

### Python Setup
```bash
# 1. Create and activate a virtual environment
python -m venv .venv

# Windows PowerShell:
.venv\Scripts\activate

# Linux / macOS:
source .venv/bin/activate

# 2. Install unified dependencies:
pip install -r requirements.txt
```

### Flutter Setup
```bash
cd mobile_app
flutter pub get
flutter analyze
flutter test
cd ..
```

---

## 6. Running the System

### Mode 1: Research Platform & Benchmarks

#### Interactive CLI Demonstration
```bash
python run_demo.py
```

#### Streamlit Security Operations Dashboard
```bash
streamlit run dashboard/app.py
# Or run launcher on Windows:
run_dashboard.bat
```

#### Run Benchmarks & Generate Plots
```bash
python benchmarks/run_benchmarks.py
python benchmarks/generate_plots.py
```

---

### Mode 2: Mobile Application & Live Attack Gateway

#### Step 1: Start the QDS Gateway Server
From the repository root:
```bash
python -m uvicorn server.main:app --host 0.0.0.0 --port 8000
```
Verify gateway health via curl or browser:
```bash
curl http://localhost:8000/health
# Output: {"status":"healthy"}
```

#### Step 2: Run the Flutter Mobile App
- **Desktop (Windows/macOS/Linux):**
  ```bash
  cd mobile_app
  flutter run -d windows --dart-define=QDS_GATEWAY_HOST=127.0.0.1
  ```
- **Android Emulator:**
  ```bash
  cd mobile_app
  flutter run -d emulator-5554 --dart-define=QDS_GATEWAY_HOST=10.0.2.2
  ```
- **Physical Android Phone (Local Wi-Fi Network):**
  1. Connect your phone and PC to the same Wi-Fi network.
  2. Find your PC's local IP using `ipconfig` (Windows) or `ip a` (Linux/macOS).
  3. Ensure inbound port `8000` is permitted through your firewall.
  4. Launch the app pointing to your PC:
     ```bash
     cd mobile_app
     flutter run -d <DEVICE_ID> --dart-define=QDS_GATEWAY_HOST=<LAPTOP_IP>
     ```

#### Step 3: Build Debug APK for Android
```bash
cd mobile_app
flutter build apk --debug
```
Output location: `mobile_app/build/app/outputs/flutter-apk/app-debug.apk`

---

### Web Chat (Desktop Browser)

A chat page for a few friends, served by the same gateway.

```bash
run_chat.bat
# or: python -m uvicorn server.main:app --host 0.0.0.0 --port 8000
```

1. Open `http://localhost:8000/chat/` and enter a name.
2. Click **Invite a friend** and send them the link. On the same network it works from their own computer (allow port 8000 through the firewall).
3. When they open the link and add you, both of you see the chat.

How it works:
- **The browser is the database.** Your private key, contacts and chat history stay in your browser. Clearing its data deletes them, so download a backup from Settings.
- **Invite links carry your public key**, so there is no user directory. Making a new link disables the old one.
- **Each browser signs its own messages** and checks the signature of every message it receives. The relay cannot alter or forge them.
- **The server keeps only undelivered messages** (`chat_data/chat.sqlite3`), for up to 30 days. IDs of accepted messages are kept as long, to stop replays.
- **The quantum layer is a server-side simulation** over the first 64 bits of each message.

**Attack demo.** Start the server with `run_chat_demo.bat` instead, open the chat as two people (for example a normal window and your own invite link in another browser) and send a message. Then, in a second terminal on the same computer:

```bash
python -m attack_console --web-chat                 # menu
python -m attack_console --web-chat --attack all    # all four in a row
```

| Attack | What the receiver sees |
|---|---|
| Forgery, impersonation | Blocked: signature is not valid |
| Replay | Blocked: repeat of a message already received |
| Channel | The next message you send is marked Suspicious, quantum check failed |

Demo mode lets the attack console bypass the relay's own checks, so never use it for a public deployment.

Limits: messages are signed but not encrypted, so whoever runs the server or the network can read them. Messages sent by someone you have not added, or have removed, are ignored even though the sender sees "Delivered". The web chat is separate from the mobile app's X/Y conversation.

---

### Mode 3: Live Adversarial Attack Demonstrations

Execute live attacks using the external Python CLI console while the mobile app is active on the Receiver (Y) screen:

#### 1. Classical Signature Forgery
Simulates payload tampering in transit:
```bash
python -m attack_console --target ws://127.0.0.1:8000/ws --attack forgery
```
* **Attack Console:** Reports `Classical Signature Valid: False`, `Final Decision: INVALID / SUSPICIOUS`.
* **Flutter UI:** Displays a high-visibility `Threat Alert Banner` (`Signature Forgery Detected`) and marks message with `⚠ Security warning`.

#### 2. Identity Impersonation
Simulates an unauthorized third party claiming Alice's identity using an unauthenticated key:
```bash
python -m attack_console --target ws://127.0.0.1:8000/ws --attack impersonation
```
* **Flutter UI:** Classical verification against trusted key registry fails; logged in Security Center under **Threats**.

#### 3. Nonce Replay Attack
Resends a previously legitimate signed packet. Against a gateway on another machine, forgery and replay reuse the latest packet the sender really sent, so send a message from the app first:
```bash
python -m attack_console --target ws://127.0.0.1:8000/ws --attack replay
```
* **Flutter UI:** First transmission succeeds; replayed transmission is flagged by the session replay detector (`Replay detected: True`).

#### 4. Quantum Channel Manipulation
Applies a Pauli bit flip to every qubit before measurement. Run this one on the gateway machine, because the disturbed packet is signed with the sender's key:
```bash
python -m attack_console --target ws://127.0.0.1:8000/ws --attack channel
```
* **Flutter UI:** Classical Ed25519 signature remains `Valid`, but quantum measurement accuracy falls below threshold (roughly a third, because only X-basis qubits survive a bit flip). Status surfaces as `SUSPICIOUS` with detailed quantum state error metrics.

---

## 7. Automated Test Verification

Execute all verification suites:

```bash
# 1. Run Python test suites (Research Core, QDSService, Gateway, Attack Console, E2E)
python -m pytest tests/ -q

# 2. Run Flutter static analysis
cd mobile_app
flutter analyze

# 3. Run Flutter unit, widget, and integration tests
flutter test

# 4. Build Android APK
flutter build apk --debug
```

---

## 8. Technical Documentation Directory

- [System Architecture Specification](docs/ARCHITECTURE.md)
- [Mathematical Formulation & Security Proofs](docs/mathematical_formulation.md)
- [SIH Presentation & Jury Defense Guide](docs/SIH_PITCH_GUIDE.md)
- [Live Demonstration Runbook](docs/demo.md)

---

## 9. Limitations & Research Notes

1. **Quantum Simulation:** Quantum circuits are simulated using Qiskit Aer statevectors and shot-based measurement models; physical quantum key distribution hardware or quantum repeaters are not used.
2. **Replay Registry Scope:** The current replay detection registry operates in-memory for active gateway sessions. Enterprise deployment would require distributed persistent storage.
3. **Key Distribution:** The trusted-key registry uses a prototype local mapping file (`keys/public_keys.json`) rather than a full hierarchical Public Key Infrastructure (PKI).
4. **Quantum Layer Adds No Authenticity:** The bases, bits and measurement counts travel inside the packet, and the verifier checks those reported values. Forgery resistance comes entirely from Ed25519. A real QDS protocol would keep the bases secret and have the receiver measure the qubits.
5. **Server-Side Signing:** The gateway holds every private key and signs for the connected sender. An identity belongs to the first client that registers it (trust on first use) until the gateway restarts. If a device loses its stored secret, restart the gateway to release the identity.
6. **Message Length:** Messages are limited to 256 UTF-8 bytes, because one circuit is simulated per bit. A full-length message takes roughly 10-15 seconds.
7. **Open Event Feed:** `/security/events` exposes recent packets without authentication so the dashboard and attack console can read them.
8. **Local Network Demonstration:** The gateway is configured for local LAN evaluation and development; production deployment requires TLS termination (`wss://`) and firewall access controls.

---

## 10. License

Developed for academic research, cryptographic evaluation, and project presentation.
