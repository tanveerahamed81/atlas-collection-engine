"""Check the intended Git content for forbidden evidence and credential material.

This is a targeted release guard, not a general secret scanner.
"""
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
DENIED_DIRS = {'project_sources', 'work-evidence', 'recovered', 'artifacts', 'runs', 'node_modules', '.venv'}
DENIED_SUFFIXES = {'.sqlite3', '.db', '.pem', '.key', '.map', '.mp4', '.mp3', '.bin'}
PRIVATE_KEY = re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----')
TOKEN = re.compile(rb'\b(?:ghp_|github_pat_)[A-Za-z0-9_]{20,}\b')

def main():
    files = subprocess.check_output(['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'], cwd=ROOT).decode().split('\0')
    problems, checked = [], set()
    for name in files:
        if not name or name in checked:
            continue
        checked.add(name)
        path = ROOT / name
        if not path.is_file():
            continue
        if path.is_symlink() or DENIED_DIRS.intersection(path.relative_to(ROOT).parts) or path.suffix in DENIED_SUFFIXES or path.name in ('known_hosts', '.env'):
            problems.append(name + ': disallowed file category')
            continue
        data = path.read_bytes()
        if PRIVATE_KEY.search(data) or TOKEN.search(data):
            problems.append(name + ': credential marker')
        if len(data) > 2_000_000:
            problems.append(name + ': unreviewed large file')
    for problem in problems:
        print(problem)
    print(f'Checked {len(checked)} intended Git files; {len(problems)} release-guard findings.')
    return bool(problems)

if __name__ == '__main__':
    sys.exit(main())
