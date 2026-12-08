import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from cloud_storage import ephemeral_enabled, validate_database_url


class CloudStorageTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        base = Path(directory.name)
        self.temporary = base / 'tmp'
        self.persistent = base / 'data'
        self.temporary.mkdir()
        self.persistent.mkdir()

    def validate(self, path, ephemeral):
        url = 'sqlite:///' + path.as_posix().removeprefix(path.drive)
        return validate_database_url(url, ephemeral, temporary_root=self.temporary,
                                     persistent_root=self.persistent)

    def test_explicit_flag_values(self):
        for value in ('1', 'true', ' TRUE '):
            self.assertTrue(ephemeral_enabled(value))
        for value in (None, '0', 'false', ' FALSE '):
            self.assertFalse(ephemeral_enabled(value))
        for value in ('', 'yes', '2'):
            with self.assertRaisesRegex(RuntimeError, 'ALLOW_EPHEMERAL_DB'):
                ephemeral_enabled(value)

    def test_temporary_creates_parent_and_normalizes_path(self):
        parent = self.temporary / 'app'
        database = parent / 'shopora.db'
        self.assertEqual(self.validate(database, ephemeral_enabled('true')),
                         'sqlite:///' + database.resolve().as_posix())
        self.assertTrue(parent.is_dir())

    def test_persistent_requires_existing_parent(self):
        self.validate(self.persistent / 'shopora.db', False)
        with self.assertRaisesRegex(RuntimeError, 'writable SQLite file'):
            self.validate(self.persistent / 'missing' / 'shopora.db', False)
        self.assertFalse((self.persistent / 'missing').exists())

    def test_rejects_wrong_mode_and_paths_outside_root(self):
        for path, ephemeral in ((self.temporary / 'shopora.db', False),
                                (self.persistent / 'shopora.db', True),
                                (self.temporary / '..' / 'data' / 'shopora.db', True),
                                (self.temporary, True)):
            with self.subTest(path=path, ephemeral=ephemeral):
                with self.assertRaisesRegex(RuntimeError, 'writable SQLite file'):
                    self.validate(path, ephemeral)

    def test_rejects_non_file_sqlite_formats(self):
        for url in ('sqlite:///relative.db', 'sqlite:///:memory:',
                    'sqlite:////tmp/shopora.db?uri=true', 'postgresql://localhost/shopora'):
            with self.subTest(url=url):
                with self.assertRaisesRegex(RuntimeError, 'writable SQLite file'):
                    validate_database_url(url, True, temporary_root=self.temporary)
