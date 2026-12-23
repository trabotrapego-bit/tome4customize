"""Platform-independent runner path/hash test for Linux and Windows fixtures."""
import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path

RUNNER = Path(__file__).resolve().parents[2] / "overhaul/benchmarks/randboss/run_fixture.py"
spec = importlib.util.spec_from_file_location("render_fixture", RUNNER)
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class FixturePaths(unittest.TestCase):
    def test_platform_relocation_preserves_save_hash(self):
        for windows, src_name, target_name in (
                (True, ".t-engine", "T-Engine"),
                (False, "T-Engine", ".t-engine")):
            with self.subTest(windows=windows), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                path = root / src_name / "4.0/tome/save/arenaobserver/game.teag"
                path.parent.mkdir(parents=True)
                with zipfile.ZipFile(path, "w") as f:
                    f.writestr("main", b"fixed")
                expected = fixture.hashes(root)
                key = next(iter(expected))
                self.assertTrue(key.startswith(".t-engine/"))
                self.assertEqual(fixture.fixture_file(root, key), path)
                fixture.WINDOWS, fixture.SAVE_ROOT = windows, target_name
                fixture.platform_clone(root)
                fixture.settings(root, 100)
                self.assertEqual(fixture.hashes(root), expected)
                self.assertTrue((root / target_name / "4.0/settings/resolution.cfg").is_file())
                self.assertFalse((root / src_name).exists())


if __name__ == "__main__":
    unittest.main()
