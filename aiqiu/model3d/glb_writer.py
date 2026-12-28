"""
紧凑二进制 glTF 2.0 (.glb) 序列化器.

使用紧凑数据类型大幅减少显存 VBO/EBO 与 Base64 IPC 体积:
- INDICES:   uint16 (5123, 2B) 替代 uint32 (4B)  -> -50%
- JOINTS_0:  uint8  (5121, 4B) 替代 uint16 (8B)  -> -50%
- WEIGHTS_0: uint8 normalized (5121, 4B) 替代 float32 (16B) -> -75%
"""

from __future__ import annotations

import json
import struct
from typing import Dict, List, Tuple

import numpy as np


def pack_skinned_glb(
    bone_defs: List[Tuple[str, int, Tuple[float, float, float]]],
    v_pos: np.ndarray,
    v_norm: np.ndarray,
    v_uv: np.ndarray,
    v_joints_u8: np.ndarray,
    v_weights_u8: np.ndarray,
    f_idx_u16: np.ndarray,
    png_bytes: bytes,
) -> bytes:
    ibm_list = []
    for _, _, (bx, by, bz) in bone_defs:
        m = np.eye(4, dtype=np.float32)
        m[0, 3], m[1, 3], m[2, 3] = -bx, -by, -bz
        ibm_list.append(m.T.reshape(16))
    ibm_bytes = np.stack(ibm_list, axis=0).astype(np.float32).tobytes()

    chunks: List[bytes] = []
    buffer_views: List[Dict[str, int]] = []
    offset = 0

    def append_chunk(raw: bytes, target: int | None = None) -> int:
        nonlocal offset
        pad = (4 - (len(raw) % 4)) % 4
        chunks.append(raw + (b"\x00" * pad))
        bv: Dict[str, int] = {"buffer": 0, "byteOffset": offset, "byteLength": len(raw)}
        if target is not None:
            bv["target"] = target
        buffer_views.append(bv)
        offset += len(raw) + pad
        return len(buffer_views) - 1

    bv_pos = append_chunk(v_pos.astype(np.float32).tobytes(), 34962)
    bv_norm = append_chunk(v_norm.astype(np.float32).tobytes(), 34962)
    bv_uv = append_chunk(v_uv.astype(np.float32).tobytes(), 34962)
    bv_joints = append_chunk(v_joints_u8.astype(np.uint8).tobytes(), 34962)
    bv_weights = append_chunk(v_weights_u8.astype(np.uint8).tobytes(), 34962)
    bv_idx = append_chunk(f_idx_u16.astype(np.uint16).tobytes(), 34963)
    bv_ibm = append_chunk(ibm_bytes, None)
    bv_png = append_chunk(png_bytes, None)

    bin_blob = b"".join(chunks)
    v_count = int(len(v_pos))
    i_count = int(len(f_idx_u16))

    children_map: Dict[int, List[int]] = {i: [] for i in range(len(bone_defs))}
    for i, (_, parent_idx, _) in enumerate(bone_defs):
        if parent_idx >= 0:
            children_map[parent_idx].append(i)

    nodes: List[Dict[str, object]] = []
    for i, (name, parent_idx, pos) in enumerate(bone_defs):
        ppos = bone_defs[parent_idx][2] if parent_idx >= 0 else (0.0, 0.0, 0.0)
        rel = [round(pos[0] - ppos[0], 6), round(pos[1] - ppos[1], 6), round(pos[2] - ppos[2], 6)]
        node_obj: Dict[str, object] = {"name": name, "translation": rel}
        if children_map[i]:
            node_obj["children"] = children_map[i]
        nodes.append(node_obj)

    mesh_node_idx = len(nodes)
    nodes.append({"name": "AiQiuRobotMesh", "mesh": 0, "skin": 0})

    gltf_doc = {
        "asset": {"version": "2.0", "generator": "AiQiu-Modular-Builder/2.0"},
        "scene": 0,
        "scenes": [{"name": "AiQiuScene", "nodes": [0, mesh_node_idx]}],
        "nodes": nodes,
        "skins": [
            {
                "name": "AiQiuHumanoidRig",
                "skeleton": 0,
                "joints": list(range(len(bone_defs))),
                "inverseBindMatrices": 6,
            }
        ],
        "meshes": [
            {
                "name": "AiQiuBody",
                "primitives": [
                    {
                        "attributes": {
                            "POSITION": 0,
                            "NORMAL": 1,
                            "TEXCOORD_0": 2,
                            "JOINTS_0": 3,
                            "WEIGHTS_0": 4,
                        },
                        "indices": 5,
                        "material": 0,
                        "mode": 4,
                    }
                ],
            }
        ],
        "materials": [
            {
                "name": "AiQiuHeadAndArmor",
                "pbrMetallicRoughness": {
                    "baseColorTexture": {"index": 0},
                    "metallicFactor": 0.04,
                    "roughnessFactor": 0.72,
                },
                "doubleSided": False,
            }
        ],
        "textures": [{"sampler": 0, "source": 0}],
        "samplers": [{"magFilter": 9729, "minFilter": 9729, "wrapS": 33071, "wrapT": 33071}],
        "images": [{"bufferView": bv_png, "mimeType": "image/png", "name": "aiqiu_atlas"}],
        "accessors": [
            {"bufferView": bv_pos, "componentType": 5126, "count": v_count, "type": "VEC3", "min": v_pos.min(axis=0).tolist(), "max": v_pos.max(axis=0).tolist()},
            {"bufferView": bv_norm, "componentType": 5126, "count": v_count, "type": "VEC3"},
            {"bufferView": bv_uv, "componentType": 5126, "count": v_count, "type": "VEC2"},
            {"bufferView": bv_joints, "componentType": 5121, "count": v_count, "type": "VEC4"},
            {"bufferView": bv_weights, "componentType": 5121, "normalized": True, "count": v_count, "type": "VEC4"},
            {"bufferView": bv_idx, "componentType": 5123, "count": i_count, "type": "SCALAR"},
            {"bufferView": bv_ibm, "componentType": 5126, "count": len(bone_defs), "type": "MAT4"},
        ],
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(bin_blob)}],
    }

    json_bytes = json.dumps(gltf_doc, separators=(",", ":")).encode("utf-8")
    json_chunk = json_bytes + (b" " * ((4 - (len(json_bytes) % 4)) % 4))
    total_len = 12 + 8 + len(json_chunk) + 8 + len(bin_blob)

    return b"".join(
        [
            struct.pack("<4sII", b"glTF", 2, total_len),
            struct.pack("<I4s", len(json_chunk), b"JSON"),
            json_chunk,
            struct.pack("<I4s", len(bin_blob), b"BIN\x00"),
            bin_blob,
        ]
    )
