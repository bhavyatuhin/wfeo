from __future__ import annotations

import hashlib
import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "audit_data_inventory.py"
SPEC = importlib.util.spec_from_file_location("audit_data_inventory", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class LfsPointerTests(unittest.TestCase):
    def test_parse_valid_pointer(self) -> None:
        digest = "a" * 64
        pointer = (
            "version https://git-lfs.github.com/spec/v1\n"
            f"oid sha256:{digest}\nsize 12345\n"
        ).encode()
        self.assertEqual(
            MODULE.parse_lfs_pointer(pointer),
            {"sha256": digest, "size_bytes": 12345},
        )

    def test_reject_non_pointer(self) -> None:
        self.assertIsNone(MODULE.parse_lfs_pointer(b"ordinary file contents"))

    def test_reject_malformed_pointer(self) -> None:
        pointer = b"version https://git-lfs.github.com/spec/v1\noid sha256:bad\nsize 3\n"
        self.assertIsNone(MODULE.parse_lfs_pointer(pointer))

    def test_hydrated_lfs_object_verifies_hash_and_size(self) -> None:
        content = b"real raster or vector bytes"
        expected = {"sha256": hashlib.sha256(content).hexdigest(), "size_bytes": len(content)}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "asset.tif"
            path.write_bytes(content)
            result = MODULE.inspect_asset(path, expected, True)
        self.assertEqual(result["status"], "verified_lfs")

    def test_pointer_stub_is_not_marked_verified(self) -> None:
        digest = "b" * 64
        pointer = (
            "version https://git-lfs.github.com/spec/v1\n"
            f"oid sha256:{digest}\nsize 99\n"
        ).encode()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "asset.tif"
            path.write_bytes(pointer)
            result = MODULE.inspect_asset(path, {"sha256": digest, "size_bytes": 99}, True)
        self.assertEqual(result["status"], "lfs_pointer_not_hydrated")

    def test_hash_mismatch_is_detected(self) -> None:
        content = b"wrong bytes"
        expected = {"sha256": "c" * 64, "size_bytes": len(content)}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "asset.tif"
            path.write_bytes(content)
            result = MODULE.inspect_asset(path, expected, True)
        self.assertEqual(result["status"], "lfs_sha256_mismatch")


    def test_exact_duplicate_groups_are_reported_by_hash(self) -> None:
        rows = [
            {"path": "data/a.tif", "worktree_sha256": "a" * 64, "worktree_size_bytes": 12},
            {"path": "data/b.tif", "worktree_sha256": "a" * 64, "worktree_size_bytes": 12},
            {"path": "data/c.tif", "worktree_sha256": "b" * 64, "worktree_size_bytes": 15},
            {"path": "data/pointer.tif", "worktree_sha256": None, "worktree_size_bytes": 132},
        ]
        groups = MODULE.find_duplicate_groups(rows)
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["size_bytes"], 12)
        self.assertEqual(groups[0]["paths"], ["data/a.tif", "data/b.tif"])

    def test_non_lfs_file_is_hashed(self) -> None:
        content = b"small geojson"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "asset.geojson"
            path.write_bytes(content)
            result = MODULE.inspect_asset(path, None, False)
        self.assertEqual(result["status"], "verified_non_lfs")
        self.assertEqual(result["worktree_sha256"], hashlib.sha256(content).hexdigest())


if __name__ == "__main__":
    unittest.main()
