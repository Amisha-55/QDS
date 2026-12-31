# Smart India Hackathon (SIH 2026) Pitch & Jury Defense Guide

## 1. 30-Second Elevator Pitch
> *"A large enough quantum computer running Shor's algorithm would break RSA and ECC. Quantum Digital Signatures are one long-term research direction for signing data without relying on hard maths problems. **We built a working prototype that simulates teleportation-based QDS next to a real Ed25519 signature layer**, with a gateway, a mobile app and a live attack console. Our threat detection uses no AI: it relies on **Pauli measurements, error thresholds and likelihood ratio tests**, so every verdict can be explained. In our simulated trials, every full-packet forgery, impersonation, replay and channel attack was detected, and we can show you exactly where single-qubit detection has blind spots."*

---

## 2. 3-Minute Live Jury Demonstration Script

| Timeline | Action on Screen | Speaker Script / Talking Points |
| :--- | :--- | :--- |
| **0:00 - 0:45** | Open **Web Dashboard** (`run_dashboard.bat`). Navigate to **Executive Overview**. | *"Honorable Judges, here is our threat operations console. Alice signs, simulated EPR pairs teleport Pauli states, and Bob verifies against error thresholds. Ed25519 protects authenticity; the quantum layer detects channel disturbance."* |
| **0:45 - 1:30** | Go to **Live Teleportation Studio**. Teleport $|+i\rangle$ (Y-basis), show Bob P(0) = 1.0. Sign a custom message. | *"We entangle a Bell pair, apply Alice's measurement, feed forward the classical bits and execute Pauli corrections $X^{c_1} Z^{c_0}$. In this noiseless simulation the state arrives perfectly."* |
| **1:30 - 2:15** | Go to **Adversarial Threat Simulator**. Inject **Signature Forgery**, then a **bit flip on Z**, then a **bit flip on X**. | *"Message tampering: caught by Ed25519. A bit flip on a Z state: caught by the error rate. The same flip on an X state is invisible, because X is its own eigenstate. That is why real packets use random bases: across a packet, the attack always shows."* |
| **2:15 - 2:45** | Go to **Non-Repudiation Arbiter**. Run 3-party dispute simulation. | *"If Alice denies signing, Charlie re-checks the signature with a looser threshold than Bob's ($s_v < s_a$), so a signature Bob accepted is unlikely to be rejected. The bound tightens with message length: $P \le e^{-2N(s_a - s_v)^2}$."* |
| **2:45 - 3:00** | Go to **Performance Analytics**. Show both confusion matrices. | *"Across 95 simulated trials we had no false positives. Full packets: 30 of 30 attacks detected. Single qubits: 30 of 45, and the 15 misses are exactly the eigenstate cases physics predicts. This is a research prototype, and we know its limits."* |

---

## 3. High-Value Jury Q&A Defense

### Q1: Why specifically "No AI/ML"? Isn't machine learning better for threat detection?
**Answer:**
> *"For this problem we have a physical model of what noise and attacks look like, so a statistical test is simpler and easier to audit than a trained model. We use a likelihood ratio test and error thresholds; the Hoeffding bounds tell us how error probabilities shrink with signature length. There is no training data to collect and every decision can be explained."*

### Q2: How does teleportation improve over earlier QDS schemes (e.g., Gottesman-Chuang)?
**Answer:**
> *"The original Gottesman-Chuang scheme needed long-term quantum memory. Later QDS schemes removed that need by measuring on arrival, and we follow the same idea using teleported states. Our contribution is an end-to-end simulated system with live attacks, not a new QDS protocol."*

### Q3: How do you handle environmental channel noise vs. a real attacker?
**Answer:**
> *"We model channel noise as depolarizing noise, which gives a small error rate: about 1% for a 2% noise parameter. An attacker guessing among three bases causes about 33% error on average. We put the threshold between the two and also run a likelihood ratio test over 1000 shots. If channel noise itself pushes the error above the threshold, honest traffic is rejected, so the threshold must be calibrated to the link."*

### Q4: How is Non-Repudiation handled?
**Answer:**
> *"Through a **dual-threshold arbiter**. Bob uses a stricter threshold $s_v$ and Charlie a looser one $s_a$, with $p_{\text{channel}} < s_v < s_a$, so anything Bob accepts, Charlie is likely to accept too. Charlie is still a trusted third party. A full non-repudiation proof also needs the signature elements to be symmetrised between Bob and Charlie, which we have not implemented."*

### Q5: Where does the security of your prototype actually come from?
**Answer:**
> *"From Ed25519. The simulated quantum measurements travel inside the signed packet, so they show how channel disturbance would be detected, but they do not add authenticity. Ed25519 is not post-quantum either. A real deployment would need quantum hardware with secret bases, or a post-quantum signature such as ML-DSA in the classical layer."*

---

## 4. Competitive Differentiation Matrix

| Feature | Standard PQC (Dilithium/Falcon) | Generic QDS Prototypes | **Our SIH 2026 Solution** |
| :--- | :--- | :--- | :--- |
| **Security Foundation** | Computational Hardness (Lattices) | Varies | **Ed25519 today; simulated QDS layer** |
| **Threat Detection** | Signature check only | Basic Threshold Checks | **Error thresholds + likelihood ratio test** |
| **Attack Coverage** | Forgery and impersonation | Varies | **Forgery, impersonation, replay, channel** |
| **Non-Repudiation** | Via PKI | Often 2-party only | **Simulated 3-party arbiter** |
| **Demonstrability** | Libraries | Scripts | **Dashboard, mobile app, live attack console** |
