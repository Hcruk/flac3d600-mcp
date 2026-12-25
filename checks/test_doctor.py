import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import doctor


class Detection(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / '测试 安装'
        self.root.mkdir()

    def fake(self, name):
        file = self.root / name / 'exe64' / doctor.EXE
        file.parent.mkdir(parents=True)
        file.touch()
        return file

    def test_missing(self):
        with self.assertRaises(ValueError):
            doctor.select(None, [self.root])

    def test_distinct_versions(self):
        first = self.fake('FLAC3D 6.00')
        second = self.fake('FLAC3D600')
        with self.assertRaises(ValueError):
            doctor.select(None, [self.root])
        self.assertEqual(doctor.select(str(second), [self.root]), second)
        self.assertNotEqual(first, second)

    def test_nonstandard(self):
        custom = self.fake('自选 安装位置')
        self.assertEqual(doctor.select(str(custom), []), custom)

    def test_no_silent_fallback(self):
        valid = self.fake('FLAC3D')
        self.assertEqual(doctor.select(None, [self.root, self.root]), valid)
        with self.assertRaises(ValueError):
            doctor.select(str(self.root / 'missing'), [self.root])

    def test_workspace(self):
        target = self.root / '研究 模型'
        self.assertEqual(doctor.workspace(target), target)
        self.assertFalse(target.exists())
        for path in (Path('.'), Path(target.anchor), Path.home(), self.fake('模型')):
            with self.assertRaises(ValueError):
                doctor.workspace(path)


if __name__ == '__main__':
    unittest.main()
