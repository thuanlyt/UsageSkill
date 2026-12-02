#!/usr/bin/env python3
"""Read one exact Claude Code session; report recorded current-prompt usage."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import uuid

FIELDS = ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens', 'output_tokens')
LIMIT = 128 * 1024 * 1024
LINE_LIMIT = 8 * 1024 * 1024


class Unavailable(ValueError):
    pass


def session_id(value):
    try:
        parsed = str(uuid.UUID(value))
    except (ValueError, AttributeError, TypeError):
        raise Unavailable('INVALID_SESSION') from None
    if parsed != value.lower():
        raise Unavailable('INVALID_SESSION')
    return parsed


def redirected(path):
    return path.is_symlink() or (path.exists() and bool(getattr(path.lstat(), 'st_file_attributes', 0) & 0x400))


def locate(home, sid):
    projects = home / 'projects'
    if redirected(home) or redirected(projects) or not projects.is_dir():
        raise Unavailable('SESSION_UNAVAILABLE')
    found = []
    for directory in projects.iterdir():
        if redirected(directory) or not directory.is_dir():
            continue
        candidate = directory / (sid + '.jsonl')
        if candidate.exists() or candidate.is_symlink():
            if redirected(candidate) or not candidate.is_file():
                raise Unavailable('REDIRECTED_SESSION')
            found.append(candidate)
    if len(found) != 1:
        raise Unavailable('SESSION_NOT_UNIQUE')
    return found[0]


def real_prompt(row):
    if row.get('type') != 'user' or any(row.get(k) for k in ('isMeta', 'isCompactSummary', 'isVisibleInTranscriptOnly', 'isSidechain', 'sourceToolAssistantUUID')):
        return False
    msg = row.get('message')
    if not isinstance(msg, dict) or msg.get('role') != 'user':
        return False
    content = msg.get('content')
    if isinstance(content, str):
        texts = [content]
    elif isinstance(content, list) and all(isinstance(x, dict) for x in content):
        if any(x.get('type') == 'tool_result' for x in content):
            return False
        texts = [x.get('text', '') for x in content if x.get('type') == 'text']
        if any(x.get('type') in ('image', 'document') for x in content):
            return True
    else:
        return False
    return any(isinstance(t, str) and t.strip() and not t.lstrip().startswith(('<local-command-', '<command-name>', '<command-message>', '<system-reminder>', '<task-notification>')) for t in texts)


def rows(path, sid):
    with path.open('rb') as stream:
        size = os.fstat(stream.fileno()).st_size
        if size > LIMIT:
            raise Unavailable('TRANSCRIPT_TOO_LARGE')
        remaining = size
        while remaining:
            line = stream.readline(min(LINE_LIMIT + 1, remaining))
            if not line:
                raise Unavailable('TRANSCRIPT_CHANGED')
            remaining -= len(line)
            if len(line) > LINE_LIMIT:
                raise Unavailable('LINE_TOO_LARGE')
            if not line.endswith(b'\n'):
                raise Unavailable('INCOMPLETE_TRANSCRIPT')
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except (ValueError, UnicodeError):
                raise Unavailable('MALFORMED_TRANSCRIPT') from None
            if not isinstance(row, dict):
                raise Unavailable('MALFORMED_TRANSCRIPT')
            if row.get('type') in ('user', 'assistant') and not row.get('isSidechain'):
                if row.get('sessionId') != sid:
                    raise Unavailable('SESSION_MISMATCH')
                yield row


def valid_id(value):
    return value if isinstance(value, str) and 0 < len(value) <= 256 else None


def counters(usage):
    if not isinstance(usage, dict):
        return None
    values = tuple(usage.get(k) for k in FIELDS)
    if any(type(v) is not int or v < 0 for v in values):
        return None
    nested = usage.get('cache_creation')
    if isinstance(nested, dict):
        ttl = [nested.get(k, 0) for k in ('ephemeral_5m_input_tokens', 'ephemeral_1h_input_tokens')]
        if any(type(v) is not int or v < 0 for v in ttl) or sum(ttl) > values[1]:
            return None
    return values


def measure(path, sid):
    messages = []
    boundary = False
    for row in rows(path, sid):
        if real_prompt(row):
            messages = []
            boundary = True
        elif boundary and row.get('type') == 'assistant':
            msg = row.get('message')
            if isinstance(msg, dict) and msg.get('role') == 'assistant' and msg.get('model') != '<synthetic>':
                messages.append((valid_id(row.get('requestId')), valid_id(msg.get('id')), msg))
    if not boundary:
        raise Unavailable('PROMPT_BOUNDARY_MISSING')
    aliases = {}
    for req, mid, _ in messages:
        if req and mid:
            if mid in aliases and aliases[mid] != req:
                raise Unavailable('CONFLICTING_REQUEST_IDS')
            aliases[mid] = req
    groups = {}
    for req, mid, msg in messages:
        req = req or aliases.get(mid)
        if not req and not mid:
            raise Unavailable('REQUEST_ID_MISSING')
        key = ('request', req) if req else ('message', mid)
        groups.setdefault(key, []).append(msg)
    if not groups:
        raise Unavailable('NO_RECORDED_USAGE')
    totals = [0] * len(FIELDS)
    models = set()
    for snapshots in groups.values():
        samples = [v for msg in snapshots if (v := counters(msg.get('usage'))) is not None]
        if not samples:
            raise Unavailable('COUNTERS_MISSING')
        best = max(samples, key=sum)
        if any(any(a < b for a, b in zip(best, sample)) for sample in samples):
            raise Unavailable('CONFLICTING_COUNTERS')
        totals = [a + b for a, b in zip(totals, best)]
        for msg in snapshots:
            model = msg.get('model')
            if isinstance(model, str) and re.fullmatch(r'(?:anthropic\.)?claude-[A-Za-z0-9._:-]{1,100}', model):
                models.add(model)
    fresh, write, read, output = totals
    input_total = fresh + write + read
    return {'provider': 'claude-code', 'status': 'MEASURED_PARTIAL', 'phase': 'PRE_FINAL_SNAPSHOT',
            'source': 'current_prompt_transcript', 'requests': len(groups), 'models': sorted(models),
            'input_tokens': input_total, 'fresh_input_tokens': fresh, 'cache_write_tokens': write,
            'cached_input_tokens': read, 'uncached_input_tokens': fresh + write,
            'output_tokens': output, 'reasoning_tokens': None, 'total_tokens': input_total + output,
            'cache_hit_percent': round(100 * read / input_total, 2) if input_total else None,
            'warnings': ['EXCLUDES_FINAL_AND_UNRECORDED_WORK', 'MAIN_TRANSCRIPT_ONLY']}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--session', required=True)
    parser.add_argument('--home', type=Path, default=Path(os.environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude'))
    args = parser.parse_args(argv)
    try:
        sid = session_id(args.session)
        report = measure(locate(args.home.expanduser(), sid), sid)
    except (OSError, Unavailable) as exc:
        report = {'provider': 'claude-code', 'status': 'UNAVAILABLE', 'reason': str(exc) if isinstance(exc, Unavailable) else 'READ_FAILED'}
    print(json.dumps(report, separators=(',', ':')))
    return 0 if report['status'] == 'MEASURED_PARTIAL' else 2


if __name__ == '__main__':
    sys.exit(main())
