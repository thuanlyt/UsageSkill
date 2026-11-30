#!/usr/bin/env python3
"""Read recorded Codex turn usage, without network or transcript output."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import stat
import time
import uuid

FIELDS = ('input_tokens', 'cached_input_tokens', 'cache_write_input_tokens',
          'output_tokens', 'reasoning_output_tokens', 'total_tokens')
START = {'task_started', 'turn_started'}
END = {'task_complete', 'turn_complete', 'turn_aborted'}
MAX_FILE = 128 * 1024 * 1024
MAX_LINE = 8 * 1024 * 1024
MAX_ENTRIES = 100_000


class Unavailable(Exception):
    pass


def checked_id(value):
    try:
        return str(uuid.UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise Unavailable('missing_or_invalid_thread_id') from None


def plain(path):
    info = path.lstat()
    return not (stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400)


def locate(home, thread):
    root = home / 'sessions'
    if not root.is_dir() or not plain(root):
        raise Unavailable('sessions_unavailable')
    pattern = re.compile(r'rollout-.*-' + re.escape(thread) + r'(?:_[a-fA-F0-9-]+)?\.jsonl$', re.I)
    matches = []
    visited = 0
    def failed(_):
        raise Unavailable('session_search_incomplete')
    for directory, dirs, files in os.walk(root, followlinks=False, onerror=failed):
        visited += len(dirs) + len(files) + 1
        if visited > MAX_ENTRIES:
            raise Unavailable('session_search_limit')
        base = Path(directory)
        dirs[:] = [d for d in dirs if plain(base / d)]
        for name in files:
            if pattern.fullmatch(name):
                path = base / name
                if plain(path) and path.is_file():
                    matches.append(path)
                    if len(matches) > 1:
                        raise Unavailable('ambiguous_rollout')
    if not matches:
        raise Unavailable('rollout_not_found')
    return matches[0]


def counters(value):
    if not isinstance(value, dict):
        return None
    return {k: n if type(n := value.get(k)) is int and 0 <= n <= 10**15 else None for k in FIELDS}


def difference(end, start):
    if end is None or start is None:
        return dict.fromkeys(FIELDS)
    return {k: end[k] - start[k] if end[k] is not None and start[k] is not None and end[k] >= start[k] else None for k in FIELDS}


def stamp(value):
    try:
        result = dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
        return result.timestamp() if result.tzinfo is not None else None
    except (ValueError, TypeError, AttributeError, OverflowError, OSError):
        return None


def safe_label(value):
    return value if isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9_.:/-]{1,100}', value) else None


def measure(path, thread, completed=False, turn_id=None, now=None):
    """Only the selected rollout; direct turn counters preferred over thread delta."""
    if not plain(path) or not path.is_file():
        raise Unavailable('rollout_unavailable')
    meta = None
    previous = None
    seen_turn = False
    active = None
    selected = None
    tail = False
    now = time.time() if now is None else now
    with path.open('rb') as stream:
        size = os.fstat(stream.fileno()).st_size
        if size > MAX_FILE:
            raise Unavailable('rollout_size_limit')
        while stream.tell() < size:
            remaining = size - stream.tell()
            raw = stream.readline(min(MAX_LINE + 1, remaining))
            if len(raw) > MAX_LINE:
                raise Unavailable('record_size_limit')
            if not raw.endswith(b'\n'):
                if stream.tell() < size:
                    raise Unavailable('record_size_limit')
                tail = True
                break
            try:
                row = json.loads(raw)
            except (ValueError, UnicodeError, RecursionError):
                raise Unavailable('malformed_rollout') from None
            if not isinstance(row, dict):
                raise Unavailable('malformed_rollout')
            kind, data = row.get('type'), row.get('payload')
            if not isinstance(data, dict):
                continue
            if meta is None:
                if kind != 'session_meta' or data.get('id') != thread:
                    raise Unavailable('thread_metadata_mismatch')
                meta = data
                continue
            if kind == 'session_meta':
                # Forked history can contain an earlier thread's metadata.
                if active:
                    active['warnings'].add('copied_history')
                continue
            event = data.get('type') if kind == 'event_msg' else None
            if event in START:
                ident = data.get('turn_id')
                if not isinstance(ident, str) or not ident:
                    raise Unavailable('turn_boundary_missing')
                if active and active['terminal'] is None:
                    active['warnings'].add('overlapping_turns')
                    raise Unavailable('ambiguous_turn_boundary')
                if selected is not None and turn_id is not None:
                    break
                baseline = previous
                if baseline is None and not seen_turn and not meta.get('forked_from_id') and not meta.get('attached_thread'):
                    baseline = dict.fromkeys(FIELDS, 0)
                active = {'id': ident, 'start': stamp(row.get('timestamp')), 'baseline': baseline,
                          'last': None, 'direct': None, 'model': None, 'effort': None,
                          'terminal': None, 'duration': None, 'warnings': set()}
                seen_turn = True
                if turn_id is None or ident == turn_id:
                    selected = active
                continue
            if event == 'token_count':
                info = data.get('info')
                value = counters(info.get('total_token_usage')) if isinstance(info, dict) else None
                if value is not None:
                    if active and active['terminal'] is None:
                        if active['last'] and any(v is not None and active['last'][k] is not None and v < active['last'][k] for k, v in value.items()):
                            active['warnings'].add('counter_regression')
                        active['last'] = value
                    previous = value
                continue
            if not active or active['terminal'] is not None:
                continue
            if kind == 'turn_context' and data.get('turn_id') == active['id']:
                model, effort = safe_label(data.get('model')), safe_label(data.get('effort'))
                if active['model'] and model and active['model'] != model:
                    active['warnings'].add('model_changed')
                if active['effort'] and effort and active['effort'] != effort:
                    active['warnings'].add('effort_changed')
                active['model'], active['effort'] = model, effort
            if kind == 'token_usage_record' and data.get('thread_id') == thread and data.get('turn_id') == active['id']:
                value = counters(data.get('turn_token_usage'))
                if value is not None:
                    if active['direct'] and any(v is not None and active['direct'][k] is not None and v < active['direct'][k] for k, v in value.items()):
                        active['warnings'].add('counter_regression')
                    active['direct'] = value
            if kind == 'compacted' or event in ('context_compacted', 'thread_rolled_back'):
                active['warnings'].add('history_changed')
            if event in END:
                if data.get('turn_id') != active['id']:
                    raise Unavailable('terminal_turn_mismatch')
                active['terminal'] = event
                # Do not carry a stale baseline across a turn with no snapshot.
                if active['last'] is None:
                    previous = None
                duration = data.get('duration_ms')
                end = stamp(row.get('timestamp'))
                if type(duration) is int and duration >= 0:
                    active['duration'] = duration / 1000
                elif end is not None and active['start'] is not None and end >= active['start']:
                    active['duration'] = end - active['start']
    if not selected:
        raise Unavailable('turn_not_found')
    if not completed and (selected is not active or selected['terminal'] is not None):
        raise Unavailable('no_active_turn')
    if completed and selected['terminal'] is None:
        raise Unavailable('turn_not_completed')
    if 'counter_regression' in selected['warnings']:
        raise Unavailable('counter_regression')
    usage = selected['direct']
    source = 'turn_token_usage' if usage is not None else 'thread_total_delta'
    fallback = difference(selected['last'], selected['baseline'])
    if usage is None:
        usage = fallback
    elif any(usage[k] is not None and fallback[k] is not None and usage[k] != fallback[k] for k in FIELDS):
        selected['warnings'].add('sources_disagree')
    usage = usage.copy()
    for child, parent in [('cached_input_tokens', 'input_tokens'), ('reasoning_output_tokens', 'output_tokens')]:
        if usage[child] is not None and usage[parent] is not None and usage[child] > usage[parent]:
            usage[child] = None
            selected['warnings'].add('inconsistent_counters')
    if all(usage[k] is not None for k in ('input_tokens', 'output_tokens', 'total_tokens')) and usage['input_tokens'] + usage['output_tokens'] != usage['total_tokens']:
        usage['total_tokens'] = None
        selected['warnings'].add('inconsistent_counters')
    if all(v is None for v in usage.values()):
        raise Unavailable('no_attributable_usage')
    raw, cached = usage['input_tokens'], usage['cached_input_tokens']
    paired = raw is not None and cached is not None
    elapsed = selected['duration']
    if elapsed is None and not completed and selected['start'] is not None and now >= selected['start']:
        elapsed = now - selected['start']
    if tail:
        selected['warnings'].add('incomplete_log_tail')
    return {'status': 'MEASURED_PARTIAL', 'phase': 'RECORDED_TERMINAL' if completed else 'PRE_FINAL_SNAPSHOT',
            'source': source, 'scope': 'selected_thread_turn', 'model_context': None if 'model_changed' in selected['warnings'] else selected['model'],
            'effort_context': None if 'effort_changed' in selected['warnings'] else selected['effort'],
            **usage, 'uncached_input_tokens': raw - cached if paired else None,
            'cache_hit_percent': round(100 * cached / raw, 2) if paired and raw else None,
            'elapsed_seconds': round(elapsed, 3) if elapsed is not None else None,
            'warnings': sorted(selected['warnings']), 'note': 'Recorded usage only; may omit later or unrecorded work. Not subscription quota.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--home', type=Path, help='Explicit Codex home (default CODEX_HOME or ~/.codex)')
    parser.add_argument('--thread', help='Exact thread UUID; defaults to CODEX_THREAD_ID')
    parser.add_argument('--turn', help='Exact turn ID for historical report')
    parser.add_argument('--completed', action='store_true', help='Read terminal turn rather than the active turn')
    args = parser.parse_args()
    try:
        env_thread = os.environ.get('CODEX_THREAD_ID')
        thread = checked_id(args.thread or env_thread)
        if env_thread and checked_id(env_thread) != thread:
            raise Unavailable('thread_override_mismatch')
        if args.turn and not args.completed:
            raise Unavailable('explicit_turn_requires_completed')
        home = (args.home or Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex')).expanduser()
        result = measure(locate(home, thread), thread, args.completed, args.turn)
    except Unavailable as error:
        result = {'status': 'UNAVAILABLE', 'reason': str(error)}
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        result = {'status': 'UNAVAILABLE', 'reason': 'local_read_failed'}
    print(json.dumps(result, ensure_ascii=True, separators=(',', ':')))
    return 0 if result['status'] != 'UNAVAILABLE' else 2


if __name__ == '__main__':
    raise SystemExit(main())
