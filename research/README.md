# research/

Throwaway probes and protocol notes for the local surfaces — Kalay tunnel to `:9036`, UDP `32761`.

**Starting points already in the repo / memory:**
- `../../agent/src/tutk-*.js` — working TUTK/Kalay tunnel code from the reverse-engineering phase.
- `../../captures/` — Frida agents and live captures.
- Memory notes: `ebo-lan-http-api` (the Kalay tunnel recipe + :9036 endpoints), `ebo-lan-mavlink-32761`
  (the 32761 protocol shape), `ebo-locale-esaustivo` (what was tested and ruled out).

**Rule:** nothing with real credentials or device tokens gets committed (see `../.gitignore`).
Captures and secret dumps stay local.
