# UsageSkill

**Measured Codex and Claude Code usage in the final answer.** Local-first · Zero third-party Python dependencies · MIT.

UsageSkill is an independent community skill for the official Codex application and CLI, with a separate Claude Code candidate adapter. It reads the selected local thread's recorded token telemetry and gives Codex a compact report to append to its final response. No Codex replacement, external account, API key, daemon, or paid service is required.

[Tiếng Việt](README.vi.md) · [Security](SECURITY.md) · [Technical notes](docs/MEASUREMENT.md)

> **V0.1.0 candidate:** source and installer tested on Linux with synthetic rollouts. Native Codex Desktop, Windows, macOS and CLI invocation/discovery still need real-environment acceptance. This is not an official OpenAI product.

## Why

An AI agent cannot reliably infer its own token usage. UsageSkill computes it from recorded counters instead. The report in the final message is a **pre-final snapshot**: it cannot include the output generated after the collector ran. It is not a billing or subscription-quota report.

Example (synthetic data):

```text
Usage Report — MEASURED_PARTIAL / PRE_FINAL_SNAPSHOT
Model context: gpt-example | Effort context: high
Input: 100,000 | Cached: 80,000 | Uncached: 20,000
Output: 2,000 | Reasoning: 1,000 | Total: 102,000
Cache hit: 80% | Cache-write: UNAVAILABLE
Source: thread_total_delta
```

## Claude Code support (candidate)

Use the separate [Claude Code guide](docs/CLAUDE.md). From a reviewed checkout, run `py -3 install_claude.py install --automatic` on Windows or `python3 install_claude.py install --automatic` on macOS/Linux. Omit `--automatic` for manual invocation. The Claude adapter has 12 passing synthetic collector tests and a Linux installer smoke test; live host acceptance remains pending. Existing Codex installation is unchanged.

## Install (Codex)

Requirements: local Codex access to its recorded session files, a supported skill-discovery mechanism, and Python 3.10 or newer. Git is only needed for cloning; downloading the source archive is also possible.

### Option A — install with Codex's skill installer

In Codex, ask:

```text
Use $skill-installer to install the skill from
https://github.com/thuanlyt/UsageSkill/tree/main/skills/usage-skill
Review the skill first. Do not modify global instructions unless I approve.
```

Restart Codex if needed. Invoke `$usage-skill` explicitly where skill mentions are supported, or ask for a measured UsageSkill report. The built-in installer is host-dependent; the manual installation below is independent of it.

### Option B — install manually (recommended for automatic final reports)

Review this repository first. On Windows PowerShell:

```powershell
git clone https://github.com/thuanlyt/UsageSkill.git
cd UsageSkill
py -3 install.py install --automatic
```

If the Python launcher is not installed, use `python` instead of `py -3`.

macOS / Linux:

```bash
git clone https://github.com/thuanlyt/UsageSkill.git
cd UsageSkill
python3 install.py install --automatic
```

Without `--automatic`, installation only copies the skill into `~/.agents/skills/usage-skill`. The explicit flag also adds a small marked instruction to the effective global `AGENTS.md` or `AGENTS.override.md` under `CODEX_HOME` (default `~/.codex`), keeping a local backup if the file existed. It never changes config.toml, credentials, hooks, or sandbox settings. The user must decide whether to enable automatic guidance. Review backups locally; do not publish them.

For older Codex versions using the legacy skills directory, add `--legacy`. For a non-default home or skill location, use `--codex-home PATH` and/or `--skills-dir PATH` explicitly. Avoid installing duplicate copies with the same skill name.

Restart Codex or start a new conversation. Global instructions are guidance, not a runtime guarantee: project instructions, discovery limits, sandbox access and agent behavior can affect invocation.

### Integrate into existing instructions manually

If the skill is already installed by another method, append this one instruction to the effective global instructions file yourself, or use it in a project-level AGENTS.md:

```text
Before the final response to substantive work, use usage-skill once to append
its measured pre-final Usage Report. Do not guess usage or bypass sandbox
permissions. If unavailable, finish normally and say why.
```

