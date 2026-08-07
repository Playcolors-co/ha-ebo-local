# EBO Local — a local-first Home Assistant integration for the Enabot EBO Air 2

> **Status: research / early scaffold.** This is a *separate* project from the stable
> [`ha-enabot`](https://github.com/Playcolors-co/ha-enabot) add-on. That one works today and stays
> untouched; this one explores how far the robot can be driven **without the vendor cloud**.

A native Home Assistant **integration** (a `custom_component`, not an add-on) that talks to an EBO
Air 2 **on the local network**. The product target is stricter than "less cloud": the integration
must keep working when the robot and HA host have no WAN route. Anything that still needs Enabot,
Agora, AWS IoT, or TUTK rendezvous during startup is partial, not done.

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
| **SD-card recordings** (browse + download) | ⚠️ **Proven inside EBO HOME; standalone helper not complete** | Kalay tunnel to robot `:9036`, plus a deployable helper runtime |
| **Live video + driving** | ❌ **Vendor app path is cloud** | App uses Agora; local work must come from UDP `32761`/firmware, not the app live path |
| **True local control** (UDP `32761`, MAVLink-like) | ⚠️ **Primary research path, gated** | Device token/protocol from firmware or hardware; cloud-auth bypass or local server replacement if needed |

**Bottom line:** "fully offline live control" is a *goal*, not a shipping feature. Kalay/SD is
auxiliary and currently has two blockers: the helper does not complete the tunnel outside the app,
and the available SDK binaries are Android/aarch64 while the target HA host is amd64. The core product
research is UDP `32761` plus firmware/token/server-replacement work.

---

## The decision that shapes everything: hardware yes/no

The local control path (`32761`) needs the device token stored in the robot's flash. There is **no
software route** to it (path traversal is blocked, no shell is exposed). Reading it means either:

- **Hardware** — UART console / SPI flash dump (open the robot), or
- **Firmware interception** — capture the OTA update the robot pulls, then reverse `FW_EBO_C` for the
  protocol and hunt a command-injection foothold. Slower, uncertain, non-invasive.

The current priority is non-invasive first: firmware/OTA analysis and read-only UDP probing. Hardware
access becomes the fallback if those do not expose the protocol/token path.

---

## Staged plan (summary — full detail in ROADMAP.md)

- **Stage 0 — Local SD recordings.** Auxiliary Kalay track. Stage 0A still needs standalone tunnel
  success and an amd64-compatible runtime; Stage 0B is the WAN-block proof for zero cloud.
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
│   └── enabot_local/            ← the HA integration (WIP skeleton)
├── research/                 ← protocol probes, packet notes, throwaway scripts
├── docs/                     ← user-facing docs as stages ship
└── tests/
```

Reverse-engineering artifacts (APK decompile, Frida agents, captures) already live at the repo root
(`agent/`, `captures/`, `tools/`) and in the shared project memory — this fork builds on them.
