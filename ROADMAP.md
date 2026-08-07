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

## Product target — zero cloud, not just local data path

The fork's end goal is stricter than "lower latency" or "integration opens its own tunnel": Home
Assistant must keep working when the robot VLAN has **no internet route**. That means every stage is
classified by a hard offline test:

- **Pass:** block WAN for both HA and the robot, then pair/connect/list/download/drive still works.
- **Partial:** media/control packets stay on LAN, but startup/auth/rendezvous still needs vendor/TUTK
  cloud.
- **Fail:** any required request to Enabot, Agora, AWS IoT, or TUTK relay/rendezvous leaves the LAN.

Current evidence:

- The successful Kalay file-server session reported `IOTC_Session_Check` mode `2 = LAN` and the robot
  LAN IP, so the **data path** can be LAN.
- The app also opened cloud connections during the same research window, so "Kalay LAN mode" is not
  yet proof of **zero cloud startup**.

Therefore the work has two tracks, with the core track now taking priority:

1. **Core local control:** UDP `32761` / firmware / token / server-replacement research for robot
   control, live video/audio, and telemetry.
2. **Auxiliary recordings:** Kalay helper for SD browsing/downloading through robot `:9036`.

Kalay is not a candidate for full live control on Air 2 because the vendor app uses Agora for that.
Even if Kalay recordings can cold-start offline, the live/control/telemetry target still depends on
Stage 1/2: get the device token, speak UDP `32761` locally, and either avoid the cloud-auth branch or
replace the robot's server configuration with an owner-controlled local service.

---

## Stage 0 — Local SD recordings (auxiliary) ⚠️ proven in app, not HA-ready

**Goal:** browse and download the robot's SD-card footage from Home Assistant without the phone app.
This is useful, but it is not the core local-control track.

**How:** open a Kalay P2P tunnel (`P2PTunnelAgent_Connect_Ex`, LAN mode) → `PortMapping` local→
robot `:9036` → the robot's file server answers (`GET /` → "Index of /" with `RECORD/`; endpoints
`getStorageDetails`, `getRecordingDays` return 200). This is the **one** local HTTP surface the robot
exposes. The observed session can run in LAN mode, but cloud-free startup must still be tested with
WAN blocked.

**Deliverable target:** an `enabot_local` integration that starts a deployable helper itself, lists
recording days, and exposes download / a media source in HA. No manual phone app tunnel; no Agora.

Current blockers:

- The standalone helper has not completed a P2PTunnel attach/connect outside EBO HOME.
- The current helper/runtime is Android/aarch64+bionic, while the target HA host is amd64. Running it
  through qemu-user/binfmt is unproven and not accepted as product until timing-sensitive network
  runs succeed against the robot.

**Open items:**
- Build the local Kalay helper for `P2PTunnelAgent_Connect_Ex` + `PortMapping(:9036)`. Fresh audit:
  `captures/rola_arm64.apk` contains `libP2PTunnelAPIs.so`, and it exports
  `P2PTunnelAgent_PortMapping`; extract it from the owner's APK at install/build time, do not commit
  vendor SDK binaries.
- Decide the HA surface: `MediaSource`? A service that fetches a clip? A camera "recordings" browser?
- Credentials handling: read from HA config, never hardcode.
- Stage 0B WAN-block test: prove whether Kalay connect + port mapping succeeds with the robot and HA
  isolated from the internet.

**Risk:** high for deployment. The file-server path is proven inside EBO HOME; standalone tunnel
startup, zero-cloud startup, and amd64 HA runtime are not proven.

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

## Immediate next actions

1. Run safe LAN/UDP probes from the HA host and record whether `32761`, `5000`, or `32768` reply.
2. Start firmware/OTA evidence gathering for the Air 2 local protocol and `/configs/token` route.
3. Keep Stage 0/Kalay as auxiliary SD support only; do not let it define "local control".
4. Ask for hardware approval only if firmware/OTA analysis cannot expose the token/protocol.

2026-08-03 APK firmware finding: the app does not expose a direct firmware URL. It asks the cloud for
an upgrade token, then sends RTM `101029` to the robot with target versions and
`downloadUrl=/api/v1/ebox/firmwares/upgrade`. The robot likely downloads the image itself, so the
non-invasive route is robot-WAN capture during an owner-approved upgrade flow.
