# EBO Local — a local-first Home Assistant integration for the Enabot EBO Air 2

> **Status: research / early scaffold.** This is a *separate* project from the stable
> [`ha-enabot`](https://github.com/Playcolors-co/ha-enabot) add-on. That one works today and stays
> untouched; this one explores how far the robot can be driven **without the vendor cloud**.

A native Home Assistant **integration** (a `custom_component`, not an add-on) that talks to an EBO
Air 2 **on the local network** — no Agora, no Enabot cloud in the live path, as much as the hardware
allows.

This is personal interoperability work on **a robot I own**, on my own LAN. It's unofficial, free,
and not affiliated with Enabot.

---

## Why a fork instead of extending the add-on

The stable add-on is **cloud-first by necessity**: the EBO Air 2's live video and driving go through
Agora (the vendor's real-time cloud), so the add-on signs into the vendor cloud and re-encodes the
stream. That's the only path that gives live video today, and it works.

This project asks a different question — *how much can run locally?* — and the answer is a **staged**
one, because parts of it are proven possible and parts are proven hard. Mixing that exploration into
the stable add-on would risk its reliability, so it lives on its own.

**Architecture difference in one line:** add-on = a container that proxies the cloud; this = a Python
integration that speaks the robot's own LAN protocols directly.

---

## Honest reality check (measured, not assumed)

Everything below was established during the reverse-engineering phase — emulator + Frida, live packet
captures, TLS MITM, LAN scans. See [`ROADMAP.md`](ROADMAP.md) for the detail and the source notes.

| Capability | Local feasibility | Needs |
|---|---|---|
| **SD-card recordings** (browse + download) | ✅ **Works today, cloud-free** | Kalay P2P tunnel to the robot's port 9036, with credentials we already hold |
| **Live video + driving** | ❌ **Not possible in pure software** | The app uses Agora cloud; the robot exposes no live A/V or control on the LAN |
| **True local control** (UDP `32761`, MAVLink-like) | ⚠️ **Real but gated** | A device token from the robot's flash (`/configs/token`) → **shell/hardware access**; and the auth handshake still validates a user token against the cloud |

**Bottom line:** "fully offline live control" is a *goal*, not a shipping feature. The first real
blocker is getting a shell on the robot, and that hinges on one decision (see below). Meanwhile there
is a genuine cloud-free deliverable — local SD recordings — that ships without any of that.

---

## The decision that shapes everything: hardware yes/no

The local control path (`32761`) needs the device token stored in the robot's flash. There is **no
software route** to it (path traversal is blocked, no shell is exposed). Reading it means either:

- **Hardware** — UART console / SPI flash dump (open the robot), or
- **Firmware interception** — capture the OTA update the robot pulls, then reverse `FW_EBO_C` for the
  protocol and hunt a command-injection foothold. Slower, uncertain, non-invasive.

Until that's decided, the project delivers what doesn't depend on it.

---

## Staged plan (summary — full detail in ROADMAP.md)

- **Stage 0 — Local SD recordings.** Browse and download the robot's SD footage over the Kalay
  tunnel, entirely cloud-free. Ships as HA entities. *No hardware needed.*
- **Stage 1 — Get a shell / read `/configs/token`.** The gate. Hardware or OTA-interception path.
- **Stage 2 — Reverse the `32761` protocol for the Air 2.** `EboSessionCreate` / `EboSession`,
  the `0x0402` framing, session-token handshake.
- **Stage 3 — Local control + low-latency video.** Motors and H.264 frames over LAN UDP — the payoff:
  no Agora round-trip, so the driving lag goes away.

---

## Ground rules (carried from the main project)

- **The stable add-on is not touched** unless it has a real bug.
- **No extracted secrets in any public repo** — device tokens, TUTK credentials, app crypto keys,
  cloud keys stay out of git. They live only in local notes.
- **Free, unofficial, no vendor branding.** Minimal legal footprint.
- **Never move the robot unattended.** Research here is handshake/read-only until explicitly cleared;
  no motor commands without supervision.
- **Product is English-only.** (The planning conversation is in Italian; the code and docs are not.)

---

## Layout

```
local/
├── README.md                 ← this file
├── ROADMAP.md                ← the staged technical plan + source notes
├── custom_components/
│   └── ebo_local/            ← the HA integration (WIP skeleton)
├── research/                 ← protocol probes, packet notes, throwaway scripts
├── docs/                     ← user-facing docs as stages ship
└── tests/
```

Reverse-engineering artifacts (APK decompile, Frida agents, captures) already live at the repo root
(`agent/`, `captures/`, `tools/`) and in the shared project memory — this fork builds on them.
