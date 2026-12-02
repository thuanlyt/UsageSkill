# Security and privacy

UsageSkill is a local read-only telemetry collector, not a security boundary against another process running with the same user privileges. It is an independent third-party Codex and Claude Code skill.

- Review the source before installing.
- The collector uses no network requests, credentials, private endpoints, API keys, executable patches or database writes.
- Local rollouts may contain private prompts and tool output. The parser reads one selected rollout and emits only normalized metrics, validated model/effort labels and fixed reason codes. It does not emit prompts, paths, raw IDs or auth data.
- Thread selection is explicit. A mismatched thread override, duplicate rollout, unreadable file or malformed log is refused. No account/profile search or newest-log fallback.
- The installer copies source files. Optional automatic guidance modifies only the selected global instructions file; existing contents are backed up locally. Never upload backups or session logs. The installer refuses redirected target paths and conflicting files. It is intended for a normal single-user installation; do not run with elevated privileges or concurrently edit the same instructions file.
- Never bypass sandbox or broaden permissions solely to read telemetry. An unavailable report is an acceptable result.
- Claude Code support uses a separate local collector and opt-in CLAUDE.md guidance. It never reads other sessions intentionally; prompt boundaries are heuristic, and unsupported schemas can be unavailable. No settings.json, hooks, credentials or permission changes are made.
- No guarantee that usage represents subscription limits or total spend.

Report vulnerabilities via GitHub private vulnerability reporting if enabled, or contact the repository maintainer through their public GitHub profile. Do not disclose secrets or full session rollouts in public issues.
