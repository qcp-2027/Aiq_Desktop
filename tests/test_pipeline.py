"""
爱湫 (AiQiu) 纯 3D 真实雕刻模型、可爱比例不变量、2D 彻底清除与多装扮/垂钓运行时自动化测试套件.
"""

from __future__ import annotations

import json
import struct
import sys
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from aiqiu.model3d import build_aiqiu_variant_bundle  # noqa: E402
from aiqiu.runtime import (  # noqa: E402
    McpOfflineError,
    atomic_write_text,
    detect_ecore_l2_cluster,
    get_fishing_summary,
    mcp_call,
    purge_legacy_2d_skin,
)
from aiqiu.theme import AIQIU_3D_VARIANTS, HUMANOID_BONES, SILENT_ECO_DEFAULTS  # noqa: E402


class TestAiQiu3DPipeline(unittest.TestCase):
    def test_legacy_2d_module_completely_removed(self) -> None:
        self.assertFalse((ROOT_DIR / "aiqiu" / "sprite2d").exists(), "2D 模块目录 aiqiu/sprite2d 必须彻底移除")
        self.assertFalse((ROOT_DIR / "build_aiqiu_2d.py").exists())
        self.assertEqual(SILENT_ECO_DEFAULTS["renderMode"], "3d")

    def test_all_four_3d_variants_proportions_and_glb_integrity(self) -> None:
        self.assertEqual(
            set(AIQIU_3D_VARIANTS.keys()),
            {"aiqiu-3d", "aiqiu-angler-3d", "aiqiu-explorer-3d", "aiqiu-champion-3d"},
        )
        for vid in AIQIU_3D_VARIANTS:
            self.assertTrue(vid.endswith("-3d"), f"皮肤 ID {vid} 必须以 -3d 结尾以匹配 KuroCat wardrobe.rs 规范化契约")

        for variant_id in AIQIU_3D_VARIANTS:
            with self.subTest(variant=variant_id):
                glb, thumb = build_aiqiu_variant_bundle(variant_id)
                self.assertLess(len(glb), 1500 * 1024)

                magic, version, total_len = struct.unpack("<4sII", glb[:12])
                self.assertEqual(magic, b"glTF")
                self.assertEqual(version, 2)
                self.assertEqual(total_len, len(glb))

                jlen, jtype = struct.unpack("<I4s", glb[12:20])
                self.assertEqual(jtype, b"JSON")
                gltf = json.loads(glb[20 : 20 + jlen].decode("utf-8"))
                self.assertFalse(gltf.get("animations"))
                self.assertEqual(len(gltf["skins"][0]["joints"]), len(HUMANOID_BONES))

                boff = 20 + jlen
                blen, btype = struct.unpack("<I4s", glb[boff : boff + 8])
                self.assertEqual(btype, b"BIN\x00")
                blob = glb[boff + 8 : boff + 8 + blen]

                accs = gltf["accessors"]
                bvs = gltf["bufferViews"]
                self.assertEqual(accs[3]["componentType"], 5121)
                self.assertEqual(accs[4]["componentType"], 5121)
                self.assertTrue(accs[4].get("normalized"))
                self.assertEqual(accs[5]["componentType"], 5123)

                def read_bv(ai: int, dtype: np.dtype, cols: int) -> np.ndarray:
                    bv = bvs[accs[ai]["bufferView"]]
                    raw = blob[bv["byteOffset"] : bv["byteOffset"] + bv["byteLength"]]
                    arr = np.frombuffer(raw, dtype=dtype)
                    return arr.reshape(-1, cols) if cols > 1 else arr

                pos = read_bv(0, np.float32, 3)
                joints = read_bv(3, np.uint8, 4)
                weights = read_bv(4, np.uint8, 4)
                idx = read_bv(5, np.uint16, 1).reshape(-1, 3)

                self.assertTrue(np.all(joints[:, 0] < len(HUMANOID_BONES)))
                self.assertTrue(np.all(weights.sum(axis=1) == 255))
                self.assertLess(int(idx.max()), len(pos))

                # 零退化面积校验
                v0, v1, v2 = pos[idx[:, 0]], pos[idx[:, 1]], pos[idx[:, 2]]
                area2 = np.linalg.norm(np.cross(v1 - v0, v2 - v0), axis=1)
                self.assertGreater(float(area2.min()), 1e-9)

                # 可爱比例不变量校验: 杜绝「头大身体小」且双脚稳踏 y=0
                self.assertAlmostEqual(float(pos[:, 1].min()), 0.0, delta=0.005)
                if variant_id == "aiqiu-3d":
                    total_h = float(pos[:, 1].ptp())
                    head_pts = pos[joints[:, 0] == 5]
                    arm_pts = pos[np.isin(joints[:, 0], [6, 7, 8, 9, 10, 11, 12, 13])]
                    head_h = float(head_pts[:, 1].ptp())
                    head_w = float(head_pts[:, 0].ptp())
                    upper_span = float(arm_pts[:, 0].ptp())
                    heads_tall = total_h / head_h
                    self.assertGreater(heads_tall, 3.1, "头部比例过大")
                    self.assertLess(heads_tall, 4.4, "头部比例过小")
                    self.assertGreater(upper_span, head_w * 1.25, "肩臂宽度应明显宽于头宽，防止头重脚轻")

                # 校验纯 3D 渲染头像缩略图尺寸与透明背景净化
                th_im = Image.open(BytesIO(thumb))
                self.assertEqual(th_im.size, (256, 256))
                self.assertEqual(th_im.mode, "RGBA")
                th_arr = np.array(th_im)
                trans = th_arr[..., 3] == 0
                if np.any(trans):
                    self.assertEqual(int(th_arr[trans, :3].max()), 0)

    def test_purge_legacy_2d_and_runtime_invariants(self) -> None:
        self.assertFalse(SILENT_ECO_DEFAULTS["soundEnabled"])
        self.assertTrue(SILENT_ECO_DEFAULTS["soundMuted"])
        self.assertFalse(SILENT_ECO_DEFAULTS["idlePurrEnabled"])
        self.assertFalse(SILENT_ECO_DEFAULTS["typingSoundEnabled"])

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            cats_f = tdir / "cats.json"
            wd_f = tdir / "wardrobe.json"
            sk_dir = tdir / "wardrobe-skins"
            th_dir = tdir / "wardrobe-thumbs"
            dp_dir = tdir / "dropin-packs"
            for d in (sk_dir, th_dir, dp_dir):
                d.mkdir()

            atomic_write_text(cats_f, json.dumps([{"id": "aiqiu-2d"}, {"id": "aiqiu-3d"}]))
            atomic_write_text(
                wd_f,
                json.dumps({"activeAssetSkinId": "aiqiu-2d", "importedSkins": [{"id": "aiqiu-2d"}, {"id": "aiqiu-3d"}]}),
            )
            atomic_write_text(sk_dir / "aiqiu-2d.json", "{}")
            atomic_write_text(th_dir / "cat-2d-aiqiu-2d.thumb", "x")
            atomic_write_text(dp_dir / "01-aiqiu-2d.json", "{}")

            with (
                mock.patch("aiqiu.runtime.packager.CATS_FILE", cats_f),
                mock.patch("aiqiu.runtime.packager.WARDROBE_FILE", wd_f),
                mock.patch("aiqiu.runtime.packager.WARDROBE_SKINS_DIR", sk_dir),
                mock.patch("aiqiu.runtime.packager.WARDROBE_THUMBS_DIR", th_dir),
                mock.patch("aiqiu.runtime.packager.DROPIN_DIR", dp_dir),
            ):
                purge_legacy_2d_skin()

            self.assertEqual(json.loads(cats_f.read_text()), [{"id": "aiqiu-3d"}])
            wd_after = json.loads(wd_f.read_text())
            self.assertEqual(wd_after["activeAssetSkinId"], "aiqiu-3d")
            self.assertEqual(wd_after["importedSkins"], [{"id": "aiqiu-3d"}])
            self.assertFalse((sk_dir / "aiqiu-2d.json").exists())
            self.assertFalse((th_dir / "cat-2d-aiqiu-2d.thumb").exists())
            self.assertFalse((dp_dir / "01-aiqiu-2d.json").exists())

        summary = get_fishing_summary()
        self.assertIn("爱湫垂钓战报", summary)

        cluster = detect_ecore_l2_cluster()
        if cluster:
            self.assertLessEqual(len(cluster), 4)

        with mock.patch("aiqiu.runtime.mcp_client.MCP_URL", "http://127.0.0.1:1/mcp"):
            with self.assertRaises(McpOfflineError):
                mcp_call("get_settings", {}, timeout=0.2)


if __name__ == "__main__":
    unittest.main()
