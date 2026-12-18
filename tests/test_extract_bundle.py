import io
import os
from pathlib import Path
import stat
import tarfile
import tempfile
import unittest

from scripts.extract_bundle import extract, REQUIRED, MOUNTS


class TestExtractBundle(unittest.TestCase):
    def make_archive(self, path, extra=None):
        with tarfile.open(path, "w:gz") as archive:
            for filename in sorted(REQUIRED):
                body = b"public test content"
                info = tarfile.TarInfo("./" + filename)
                info.size = len(body)
                info.mode = 0o600
                archive.addfile(info, io.BytesIO(body))
            if extra:
                archive.addfile(extra, io.BytesIO(b"") if extra.isfile() else None)

    def test_private_umask_and_public_mounts(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive = root / "bundle.tar.gz"
            self.make_archive(archive)
            destination = root / "deployment"
            old = os.umask(0o077)
            try:
                destination.mkdir()
                extract(archive, destination)
                (destination / ".env").write_text("secret=example")
            finally:
                os.umask(old)
            for filename in REQUIRED:
                expected = 0o644 if filename in MOUNTS else 0o600
                self.assertEqual(stat.S_IMODE((destination / filename).stat().st_mode), expected)
            self.assertEqual(stat.S_IMODE((destination / ".env").stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(destination.stat().st_mode), 0o700)

    def test_reject_secret_path_and_links(self):
        for filename, kind in ((".env", tarfile.REGTYPE), ("../outside", tarfile.REGTYPE),
                               ("NOTICE", tarfile.SYMTYPE)):
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                archive = root / "bundle.tar.gz"
                entry = tarfile.TarInfo(filename)
                entry.type = kind
                entry.linkname = "/etc/passwd"
                self.make_archive(archive, entry)
                destination = root / "deployment"
                destination.mkdir()
                with self.assertRaises(ValueError):
                    extract(archive, destination)
                self.assertFalse((destination / ".env").exists())
                self.assertFalse((root / "outside").exists())