## Use

Ask Codex to do real work normally. If automatic guidance is active, the agent should call the collector once before its final answer. Otherwise invoke `$usage-skill` when needed.

To run the collector yourself from a checkout:

```bash
python3 skills/usage-skill/scripts/usage.py
```

Windows: substitute `py -3` or `python`.

From outside Codex, specify an exact thread UUID:

```bash
python3 skills/usage-skill/scripts/usage.py --thread THREAD_UUID --completed
```

Add `--turn TURN_ID` to select a known historical turn. Without it, completed mode requires the latest turn of that exact thread to have a terminal boundary; it will not silently select an older turn while a new one is active. Add `--home PATH` for an explicit custom Codex home. Active mode requires a uniquely identifiable active turn. No session enumeration is printed, and no most-recent-file guessing is used.

Exit code 0 means a recorded partial report was returned; 2 means unavailable. Missing fields are JSON null, not zero.

## Uninstall / update

Run from the same source revision used to install:

```bash
python3 install.py uninstall --automatic
```

Use the same `--legacy`, `--codex-home` and `--skills-dir` options as installation. On Windows, use `py -3` or `python`. Omit `--automatic` if it was never enabled. The uninstaller removes only matching skill files and the exact managed instruction block, preserving unrelated text and files. Modified files are refused rather than overwritten. If you added guidance manually, remove it manually. Local backups are retained.

For an update, uninstall the old revision before pulling the new one, then reinstall. No self-updater or remote code execution is included.

## Measurement and limitations

- Selects the current thread via `CODEX_THREAD_ID`, or an explicitly supplied UUID, verifies rollout metadata, refuses ambiguous rollouts.
- Reads only one matched session rollout. Prefer recorded `turn_token_usage`; fallback to compatible cumulative thread deltas at explicit turn boundaries. Never sums cumulative snapshots or repeated last-usage events.
- Model and effort are recorded context, not guaranteed execution identity.
- Current report excludes final-response generation; terminal reports may still miss late events, compaction, unrecorded usage or child threads. V0.1 deliberately labels all recorded reports MEASURED_PARTIAL.
- Goal-wide totals, billing, quota, cloud-only sessions, archived sessions, missing IDs, ambiguous reverts and unsupported schemas are not reconstructed. If the log is absent or outside sandbox access, report UNAVAILABLE rather than weakening permissions.
- The parser scans filenames to locate one exact thread and reads that rollout once per invocation, with fixed file, line and entry limits. It does not maintain a background index.
- No transcript contents, raw thread IDs, paths, secrets or tool output are emitted by the collector. Local session files may contain private material; the collector parses them locally and extracts only an allowlist.

## Test

```bash
python3 -m unittest discover -s tests -v
```

Verified on Linux / Python 3.13: 15/15 synthetic unit tests passed, and a separate install → run installed collector → uninstall smoke test passed with paths containing spaces. Git blob hashes of the tested source matched the initial implementation commit. No authenticated Codex turn, actual user session or live inference was used.

Windows/macOS compatibility and in-message skill invocation are intended, not yet verified. Report sanitized compatibility issues in GitHub Issues; never attach full session logs.

## References

- [Official skill discovery and installation](https://developers.openai.com/codex/skills)
- [Official AGENTS.md guidance](https://developers.openai.com/codex/guides/agents-md)
- [Codex 0.172.0 protocol](https://github.com/openai/codex/blob/rust-v0.172.0/codex-rs/protocol/src/protocol.rs)
- [Codex shell environment](https://github.com/openai/codex/blob/rust-v0.172.0/codex-rs/protocol/src/shell_environment.rs)
- [Codex rollout recorder](https://github.com/openai/codex/blob/rust-v0.172.0/codex-rs/rollout/src/recorder.rs)

Inspired by the per-turn usage reporting approach of [TurnLens](https://github.com/kelesmert/turnlens). UsageSkill is an independently implemented skill and does not bundle TurnLens code.

## License

MIT. Community contributions and sanitized compatibility tests are welcome.
