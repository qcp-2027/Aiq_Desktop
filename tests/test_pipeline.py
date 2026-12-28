"""
爱湫 (AiQiu) 模块化 3D / 2D 构建管线与运行时安全不变量自动化测试套件.
"""

from __future__ import annotations

import base64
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

from aiqiu.model3d import build_aiqiu_glb  # noqa: E402
from aiqiu.runtime import McpOfflineError, atomic_write_text, detect_ecore_l2_cluster, mcp_call  # noqa: E402
from aiqiu.sprite2d import OUT_SZ, SS, build_all_2d_layers  # noqa: E402
from aiqiu.theme import HUMANOID_BONES, SILENT_ECO_DEFAULTS  # noqa: E402


class TestAiQiuPipeline(unittest.TestCase):
    def test_3d_glb_compact_welded_and_zero_degenerate(self) -> None:
        glb = build_aiqiu_glb()
        # 压缩后 GLB 应远小于历史 573.3 KB 基线 (305.3 KB, 缩减 ~47%, 断言 < 330 KB)
        self.assertLess(len(glb), 330 * 1024)

        magic, version, total_len = struct.unpack("<4sII", glb[:12])
        self.assertEqual(magic, b"glTF")
        self.assertEqual(version, 2)
        self.assertEqual(total_len, len(glb))

        json_len, json_type = struct.unpack("<I4s", glb[12:20])
        self.assertEqual(json_type, b"JSON")
        gltf = json.loads(glb[20 : 20 + json_len].decode("utf-8"))

        bin_off = 20 + json_len
        bin_len, bin_type = struct.unpack("<I4s", glb[bin_off : bin_off + 8])
        self.assertEqual(bin_type, b"BIN\x00")
        bin_blob = glb[bin_off + 8 : bin_off + 8 + bin_len]

        # 确认不携带常驻 glTF animations，以激活 KuroCat v5.2.8 渐进式 18->0 FPS 深度休眠
        self.assertFalse(gltf.get("animations"))

        # 校验 20 根骨骼层级与颅心 head 枢轴 (0.0, 1.42, 0.02)
        self.assertEqual(len(gltf["skins"][0]["joints"]), len(HUMANOID_BONES))
        nodes = gltf["nodes"]
        world_pos = {}
        parent_map = {}
        for p_idx, node in enumerate(nodes):
            for c_idx in node.get("children", []):
                parent_map[c_idx] = p_idx
        for idx in range(len(HUMANOID_BONES)):
            cur = idx
            acc = np.zeros(3, dtype=np.float64)
            while cur is not None:
                acc += np.array(nodes[cur].get("translation", [0.0, 0.0, 0.0]), dtype=np.float64)
                cur = parent_map.get(cur)
            world_pos[nodes[idx]["name"]] = acc
        np.testing.assert_allclose(world_pos["head"], [0.0, 1.42, 0.02], atol=1e-5)

        # 校验紧凑顶点属性类型 (JOINTS_0=uint8, WEIGHTS_0=uint8 normalized, INDICES=uint16)
        accs = gltf["accessors"]
        bvs = gltf["bufferViews"]
        self.assertEqual(accs[3]["componentType"], 5121)
        self.assertEqual(accs[4]["componentType"], 5121)
        self.assertTrue(accs[4].get("normalized"))
        self.assertEqual(accs[5]["componentType"], 5123)

        def read_bv(acc_idx: int, dtype: np.dtype, cols: int) -> np.ndarray:
            bv = bvs[accs[acc_idx]["bufferView"]]
            raw = bin_blob[bv["byteOffset"] : bv["byteOffset"] + bv["byteLength"]]
            arr = np.frombuffer(raw, dtype=dtype)
            return arr.reshape(-1, cols) if cols > 1 else arr

        pos = read_bv(0, np.float32, 3)
        nrm = read_bv(1, np.float32, 3)
        joints = read_bv(3, np.uint8, 4)
        weights = read_bv(4, np.uint8, 4)
        idx = read_bv(5, np.uint16, 1).reshape(-1, 3)

        self.assertTrue(np.all(joints[:, 0] < len(HUMANOID_BONES)))
        self.assertTrue(np.all(weights.sum(axis=1) == 255))
        self.assertLess(int(idx.max()), len(pos))

        # 校验 100% 零退化三角形 & 顶点法线外向一致性 (>99%)
        v0, v1, v2 = pos[idx[:, 0]], pos[idx[:, 1]], pos[idx[:, 2]]
        cross_n = np.cross(v1 - v0, v2 - v0)
        area2 = np.linalg.norm(cross_n, axis=1)
        self.assertGreater(float(area2.min()), 1e-9)

        face_n = cross_n / area2[:, None]
        avg_vn = nrm[idx[:, 0]] + nrm[idx[:, 1]] + nrm[idx[:, 2]]
        outward_ratio = float(np.mean(np.sum(face_n * avg_vn, axis=1) > 0.0))
        self.assertGreater(outward_ratio, 0.99)

        # 校验内嵌 512x512 PNG8 图集可正常解码并包含白/绿/蓝核心材质色
        img_bv = bvs[gltf["images"][0]["bufferView"]]
        atlas_png = bin_blob[img_bv["byteOffset"] : img_bv["byteOffset"] + img_bv["byteLength"]]
        atlas = Image.open(BytesIO(atlas_png)).convert("RGB")
        self.assertEqual(atlas.size, (512, 512))
        arr_rgb = np.array(atlas)
        has_white = np.any((arr_rgb[..., 0] > 215) & (arr_rgb[..., 1] > 220) & (arr_rgb[..., 2] > 205))
        has_green = np.any((arr_rgb[..., 1] > arr_rgb[..., 0] + 18) & (arr_rgb[..., 1] > arr_rgb[..., 2] + 35))
        has_blue = np.any((arr_rgb[..., 2] > arr_rgb[..., 0] + 70) & (arr_rgb[..., 2] > arr_rgb[..., 1] + 60))
        self.assertTrue(has_white and has_green and has_blue)

    def test_2d_layers_integer_supersampling_and_clean_alpha(self) -> None:
        self.assertEqual(OUT_SZ, 320)
        self.assertEqual(SS, 640)

        layers, thumb = build_all_2d_layers()
        expected = {
            "tail",
            "base",
            "eyes",
            "blink",
            "happy",
            "sleep",
            "privacy",
            "leftPaw",
            "leftPawDown",
            "leftPawMouse",
            "rightPaw",
            "rightPawDown",
        }
        self.assertEqual(set(layers.keys()), expected)

        for name, durl in layers.items():
            self.assertTrue(durl.startswith("data:image/png;base64,"), msg=name)
            raw = base64.b64decode(durl.split(",", 1)[1])
            im = Image.open(BytesIO(raw))
            self.assertEqual(im.size, (320, 320), msg=name)
            self.assertEqual(im.mode, "RGBA", msg=name)
            arr = np.array(im)
            transparent = arr[..., 3] == 0
            if np.any(transparent):
                self.assertEqual(int(arr[transparent, :3].max()), 0, msg=f"{name} dirty RGB under alpha=0")

        thumb_im = Image.open(BytesIO(thumb))
        self.assertEqual(thumb_im.size, (256, 256))

    def test_runtime_silent_invariants_and_atomic_io(self) -> None:
        self.assertFalse(SILENT_ECO_DEFAULTS["soundEnabled"])
        self.assertTrue(SILENT_ECO_DEFAULTS["soundMuted"])
        self.assertFalse(SILENT_ECO_DEFAULTS["idlePurrEnabled"])
        self.assertFalse(SILENT_ECO_DEFAULTS["typingSoundEnabled"])

        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "cfg" / "settings.json"
            atomic_write_text(target, '{"ok": true}\n')
            self.assertEqual(target.read_text(encoding="utf-8"), '{"ok": true}\n')
            leftovers = list(target.parent.glob(".*"))
            self.assertEqual(leftovers, [])

        cluster = detect_ecore_l2_cluster()
        if cluster:
            self.assertLessEqual(len(cluster), 4)
            self.assertEqual(cluster, sorted(set(cluster)))

        with mock.patch("aiqiu.runtime.mcp_client.MCP_URL", "http://127.0.0.1:1/mcp"):
            with self.assertRaises(McpOfflineError):
                mcp_call("get_settings", {}, timeout=0.2)


if __name__ == "__main__":
    unittest.main()
