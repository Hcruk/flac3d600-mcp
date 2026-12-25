"""Run locally with Python 3.12+ and the MCP dependency. No engine needed."""
import asyncio
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import server as app


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = self.base / 'workspace'
        self.folder = self.root / 'case'
        self.folder.mkdir(parents=True)
        self.entry = self.folder / 'entry.dat'
        self.entry.write_text('model new')
        self.outside = self.base / 'outside.dat'
        self.outside.write_text('test')
        self.run = app.Run(self.base / 'run', {})
        self.run.directory.mkdir()
        self.enterContext(patch.multiple(app, WORKSPACE=self.root, DIAGNOSTICS=False))

    def test_missing_config(self):
        for path in (None, Path(self.root.anchor)):
            with patch.object(app, 'WORKSPACE', path):
                self.assertFalse(app.workspace_ready())
        with patch.object(app, 'ENGINE', None):
            with self.assertRaises(ValueError):
                asyncio.run(app.run_dat('case/entry.dat'))

    def test_boundaries(self):
        self.assertEqual(app.workspace_path('case/entry.dat'), self.entry)
        for value in ('../outside.dat', str(self.outside), 'case/entry.dat:stream',
                      'case/missing.dat', 'case/../outside.dat', 'case/.env'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                app.workspace_path(value)

    def test_command_paths(self):
        for value in ("a'b.dat", "x\ny.dat", '[x].dat'):
            with self.assertRaises(ValueError):
                app.flac_path(Path(value))

    def test_invalid_requests(self):
        with patch.object(app, 'engine_ready', return_value=True):
            for options in (dict(case_directory='.'), dict(history_names=["a'b"]),
                            dict(history_names=['a','a']), dict(timeout_seconds=0)):
                with self.subTest(options=options), self.assertRaises(ValueError):
                    asyncio.run(app.run_dat('case/entry.dat', **options))

    def test_hard_link(self):
        linked = self.folder / 'linked.dat'
        linked.hardlink_to(self.outside)
        with self.assertRaises(ValueError):
            app.workspace_path(str(linked))

    def test_directory_link(self):
        link = self.folder / 'other'
        target = self.base / 'separate'
        target.mkdir()
        (target / 'outside.dat').touch()
        try:
            link.symlink_to(target, target_is_directory=True)
        except OSError:
            import _winapi
            _winapi.CreateJunction(str(target), str(link))
        with self.assertRaises(ValueError):
            app.workspace_path(str(link / 'outside.dat'))
        with self.assertRaises(ValueError):
            app.stage_case(self.run, self.entry, self.folder)

    def test_reject_extra_files(self):
        for i, name in enumerate(('.env','plugin.dll','private.key','other.py')):
            with self.subTest(name=name):
                run = app.Run(self.base / str(i), {})
                run.directory.mkdir()
                extra = self.folder / name
                extra.touch()
                with self.assertRaises(ValueError):
                    app.stage_case(run, self.entry, self.folder)
                extra.unlink()

    def test_valid_tree(self):
        (self.folder / 'sub').mkdir()
        (self.folder / 'sub' / 'data.csv').write_text('1')
        case, startup = app.stage_case(self.run, self.entry, self.folder)
        self.assertTrue(startup.exists())
        self.assertEqual((case / 'sub' / 'data.csv').read_text(), '1')

    def test_environment(self):
        with patch.dict(os.environ, {'TEST_PRIVATE_VALUE': 'test'}):
            self.assertNotIn('TEST_PRIVATE_VALUE', app.child_environment())

    def test_diagnostics(self):
        (self.run.directory / 'engine.log').write_text('local detail')
        with patch.dict(app.state.runs, {'id': self.run}):
            self.assertEqual(app.get_run_status('id')['log_tail'], '')
            with patch.object(app, 'DIAGNOSTICS', True):
                self.assertIn('local detail', app.get_run_status('id')['log_tail'])


if __name__ == '__main__':
    unittest.main()

