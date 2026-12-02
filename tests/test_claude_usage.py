import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import uuid

SCRIPT = Path(__file__).resolve().parents[1] / 'skills/usage-skill-claude/scripts/usage.py'
spec = importlib.util.spec_from_file_location('claude_usage', SCRIPT)
u = importlib.util.module_from_spec(spec)
spec.loader.exec_module(u)
SID = str(uuid.uuid4())


def user(content='task', **extra):
    return dict(type='user', sessionId=SID, message=dict(role='user', content=content), **extra)


def assistant(req='r1', mid='m1', counts=(10, 20, 70, 5), **extra):
    return dict(type='assistant', sessionId=SID, requestId=req, message=dict(role='assistant', id=mid, model='claude-example', usage=dict(zip(u.FIELDS, counts))), **extra)


class ClaudeUsageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.path = self.home / 'projects' / 'project with spaces' / (SID + '.jsonl')
        self.path.parent.mkdir(parents=True)

    def run_rows(self, *rows):
        self.path.write_text(''.join(json.dumps(r) + '\n' for r in rows), encoding='utf-8')
        return u.measure(u.locate(self.home, SID), SID)

    def test_totals(self):
        r = self.run_rows(user(), assistant())
        self.assertEqual((r['input_tokens'], r['total_tokens'], r['cache_hit_percent']), (100, 105, 70.0))
        self.assertEqual(r['uncached_input_tokens'], 30)
        self.assertIsNone(r['reasoning_tokens'])

    def test_duplicate_stream_and_alias(self):
        r = self.run_rows(user(), assistant(counts=(10,20,70,1)), assistant(), assistant(req=None), assistant('r2','m2',(5,0,95,10)))
        self.assertEqual((r['requests'], r['total_tokens'], r['cache_hit_percent']), (2,215,82.5))

    def test_turn_boundary_and_tool_results(self):
        r = self.run_rows(user('old'), assistant('old','old'), user(), assistant(), user([{'type':'tool_result','content':'SECRET'}]), user('meta',isMeta=True), assistant('r2','m2'))
        self.assertEqual(r['requests'], 2)
        self.assertNotIn('SECRET', json.dumps(r))

    def test_sidechain(self):
        r = self.run_rows(user(), assistant(), assistant('r2','m2',isSidechain=True))
        self.assertEqual(r['requests'], 1)

    def test_conflict(self):
        with self.assertRaisesRegex(u.Unavailable, 'CONFLICTING_COUNTERS'):
            self.run_rows(user(), assistant(), assistant(counts=(11,19,70,5)))

    def test_missing_usage(self):
        a = assistant(); del a['message']['usage']['output_tokens']
        with self.assertRaisesRegex(u.Unavailable, 'COUNTERS_MISSING'):
            self.run_rows(user(), a)

    def test_zero_placeholder_with_nested_cache(self):
        a = assistant(counts=(0,0,0,0)); a['message']['usage']['cache_creation'] = {'ephemeral_5m_input_tokens':20}
        self.assertEqual(self.run_rows(user(), a, assistant())['total_tokens'],105)

    def test_no_usage(self):
        with self.assertRaisesRegex(u.Unavailable, 'NO_RECORDED_USAGE'):
            self.run_rows(user())

    def test_mismatch(self):
        a = assistant(); a['sessionId'] = str(uuid.uuid4())
        with self.assertRaisesRegex(u.Unavailable, 'SESSION_MISMATCH'):
            self.run_rows(user(), a)

    def test_duplicate_session(self):
        self.run_rows(user(), assistant())
        second = self.path.parent.parent / 'other' / self.path.name
        second.parent.mkdir(); second.touch()
        with self.assertRaisesRegex(u.Unavailable, 'SESSION_NOT_UNIQUE'):
            u.locate(self.home, SID)

    def test_partial_line(self):
        self.run_rows(user(), assistant())
        with self.path.open('ab') as f: f.write(b'{')
        with self.assertRaisesRegex(u.Unavailable, 'INCOMPLETE_TRANSCRIPT'):
            u.measure(self.path, SID)

    def test_bad_uuid(self):
        with self.assertRaisesRegex(u.Unavailable, 'INVALID_SESSION'):
            u.session_id('../secret')


if __name__ == '__main__':
    unittest.main()
