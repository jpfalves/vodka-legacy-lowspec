"""Reconstruct an inspectable Legacy port candidate; never package a merge automatically."""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = 'da4549a766325faecbd58d7c0b830b1614d2b44b'
BASE_TREE = '204f8129ac662a9edfa45b92cbc3151420365c88'
TARGET = 'e71f45ab581e2a6e4562e3dd4413ee72a29add5b'
TARGET_TREE = 'd4bbacb175fa07b8cfcdbc541c1ba566a2a7be12'
LEGACY_TREE = '3ec96f22c9cd5a36cf7ef46d810ba8e80e87e78f'


def git(repo, *args, check=True, input=None):
    return subprocess.run(['git', '-c', 'core.autocrlf=false', '-c', 'core.longpaths=true',
                           '-c', 'user.name=LowSpec source reconstruction',
                           '-c', 'user.email=lowspec-reconstruction@example.invalid',
                           '-c', 'commit.gpgSign=false', '-C', str(repo), *map(str, args)],
                          check=check, input=input, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, encoding='utf-8')


def value(repo, *args):
    return git(repo, *args).stdout.strip()


def verify_pin(repo, commit, tree):
    got = value(repo, 'rev-parse', f'{commit}^{{tree}}')
    if got != tree:
        raise ValueError(f'Source tree mismatch: {commit}: {got} != {tree}')


def merge_candidate(repo, output, base, target, legacy_tree):
    if output.exists():
        raise ValueError(f'Output must not exist: {output}')
    if value(repo, 'merge-base', base, target) != base:
        raise ValueError('Unexpected ancestry; refusing to guess a merge base')
    # The synthetic commit has the exact upstream base as parent and the
    # independently replayed Legacy tree as payload; no upstream history is rewritten.
    legacy = value(repo, 'commit-tree', legacy_tree, '-p', base,
                   '-m', 'Synthetic verified Legacy integration tree')
    git(repo, 'worktree', 'add', '--detach', output, target)
    result = git(output, 'merge', '--no-ff', '--no-commit', '--no-edit', legacy, check=False)
    # NUL-separated output supports names with spaces and separators.
    unmerged = git(output, 'diff', '--name-only', '--diff-filter=U', '-z').stdout.split('\0')
    conflicts = sorted(set(name for name in unmerged if name))
    if result.returncode and not conflicts:
        raise RuntimeError(f'Git merge failed without an actionable conflict: {result.stderr}')
    report = {'upstream_base': base, 'upstream_target': target,
              'legacy_tree': legacy_tree, 'legacy_commit': legacy,
              'merge_exit': result.returncode, 'conflict_paths': conflicts,
              'candidate_tree': None if conflicts else value(output, 'write-tree'),
              'runtime_verified': False, 'windows_build_verified': False,
              'hardware_verified': False, 'production_ready': False}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--vodka', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    repo, out, report = [p.resolve() for p in (args.vodka, args.out, args.report)]
    if out.exists() or report.exists():
        raise SystemExit('Use a fresh worktree and report destination.')
    verify_pin(repo, BASE, BASE_TREE)
    verify_pin(repo, TARGET, TARGET_TREE)
    if value(repo, 'merge-base', BASE, TARGET) != BASE:
        raise SystemExit('0.8.1 is not an ancestor of the authorized 0.9.0 commit.')
    wrapper = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix='lowspec090-replay-') as temp:
        temp = Path(temp)
        subprocess.run([sys.executable, str(wrapper / 'prepare-vodka081.py'),
                        '--vodka', str(repo), '--out', str(temp / 'legacy'),
                        '--ledger', str(temp / 'legacy.json')], check=True)
        ledger = json.loads((temp / 'legacy.json').read_text(encoding='utf-8'))
        if ledger['source_tree'] != LEGACY_TREE:
            raise SystemExit('Legacy reference tree mismatch; refusing to merge.')
        result = merge_candidate(repo, out, BASE, TARGET, LEGACY_TREE)
    result.update({'upstream_base_tree': BASE_TREE, 'upstream_target_tree': TARGET_TREE})
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2))
    if result['conflict_paths']:
        raise SystemExit(3)
    print('Clean mechanical merge only: code review, tests, LowSpec integration and build are still required.')


if __name__ == '__main__':
    main()
