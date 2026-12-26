import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('prep', Path(__file__).with_name('prepare-lowspec090.py'))
prep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prep)


class TestPort(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        prep.git(self.repo, 'init')
        self.write('mesh.txt', 'original\n')
        self.write('upstream.txt', 'original\n')
        self.base = self.commit('base')
        self.write('mesh.txt', 'legacy\n')
        self.legacy = self.commit('legacy')
        self.legacy_tree = prep.value(self.repo, 'rev-parse', 'HEAD^{tree}')
        prep.git(self.repo, 'checkout', '--detach', self.base)

    def write(self, path, contents):
        (self.repo / path).write_text(contents, encoding='utf-8')

    def commit(self, title):
        prep.git(self.repo, 'add', '-A')
        prep.git(self.repo, 'commit', '-m', title)
        return prep.value(self.repo, 'rev-parse', 'HEAD')

    def test_clean(self):
        self.write('upstream.txt', 'new upstream\n')
        target = self.commit('target')
        output = self.root / 'out'
        result = prep.merge_candidate(self.repo, output, self.base, target, self.legacy_tree)
        self.assertEqual(result['conflict_paths'], [])
        self.assertIsNotNone(result['candidate_tree'])
        self.assertEqual((output / 'mesh.txt').read_text(), 'legacy\n')
        self.assertEqual((output / 'upstream.txt').read_text(), 'new upstream\n')
        self.assertFalse(result['production_ready'])
        self.assertFalse(result['windows_build_verified'])
        self.assertEqual(prep.value(self.repo, 'rev-parse', 'HEAD'), target)

    def test_conflict(self):
        self.write('mesh.txt', 'new upstream\n')
        target = self.commit('target')
        result = prep.merge_candidate(self.repo, self.root / 'out', self.base, target, self.legacy_tree)
        self.assertEqual(result['conflict_paths'], ['mesh.txt'])
        self.assertIsNone(result['candidate_tree'])
        self.assertFalse(result['production_ready'])

    def test_pin_mismatch(self):
        with self.assertRaises(ValueError):
            prep.verify_pin(self.repo, self.base, '0' * 40)

    def test_refuses_existing_dir(self):
        with self.assertRaises(ValueError):
            prep.merge_candidate(self.repo, self.repo, self.base, self.legacy, self.legacy_tree)


if __name__ == '__main__':
    unittest.main()
