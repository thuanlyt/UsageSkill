import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('usage', Path(__file__).parents[1] / 'skills/usage-skill/scripts/usage.py')
u = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(u)
THREAD = '11111111-1111-4111-8111-111111111111'
OTHER = '22222222-2222-4222-8222-222222222222'


def row(kind, data):
    return {'timestamp': '2026-11-30T00:00:00Z', 'type': kind, 'payload': data}


def event(kind, **data):
    return row('event_msg', {'type': kind, **data})


def usage(n, cached=0):
    return dict(input_tokens=n, cached_input_tokens=cached, output_tokens=10,
                reasoning_output_tokens=2, total_tokens=n + 10)


def token(n, cached=0):
    return event('token_count', info={'total_token_usage': usage(n, cached), 'last_token_usage': usage(999999)})


class UsageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.folder = self.home / 'sessions' / '2026' / '11' / '30'
        self.folder.mkdir(parents=True)
        self.path = self.folder / ('rollout-2026-11-30T00-00-00-' + THREAD + '.jsonl')

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, *rows, meta=None, tail=b''):
        rows = (row('session_meta', {'id': THREAD, **(meta or {})}), *rows)
        self.path.write_bytes(b''.join((json.dumps(r) + '\n').encode() for r in rows) + tail)

    def test_current_delta_no_double_count(self):
        self.write(event('task_started', turn_id='a'), token(100, 20), event('task_complete', turn_id='a'),
                   event('task_started', turn_id='b'), row('turn_context', {'turn_id': 'b', 'model': 'gpt-test', 'effort': 'high'}),
                   token(180, 60), token(180, 60))
        result = u.measure(u.locate(self.home, THREAD), THREAD)
        self.assertEqual(result['input_tokens'], 80)
        self.assertEqual(result['cached_input_tokens'], 40)
        self.assertEqual(result['total_tokens'], 80)
        self.assertEqual(result['cache_hit_percent'], 50)
        self.assertEqual(result['model_context'], 'gpt-test')
        self.assertEqual(result['phase'], 'PRE_FINAL_SNAPSHOT')
        self.assertIsNone(result['cache_write_input_tokens'])

    def test_direct_turn_record_preferred(self):
        self.write(event('task_started', turn_id='a'), token(20),
                   row('token_usage_record', {'thread_id': THREAD, 'turn_id': 'a', 'turn_token_usage': usage(40, 5)}),
                   row('token_usage_record', {'thread_id': OTHER, 'turn_id': 'a', 'turn_token_usage': usage(900)}))
        result = u.measure(self.path, THREAD)
        self.assertEqual(result['source'], 'turn_token_usage')
        self.assertEqual(result['input_tokens'], 40)
        self.assertIn('sources_disagree', result['warnings'])

    def test_terminal_only_when_requested(self):
        self.write(event('turn_started', turn_id='a'), token(20), event('turn_complete', turn_id='a', duration_ms=500))
        with self.assertRaisesRegex(u.Unavailable, 'no_active_turn'):
            u.measure(self.path, THREAD)
        result = u.measure(self.path, THREAD, completed=True)
        self.assertEqual(result['elapsed_seconds'], .5)
        self.assertEqual(result['phase'], 'RECORDED_TERMINAL')

    def test_historical_exact_turn(self):
        self.write(event('task_started', turn_id='a'), token(20), event('task_complete', turn_id='a'),
                   event('task_started', turn_id='b'), token(500))
        self.assertEqual(u.measure(self.path, THREAD, completed=True, turn_id='a')['input_tokens'], 20)
        with self.assertRaisesRegex(u.Unavailable, 'turn_not_completed'):
            u.measure(self.path, THREAD, completed=True)

    def test_fork_has_no_zero_baseline(self):
        self.write(event('task_started', turn_id='a'), token(20), meta={'forked_from_id': OTHER})
        with self.assertRaisesRegex(u.Unavailable, 'no_attributable_usage'):
            u.measure(self.path, THREAD)

    def test_missing_previous_snapshot(self):
        self.write(event('task_started', turn_id='a'), token(20), event('task_complete', turn_id='a'),
                   event('task_started', turn_id='b'), event('task_complete', turn_id='b'), event('task_started', turn_id='c'), token(80))
        with self.assertRaisesRegex(u.Unavailable, 'no_attributable_usage'):
            u.measure(self.path, THREAD)

    def test_regression_and_overlap(self):
        self.write(event('task_started', turn_id='a'), token(20), token(10))
        with self.assertRaisesRegex(u.Unavailable, 'counter_regression'):
            u.measure(self.path, THREAD)
        self.write(event('task_started', turn_id='a'), event('task_started', turn_id='b'))
        with self.assertRaisesRegex(u.Unavailable, 'ambiguous_turn_boundary'):
            u.measure(self.path, THREAD)

    def test_partial_tail_and_privacy(self):
        self.write(event('task_started', turn_id='a'), token(20),
                   row('response_item', {'text': 'SECRET PROMPT'}), tail=b'{"incomplete":')
        result = u.measure(self.path, THREAD)
        self.assertIn('incomplete_log_tail', result['warnings'])
        self.assertNotIn('SECRET PROMPT', json.dumps(result))
        self.assertNotIn(THREAD, json.dumps(result))

    def test_ambiguity_and_mismatch(self):
        self.write(event('task_started', turn_id='a'), token(20))
        other = self.folder / ('rollout-duplicate-' + THREAD + '.jsonl')
        other.write_bytes(self.path.read_bytes())
        with self.assertRaisesRegex(u.Unavailable, 'ambiguous_rollout'):
            u.locate(self.home, THREAD)
        with self.assertRaisesRegex(u.Unavailable, 'thread_metadata_mismatch'):
            u.measure(self.path, OTHER)

    def test_limit_and_invalid_fields(self):
        self.write(event('task_started', turn_id='a'), token(20, 30))
        self.assertIsNone(u.measure(self.path, THREAD)['cached_input_tokens'])
        with patch.object(u, 'MAX_FILE', 1), self.assertRaisesRegex(u.Unavailable, 'rollout_size_limit'):
            u.measure(self.path, THREAD)

    def test_id_validation(self):
        self.assertEqual(u.checked_id(THREAD), THREAD)
        with self.assertRaises(u.Unavailable):
            u.checked_id('../auth.json')


if __name__ == '__main__':
    unittest.main()
