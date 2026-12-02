# UsageSkill for Claude Code — candidate

This is a separate, local-first Claude Code adapter for the existing UsageSkill project. It does not change Codex or use an API key, network service, hook, executable patch, or daemon. Claude Code CLI is the intended host; Claude.ai, cloud-only sessions and the Desktop graphical interface are not verified.

## Install

Review the source first. Requires Python 3.10+ and Claude Code with local skills and session-ID substitutions. From the repository checkout:

Windows PowerShell:

```powershell
py -3 install_claude.py install --automatic
```

macOS/Linux:

```bash
python3 install_claude.py install --automatic
```

Use python if the launcher is unavailable. Omit --automatic to install only the personal skill, in ~/.claude/skills/usage-skill-claude by default. The optional flag adds a marked instruction to CLAUDE.md, preserving existing bytes and backing up an existing file. CLAUDE_CONFIG_DIR is respected; --claude-home can explicitly select a configuration directory. No permissions or hook settings are changed. Start a new conversation after installation.

Give Claude a substantive task; automatic guidance asks it to invoke the skill once immediately before its final reply. Without automatic guidance, ask Claude to use usage-skill-claude immediately before its final response as part of the original task. The standalone slash command starts a new turn and cannot retroactively measure the previous one. Model behavior and local permissions may prevent invocation; the skill does not force another inference or bypass restrictions.

For diagnostics from the checkout, using a verified current session UUID:

```bash
python3 skills/usage-skill-claude/scripts/usage.py --session SESSION_UUID
```

Optional --home selects a verified Claude configuration directory. Exit 0 means recorded partial metrics, 2 means unavailable.

## Metrics

Example (synthetic):

```text
Usage Report — Claude Code
MEASURED_PARTIAL / PRE_FINAL_SNAPSHOT
Requests: 2 | Model: claude-example
Input: 200 | Fresh: 15 | Cache read: 165 | Cache write: 20
Output: 15 | Total: 215 | Weighted cache hit: 82.5%
Reasoning: UNAVAILABLE
```

Anthropic's fresh input, cache creation and cache read counters are separate. Total input is their sum; uncached input is fresh + cache creation; total tokens is total input + output. Cache hit is weighted cache read / total input. These are not billing, quota or context-window size. Reasoning is not separately reconstructed.

The collector identifies one exact UUID-named transcript under the configuration directory's projects folders, refuses ambiguous files and verifies session metadata. It detects the latest identifiable real user prompt and excludes tool results, known metadata and sidechains. Duplicate streaming rows are grouped by request ID, with message ID fallback and alias handling; it chooses a recorded snapshot that dominates the other valid snapshots, never sums repeats. Incompatible or missing counters fail closed.

## Limitations and tests

This is a pre-final snapshot, not a complete turn: final response, subagents, background work, compacted/reverted history, unrecorded API calls and other transcript schemas may be omitted or unsupported. User-prompt boundary detection is heuristic and has not been validated against live Claude Code sessions; forks/resume/compaction can cause missing or incorrect boundaries. The adapter does not report historical turns or goal-wide totals. No private transcripts, paths, raw IDs or tool content are printed by the collector. Local logs may contain private information; never upload them.

12 synthetic collector unit tests and a Linux install/idempotency/conflict/uninstall smoke test passed. Windows, macOS and live Claude Code acceptance remain pending. The existing cross-platform CI discovers the added unit tests. Run python -m unittest discover -s tests -v from the repository root.

## Uninstall

From the same source revision:

```bash
python3 install_claude.py uninstall --automatic
```

On Windows use py -3. Use the same --claude-home and --automatic options as installation. The installer removes only matching files and the exact managed block; unrelated files and backups remain. A modified file or managed block is refused. Uninstall the old revision before updating.

## References

- [Claude Code skills and substitutions](https://code.claude.com/docs/en/skills)
- [Anthropic prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)
- [Transcript duplication issue](https://github.com/anthropics/claude-code/issues/94224)
