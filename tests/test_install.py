import importlib.util
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location('installer', Path(__file__).parents[1] / 'install.py')
i = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(i)


class InstallTests(unittest.TestCase):
    def test_install_uninstall_preserves_other_files(self):
        with tempfile.TemporaryDirectory() as root:
            target = Path(root) / 'skills' / i.NAME
            i.install(target)
            i.install(target)
            unrelated = target / 'custom.txt'
            unrelated.write_text('keep')
            i.install(target, True)
            self.assertEqual(unrelated.read_text(), 'keep')

    def test_modified_skill_refused(self):
        with tempfile.TemporaryDirectory() as root:
            target = Path(root) / i.NAME
            i.install(target)
            (target / 'SKILL.md').write_text('custom')
            with self.assertRaises(ValueError):
                i.install(target, True)
            self.assertEqual((target / 'SKILL.md').read_text(), 'custom')

    def test_guidance_reversible_and_idempotent(self):
        with tempfile.TemporaryDirectory() as root:
            home = Path(root)
            path = home / 'AGENTS.override.md'
            path.write_bytes(b'Existing instructions\r\n')
            i.apply_guidance(i.guidance_plan(home, False))
            self.assertIn(i.BLOCK, path.read_bytes())
            self.assertEqual(i.guidance_plan(home, False), [])
            i.apply_guidance(i.guidance_plan(home, True))
            self.assertEqual(path.read_bytes(), b'Existing instructions\r\n')
            self.assertEqual(len(list(home.glob('*.usageskill-backup-*'))), 2)

    def test_modified_block_refused(self):
        with tempfile.TemporaryDirectory() as root:
            home = Path(root)
            path = home / 'AGENTS.md'
            path.write_bytes(i.BEGIN + b'edited' + i.END)
            with self.assertRaises(ValueError):
                i.guidance_plan(home, True)


if __name__ == '__main__':
    unittest.main()
