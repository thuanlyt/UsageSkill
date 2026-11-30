#!/usr/bin/env python3
"""Install or remove UsageSkill locally; automatic guidance is opt-in."""
import argparse
import os
from pathlib import Path
import stat
import tempfile
import uuid

ROOT = Path(__file__).resolve().parent
NAME = 'usage-skill'
FILES = ('SKILL.md', 'scripts/usage.py')
BEGIN = b'<!-- UsageSkill:begin -->'
END = b'<!-- UsageSkill:end -->'
BLOCK = b'\n\n' + BEGIN + b'\n## UsageSkill\nBefore the final response to substantive work, use the usage-skill skill once to append its measured pre-final Usage Report. Do not guess usage, bypass sandbox permissions, or retry solely to measure the report. If unavailable, finish normally and say why.\n' + END + b'\n'


def safe(path):
    if path.exists() or path.is_symlink():
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Refusing redirected path: ' + str(path))
    return path


def guidance_plan(home, removing):
    regular = safe(home / 'AGENTS.md')
    override = safe(home / 'AGENTS.override.md')
    choices = [regular, override] if removing else [override if override.is_file() and override.stat().st_size else regular]
    plans = []
    for path in choices:
        original = path.read_bytes() if path.exists() else b''
        if BEGIN in original or END in original:
            if original.count(BLOCK) != 1 or original.count(BEGIN) != 1 or original.count(END) != 1:
                raise ValueError('Modified UsageSkill block; edit manually: ' + str(path))
            if removing:
                plans.append((path, original, original.replace(BLOCK, b'', 1)))
        elif not removing:
            if len(original) + len(BLOCK) > 32768:
                raise ValueError('Global instructions exceed default discovery budget; add guidance manually.')
            original.decode('utf-8')
            plans.append((path, original, original + BLOCK))
    return plans


def apply_guidance(plans):
    for path, original, replacement in plans:
        safe(path.parent).mkdir(parents=True, exist_ok=True)
        safe(path)
        if (path.read_bytes() if path.exists() else b'') != original:
            raise ValueError('Global instructions changed; retry after review.')
        if path.exists():
            backup = path.with_name(path.name + '.usageskill-backup-' + uuid.uuid4().hex)
            with backup.open('xb') as stream:
                stream.write(original)
            print('Backup:', backup)
        fd, name = tempfile.mkstemp(prefix='.usageskill-', dir=path.parent)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(replacement)
            if path.exists():
                os.chmod(name, stat.S_IMODE(path.stat().st_mode))
            os.replace(name, path)
        finally:
            Path(name).unlink(missing_ok=True)
        print('Updated:', path)


def install(target, removing=False):
    source = ROOT / 'skills' / NAME
    safe(target.parent)
    safe(target)
    safe(target / 'scripts')
    expected = {rel: (source / rel).read_bytes() for rel in FILES}
    if target.exists():
        for rel, content in expected.items():
            path = safe(target / rel)
            if not path.is_file() or path.read_bytes() != content:
                raise ValueError('Existing skill differs; preserve it and review manually: ' + str(target))
        if removing:
            for rel in FILES:
                (target / rel).unlink()
            for directory in (target / 'scripts', target):
                try:
                    directory.rmdir()
                except OSError:
                    pass
            print('Removed matching skill files:', target)
        else:
            print('Already installed:', target)
        return
    if removing:
        print('Skill not installed:', target)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    target.mkdir()
    created = []
    try:
        (target / 'scripts').mkdir()
        for rel, content in expected.items():
            path = target / rel
            with path.open('xb') as stream:
                created.append(path)
                stream.write(content)
    except OSError:
        for path in created:
            path.unlink(missing_ok=True)
        for directory in (target / 'scripts', target):
            try:
                directory.rmdir()
            except OSError:
                pass
        raise
    print('Installed:', target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('install', 'uninstall'))
    parser.add_argument('--automatic', action='store_true', help='Also add/remove the exact managed global AGENTS.md block, with backup.')
    parser.add_argument('--legacy', action='store_true', help='Use CODEX_HOME/skills instead of ~/.agents/skills for older Codex.')
    parser.add_argument('--codex-home', type=Path, default=Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex'))
    parser.add_argument('--skills-dir', type=Path, help='Explicit skill parent directory.')
    args = parser.parse_args()
    home = args.codex_home.expanduser()
    parent = (args.skills_dir or (home / 'skills' if args.legacy else Path.home() / '.agents' / 'skills')).expanduser()
    try:
        safe(home)
        safe(parent.parent)
        plans = guidance_plan(home, args.action == 'uninstall') if args.automatic else []
        install(parent / NAME, args.action == 'uninstall')
        apply_guidance(plans)
    except (OSError, ValueError, UnicodeError) as error:
        print('Incomplete:', error, '\nReview any changes printed above; no credential or runtime changes were requested.')
        return 1
    print('Restart Codex or start a new conversation to reload instructions.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
