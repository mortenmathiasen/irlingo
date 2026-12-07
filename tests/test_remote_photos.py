"""Photos of remotes in conf/remotes: each belongs to a remote, is small and
carries no EXIF data (location, camera)."""

import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REMOTES = os.path.join(os.path.dirname(HERE), "conf", "remotes")
PHOTO_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")
MAX_BYTES = 200 * 1024


def photos():
    for directory, _, files in os.walk(REMOTES):
        for name in sorted(files):
            if name.lower().endswith(PHOTO_EXTENSIONS):
                yield os.path.join(directory, name)


class RemotePhotosTest(unittest.TestCase):
    def test_there_are_photos(self):
        self.assertTrue(list(photos()))

    def test_each_photo_has_its_remote(self):
        for path in photos():
            remote = os.path.splitext(path)[0] + ".json"
            self.assertTrue(os.path.isfile(remote),
                            "%s has no remote %s" % (os.path.relpath(path, REMOTES),
                                                     os.path.relpath(remote, REMOTES)))

    def test_photos_are_small(self):
        for path in photos():
            self.assertLessEqual(os.path.getsize(path), MAX_BYTES,
                                 "%s is larger than 200 KB" % os.path.relpath(path, REMOTES))

    def test_photos_have_no_exif(self):
        for path in photos():
            with open(path, "rb") as f:
                data = f.read()
            self.assertNotIn(b"Exif\x00\x00", data,
                             "%s has EXIF data" % os.path.relpath(path, REMOTES))


if __name__ == "__main__":
    unittest.main()
