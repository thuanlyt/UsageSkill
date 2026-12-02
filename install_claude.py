#!/usr/bin/env python3
"""Install the Claude Code skill; opt in to reversible CLAUDE.md guidance."""
import argparse
import os
from pathlib import Path
import stat
import tempfile
import uuid

NAME = 'usage-skill-claude'
FILES = ('SKILL.md', 'scripts/usage.py')
BEGIN = b'<!-- UsageSkill-Claude:begin -->'
END = b'<!-- UsageSkill-Claude:end -->'
BLOCK = b'\n\n' + BEGIN + b'\n## UsageSkill for Claude Code\nImmediately before the final response to substantive work, invoke usage-skill-claude once to append its measured pre-final Usage Report. Never guess usage or bypass permissions. If unavailable, finish normally and say why.\n' + END + b'\n'


def safe(path):
    if path.is_symlink() or (path.exists() and getattr(path.lstat(), 'st_file_attributes', 0) & 0x400):
        raise ValueError('Refusing redirected path: ' + str(path))
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('install', 'uninstall'))
    parser.add_argument('--automatic', action='store_true')
    parser.add_argument('--claude-home', type=Path, default=Path(os.environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude'))
    args = parser.parse_args(argv)
    removing = args.action == 'uninstall'
    try:
        home = safe(args.claude_home.expanduser())
        parent = safe(home / 'skills')
        target = safe(parent / NAME)
        safe(target / 'scripts')
        source = Path(__file__).resolve().parent / 'skills' / NAME
        contents = {rel: (source / rel).read_bytes() for rel in FILES}
        for rel, data in contents.items():
            dest = safe(target / rel)
            if target.exists() and (not dest.is_file() or dest.read_bytes() != data):
                raise ValueError('Existing skill differs; review manually: ' + str(target))
        guidance = safe(home / 'CLAUDE.md') if args.automatic else None
        if guidance is not None:
            old = guidance.read_bytes() if guidance.exists() else b''
            old.decode('utf-8')
            if BEGIN in old or END in old:
                if old.count(BLOCK) != 1 or old.count(BEGIN) != 1 or old.count(END) != 1:
                    raise ValueError('Managed guidance differs; review manually.')
                new = old.replace(BLOCK, b'', 1) if removing else old
            else:
                new = old if removing else old + BLOCK
        if removing and target.exists():
            for rel in FILES:
                (target / rel).unlink()
            for directory in (target / 'scripts', target):
                try:
                    directory.rmdir()
                except OSError:
                    pass
        elif not removing and not target.exists():
            parent.mkdir(parents=True, exist_ok=True)
            target.mkdir()
            created = []
            try:
                (target / 'scripts').mkdir()
                for rel, data in contents.items():
                    with (target / rel).open('xb') as stream:
                        created.append(target / rel)
                        stream.write(data)
            except OSError:
                for path in created:
                    path.unlink(missing_ok=True)
                for directory in (target / 'scripts', target):
                    try:
                        directory.rmdir()
                    except OSError:
                        pass
                raise
        if guidance is not None and old != new:
            home.mkdir(parents=True, exist_ok=True)
            safe(guidance)
            if (guidance.read_bytes() if guidance.exists() else b'') != old:
                raise ValueError('CLAUDE.md changed; review before retrying.')
            if guidance.exists():
                backup = guidance.with_name('CLAUDE.md.usageskill-backup-' + uuid.uuid4().hex)
                with backup.open('xb') as stream:
                    stream.write(old)
                print('Backup:', backup)
            fd, name = tempfile.mkstemp(prefix='.usageskill-', dir=home)
            try:
                with os.fdopen(fd, 'wb') as stream:
                    stream.write(new)
                if guidance.exists():
                    os.chmod(name, stat.S_IMODE(guidance.stat().st_mode))
                os.replace(name, guidance)
            finally:
                Path(name).unlink(missing_ok=True)
        print('Done. Start a new Claude Code conversation to reload guidance.')
        return 0
    except (OSError, ValueError, UnicodeError) as error:
        print('Incomplete:', error, '\nReview any local changes before retrying.')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
