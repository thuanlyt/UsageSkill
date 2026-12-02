---
name: usage-skill-claude
description: Report measured Claude Code token usage, cache read/write and weighted cache hit in the final answer. Use once immediately before the final answer when requested or when global guidance requires it. Never estimate or guess a session.
---

# UsageSkill for Claude Code

Current session ID: `${CLAUDE_SESSION_ID}`. Skill directory: `${CLAUDE_SKILL_DIR}`.

After substantive work and verification, invoke the bundled `scripts/usage.py` once using its absolute path and `--session` with the substituted current session UUID. Use Python 3.10+ (`python3`, `python`, or `py -3`). If either placeholder was not expanded, the session is not known, the command is denied, or logs are unavailable, report UNAVAILABLE and finish. Never guess a session, scan transcripts yourself, bypass sandbox permissions, or retry solely to measure the report. A custom CLAUDE_CONFIG_DIR is respected; use --home only for a verified configuration directory.

Append the compact report to the same final answer in the user's language. Include status/phase, models (recorded labels), request count, total input, fresh input, cache read, cache write, output, total and weighted cache hit. Missing/null means UNAVAILABLE, not zero. Reasoning is not separately recorded; never invent it. Input = fresh + cache write + cache read; total = input + output. Cache hit = cache read / total input. Report warnings. Never infer plan quota or billing.

This is a MEASURED_PARTIAL / PRE_FINAL_SNAPSHOT of the main transcript since the latest identifiable user prompt. It excludes the final response and possibly subagents, compaction and unrecorded calls. A standalone /usage-skill-claude invocation is a new turn, not a report of the previous turn. Do not claim a complete historical or goal-wide report.
