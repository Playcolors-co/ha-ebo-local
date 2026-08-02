# EBO Local — technical roadmap

The plan, the evidence behind each stage, and the open decisions. Written so a fresh session can pick
up from here. Source notes reference the shared project memory (`…/Ebo/memory/`).

---

## What we already know (proven, not assumed)

From the reverse-engineering phase — emulator + Frida on macOS, live captures, TLS MITM, LAN scans.
Memory: `ebo-lan-mavlink-32761`, `ebo-locale-esaustivo`, `ebo-apk-analisi-completa`,
`ebo-lan-verdetto-definitivo`, `ebo-lan-http-api`.

### The robot's LAN surface
- **TCP: all closed** when scanned directly on the LAN (80/554/8554/443/9036/34567/…). The robot's
  HTTP server is reachable **only through the Kalay P2P tunnel**, not directly.
- **UDP `32761`: open/listening** (confirmed across repeated probes; neighbours `32760/62/63` return
  ICMP-closed, so it's genuinely something listening, not a blanket firewall). Also `5000`, `32768`.
- Live A/V and control do **not** ride the LAN — the app uses **Agora** (cloud RTC/RTM). Verified in
  the emulator: even with the phone on the same Wi-Fi, robot↔phone traffic relays over the internet.

### Signalling is cloud + pinned
- The robot's main channel is **MQTT over AWS IoT**, **certificate-pinned and mutual-TLS** (the robot
  presents its own factory client cert). Not interceptable, not impersonable without firmware/hardware.
- The Enabot REST API (`ebox-eu.enabotserverintl.com`) is **not** pinned — MITM-able — but it is **not**
  the control channel; the robot calls it only rarely (re-auth when MQTT drops).

### Credentials we hold (from the cloud, via the app — kept OUT of git, in memory only)
- TUTK/Kalay: UID, token identity, token value — enough to open the Kalay tunnel standalone.
- Kalay SDK license key, Agora App ID — from the decompiled APK.
- These let us reach the tunnel; they do **not** unlock `32761` (that needs the device token in flash).

---

## Stage 0 — Local SD recordings (ships without hardware) ✅ feasible now

**Goal:** browse and download the robot's SD-card footage entirely cloud-free, as HA entities.

**How:** open a Kalay P2P tunnel (`P2PTunnelAgent_Connect_Ex`, LAN mode) → `PortMapping` local→
robot `:9036` → the robot's file server answers (`GET /` → "Index of /" with `RECORD/`; endpoints
`getStorageDetails`, `getRecordingDays` return 200). This is the **one** local HTTP surface the robot
exposes, and it needs no cloud once we hold the TUTK credentials.

**Deliverable:** an `ebo_local` integration that lists recording days and exposes download / a media
source in HA — no Agora, no Enabot cloud in the path.

**Open items:**
- Port the working tunnel probe (memory `ebo-lan-http-api`, and `agent/src/tutk-*.js`) into a clean
  Python client inside the integration.
- Decide the HA surface: `MediaSource`? A service that fetches a clip? A camera "recordings" browser?
- Credentials handling: read from HA config, never hardcode.

**Risk:** low. This path is already proven end-to-end.

---

## Stage 1 — Get a shell / read `/configs/token` ⚠️ the gate

**Goal:** obtain the device token the `32761` handshake requires. It lives in the robot's flash at
`/configs/token` (an ID string + a secret; the handshake sends an SHA-256 of the secret). Path
traversal on `:9036` is blocked, so there is **no software route** — this needs on-device access.

**Two routes, pick per the hardware decision:**

- **A. Hardware.** UART console or SPI flash dump. On the EBO **SE**, the community found dropbear
  SSH + telnet enabled and root creds crackable; the Air 2 may be hardened. Invasive (open the robot).
- **B. Firmware interception (non-invasive).** The robot pulls its OTA from its **own** server (the app
  only hands it a token + relative path via RTM `101029`). We already have the MITM infra
  (MikroTik + container, memory `ebo-mitm-live-cattura`). Capture the firmware, reverse `FW_EBO_C`
  (ARM 32-bit, squashfs rootfs), find the protocol and any command-injection foothold (on the SE it
  was a filename injection in the upgrade path). Slower, uncertain.

**Decision needed from the owner:** hardware yes/no. This flips A vs B and sets the whole timeline.

**Constraint:** read-only until cleared. No firmware writes to the robot without an explicit, informed
go-ahead (bricking risk).

---

## Stage 2 — Reverse the `32761` protocol for the Air 2

**Goal:** speak the local control protocol. Known shape from community work on the SE/Air (debugmen.dev
"Enabot Hacking" Part 1–3, Modux report) — memory `ebo-lan-mavlink-32761`:

- Framing: first 2 bytes always `0x0402`; length field = (UDP payload len − 16), little-endian.
- Two layers: **`EboSessionCreate`** (initial handshake) then **`EboSession`** (everything else, with
  `session_token` + `session_token2` + increasing seq).
- Two-factor auth handshake:
  1. a **len-640** packet carrying an ID string + a 32-byte SHA-256 → matches `/configs/token`
     (Stage 1 output).
  2. a **len-1118** packet carrying an AES-encrypted user auth token (JSON) that the robot has the
     **cloud** validate (`check_user_auth_token`) → auth still touches the cloud; the SE PoC just
     **replayed** a fresh, unexpired 1118 packet.
- Command branches (from SE): `0xca` motors (float32 IEEE), `0xc8` self-check, `0x2d` recording,
  `0x9cb3` skill, `0xe2`/`0xe5` edit/add config (incl. `server-domain`), `0xcd` reboot.

**Air 2 caveats:** the app doesn't use `32761` (it uses Agora), so the exact Air 2 dialect isn't in the
decompiled app — it must come from the firmware (Stage 1B) or live probing. Raw `0x0402` with no proper
length/session layer gets no reply. Motor control on the SE was fragile (replay broke if any field,
incl. seq, changed) — expect to reconstruct seq/ack/token drift correctly, not just replay.

**Constraint:** absolutely no `0xca` (motor) branch unsupervised.

---

## Stage 3 — Local control + low-latency video

**Goal:** the payoff. Motors and H.264 frames over LAN UDP (`0x0141` P-frame / `0x01d7` I-frame,
per the SE notes), no Agora round-trip → the driving lag that the cloud path can't fix goes away.

**Also unlocked here (via `0xe2`/`0xe5`):** rewriting `server-domain` in `ebo.cfg` could point the
robot at a self-hosted server — the true "tether it to my HA" endgame. Big, invasive, far out;
scoped only after Stages 1–2 land.

---

## The `is-it-really-local?` honesty note

Even at Stage 3, the auth handshake validates a user token against the cloud (the len-1118 packet).
"Local" here means **the live path** (video + motors) runs on the LAN with no cloud round-trip — a huge
latency and privacy win — but the initial auth may still need a cloud-issued token, unless Stage 2
finds an Air-2 way around it. Ship the claim honestly: *local live path*, not necessarily *zero-cloud
forever*.

---

## Immediate next actions (for the new session)

1. **Owner decision: hardware yes/no** → picks Stage 1 route A vs B.
2. Start **Stage 0** regardless — it's the proven, cloud-free deliverable and needs neither.
3. Stand up the `ebo_local` skeleton: config flow (TUTK credentials + robot id), a coordinator, and
   the Kalay tunnel client for `:9036`.
4. New git repo (e.g. `Playcolors-co/ha-ebo-local`), independent history/CI from the stable add-on.
