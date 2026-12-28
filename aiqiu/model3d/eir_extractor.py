"""
从参考工程 `/home/ehr/qcp/python_project/eir_model_editor` 提取真实爱湫 (AIQ11 Pro) 雕刻网格与贴图，
采用法线方向分桶外表面聚类（杜绝薄壁 CAD 内腔法线翻转噪点）并重塑 ~3.7 头身黄金可爱比例，
落盘便携式压缩基准资产 `aiqiu/assets/aiqiu_pro_rig.npz`。
"""

from __future__ import annotations

import json
import math
import struct
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image

from ..theme import HUMANOID_BONES, MAT_INDEX

DEFAULT_EDITOR_ROOT = Path("/home/ehr/qcp/python_project/eir_model_editor")
ASSETS_DIR = Path(__file__).resolve().parents[1] / "assets"
RIG_NPZ_PATH = ASSETS_DIR / "aiqiu_pro_rig.npz"
VISOR_BASE_PNG = ASSETS_DIR / "visor_skin_base.png"
IRIS_STARRY_PNG = ASSETS_DIR / "iris_starry.png"


def _rpy_matrix(roll: float, pitch: float, yaw: float) -> np.ndarray:
    cr, sr = math.cos(roll), math.sin(roll)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cy, sy = math.cos(yaw), math.sin(yaw)
    rx = np.array([[1.0, 0.0, 0.0], [0.0, cr, -sr], [0.0, sr, cr]], dtype=np.float64)
    ry = np.array([[cp, 0.0, sp], [0.0, 1.0, 0.0], [-sp, 0.0, cp]], dtype=np.float64)
    rz = np.array([[cy, -sy, 0.0], [sy, cy, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
    return rz @ ry @ rx


def _axis_angle_matrix(axis: Tuple[float, float, float], angle: float) -> np.ndarray:
    if abs(angle) < 1e-9:
        return np.eye(3, dtype=np.float64)
    ax = np.asarray(axis, dtype=np.float64)
    ax /= max(float(np.linalg.norm(ax)), 1e-9)
    x, y, z = float(ax[0]), float(ax[1]), float(ax[2])
    c, s = math.cos(angle), math.sin(angle)
    omc = 1.0 - c
    return np.array(
        [
            [c + x * x * omc, x * y * omc - z * s, x * z * omc + y * s],
            [y * x * omc + z * s, c + y * y * omc, y * z * omc - x * s],
            [z * x * omc - y * s, z * y * omc + x * s, c + z * z * omc],
        ],
        dtype=np.float64,
    )


def _load_binary_stl(path: Path) -> np.ndarray:
    raw = path.read_bytes()
    ntri = struct.unpack("<I", raw[80:84])[0]
    dt = np.dtype([("n", "<f4", (3,)), ("v", "<f4", (3, 3)), ("attr", "<u2")])
    data = np.frombuffer(raw, dtype=dt, count=ntri, offset=84)
    return data["v"].astype(np.float64)


def _load_head_projector_glb(glb_path: Path) -> List[Tuple[str, np.ndarray, np.ndarray, np.ndarray | None]]:
    raw = glb_path.read_bytes()
    jlen, _ = struct.unpack("<I4s", raw[12:20])
    doc = json.loads(raw[20 : 20 + jlen].decode("utf-8"))
    boff = 20 + jlen
    blen, _ = struct.unpack("<I4s", raw[boff : boff + 8])
    bin_blob = raw[boff + 8 : boff + 8 + blen]

    def read_acc(acc_idx: int) -> np.ndarray:
        acc = doc["accessors"][acc_idx]
        bv = doc["bufferViews"][acc["bufferView"]]
        dt = {5126: np.float32, 5123: np.uint16, 5125: np.uint32, 5121: np.uint8}[acc["componentType"]]
        cnt = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[acc["type"]]
        stride = bv.get("byteStride", 0)
        chunk = bin_blob[bv.get("byteOffset", 0) : bv.get("byteOffset", 0) + bv["byteLength"]]
        off = acc.get("byteOffset", 0)
        item_sz = np.dtype(dt).itemsize
        if stride and stride != item_sz * cnt:
            return np.ndarray((acc["count"], cnt), dtype=dt, buffer=chunk, offset=off, strides=(stride, item_sz)).copy()
        return np.frombuffer(chunk, dtype=dt, count=acc["count"] * cnt, offset=off).reshape(acc["count"], cnt).copy()

    out = []
    for m in doc["meshes"]:
        prim = m["primitives"][0]
        pos = read_acc(prim["attributes"]["POSITION"]).astype(np.float64)
        tris = read_acc(prim["indices"]).ravel().astype(np.uint32).reshape(-1, 3)
        uv = read_acc(prim["attributes"]["TEXCOORD_0"]).astype(np.float32) if "TEXCOORD_0" in prim["attributes"] else None
        out.append((m["name"], pos, tris, uv))
    return out


def _classify_urdf_material(stem: str, local_tri_centers: np.ndarray) -> np.ndarray:
    n = len(local_tri_centers)
    sym = stem[2:] if stem.startswith(("l_", "r_")) else stem

    if stem == "torso_l3_vis_green":
        return np.full(n, MAT_INDEX["torso_olive"], dtype=np.uint8)

    if stem == "torso_l3_vis_white":
        return np.full(n, MAT_INDEX["emblem_white"], dtype=np.uint8)
    if stem == "torso_l3_vis_blue" or sym == "foot_l0_vis_blue":
        return np.full(n, MAT_INDEX["cobalt_blue"], dtype=np.uint8)
    if sym == "foot_l0_vis_sole":
        return np.full(n, MAT_INDEX["carbon_dark"], dtype=np.uint8)
    if sym in ("arm_l1_vis_green", "arm_l3_vis_green", "arm_l4_vis_green", "leg_l4_vis_green"):
        return np.full(n, MAT_INDEX["head_green_trim"], dtype=np.uint8)
    if sym in ("arm_l2_vis_white", "arm_l3_vis_white", "leg_l1_vis_white", "leg_l2_vis_white", "leg_l3_vis_white", "leg_l4_vis_white"):
        return np.full(n, MAT_INDEX["white_armor"], dtype=np.uint8)
    if sym in ("arm_l4_vis_white", "arm_l5_vis_white"):
        return np.full(n, MAT_INDEX["forearm_stone"], dtype=np.uint8)
    if sym == "arm_l7_vis_palm_green" or sym.endswith("_vis_palm_green"):
        return np.full(n, MAT_INDEX["palm_olive"], dtype=np.uint8)
    if sym.endswith("_vis_mint"):
        return np.full(n, MAT_INDEX["fingertip_mint"], dtype=np.uint8)
    if sym.startswith(("fg1_", "fg2_", "fg3_")) and (sym.endswith("_vis_white") or sym.endswith("_simplified")):
        return np.full(n, MAT_INDEX["porcelain_hand"], dtype=np.uint8)
    if sym == "leg_l4_vis_silver":
        out = np.full(n, MAT_INDEX["satin_aluminum"], dtype=np.uint8)
        out[local_tri_centers[:, 2] >= -0.15] = MAT_INDEX["carbon_dark"]
        return out
    if any(k in sym for k in ("_vis_dark", "gemini_336", "imu_l0", "leg_l1_vis_silver", "leg_l3_vis_silver", "neck_l1_simplified")):
        return np.full(n, MAT_INDEX["carbon_dark"], dtype=np.uint8)
    if "base_link_vis_white" in stem:
        return np.full(n, MAT_INDEX["white_armor"], dtype=np.uint8)
    return np.full(n, MAT_INDEX["satin_aluminum"], dtype=np.uint8)


def _map_urdf_link_to_humanoid_bone(link_name: str) -> str:
    if link_name in ("base_link", "imu_l0", "gemini_336_lf", "gemini_336_lb"):
        return "hips"
    if link_name in ("torso_l1", "torso_l2"):
        return "spine"
    if link_name in ("torso_l3", "gemini_336l_l0"):
        return "chest"
    if link_name in ("neck_l1", "neck_l2"):
        return "neck"
    if link_name == "neck_l3":
        return "head"
    for side_p, hum_p in (("l_", "left"), ("r_", "right")):
        if link_name == f"{side_p}arm_l1":
            return f"{hum_p}Shoulder"
        if link_name in (f"{side_p}arm_l2", f"{side_p}arm_l3"):
            return f"{hum_p}UpperArm"
        if link_name in (f"{side_p}arm_l4", f"{side_p}arm_l5", f"{side_p}arm_l6"):
            return f"{hum_p}LowerArm"
        if link_name == f"{side_p}arm_l7" or link_name.startswith(f"{side_p}fg"):
            return f"{hum_p}Hand"
        if link_name in (f"{side_p}leg_l1", f"{side_p}leg_l2", f"{side_p}leg_l3"):
            return f"{hum_p}UpperLeg"
        if link_name in (f"{side_p}leg_l4", f"{side_p}leg_l5"):
            return f"{hum_p}LowerLeg"
        if link_name in (f"{side_p}leg_l6", f"{side_p}foot_l0"):
            return f"{hum_p}Foot"
    return "chest"


def _cluster_decimate_and_smooth_normals(
    tris_pos: np.ndarray,
    cell_size: float,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    法线方向分桶 + 均值顶点聚类减面:
    将面法线粗分桶 (round(fn * 1.15) in {-1, 0, +1}^3) 纳入聚类键，
    确保薄壁中空 CAD 外壳的内外壁绝不错误粘连翻转法线，同时曲面内部保持丝滑法线插值。
    """
    v0_in, v1_in, v2_in = tris_pos[:, 0], tris_pos[:, 1], tris_pos[:, 2]
    fn_in = np.cross(v1_in - v0_in, v2_in - v0_in)
    area_in = np.linalg.norm(fn_in, axis=1, keepdims=True)
    valid_in = (area_in[:, 0] > 1e-11)
    if not np.any(valid_in):
        return np.zeros((0, 3), np.float32), np.zeros((0, 3), np.float32), np.zeros((0, 3), np.uint32)

    tris_pos = tris_pos[valid_in]
    fn_unit_in = fn_in[valid_in] / area_in[valid_in]
    # 内外壁方向二值隔离: 利用三角形质心相对部件中心的朝向区分薄壁 CAD 外表面与内腔面，消除坐标轴接缝分裂且大幅缩减顶点数
    part_center = tris_pos.reshape(-1, 3).mean(axis=0)
    tri_centers = tris_pos.mean(axis=1)
    outward_bit = (np.sum(fn_unit_in * (tri_centers - part_center), axis=1) >= -0.02).astype(np.int32)[:, None]
    corner_n_bucket = np.repeat(outward_bit, 3, axis=0)

    pts = tris_pos.reshape(-1, 3)
    grid_pos = np.floor(pts / cell_size + 0.5).astype(np.int32)
    key_mat = np.ascontiguousarray(np.hstack([grid_pos, corner_n_bucket]))
    key_view = key_mat.view(np.dtype((np.void, key_mat.dtype.itemsize * key_mat.shape[1])))
    _, inv = np.unique(key_view, return_inverse=True)
    inv = inv.ravel()
    n_clusters = int(inv.max()) + 1

    counts = np.bincount(inv, minlength=n_clusters).astype(np.float64)[:, None]
    cx = np.bincount(inv, weights=pts[:, 0], minlength=n_clusters)
    cy = np.bincount(inv, weights=pts[:, 1], minlength=n_clusters)
    cz = np.bincount(inv, weights=pts[:, 2], minlength=n_clusters)
    cluster_pos = np.column_stack([cx, cy, cz]) / np.maximum(counts, 1.0)

    tri_idx = inv.reshape(-1, 3)
    valid = (tri_idx[:, 0] != tri_idx[:, 1]) & (tri_idx[:, 1] != tri_idx[:, 2]) & (tri_idx[:, 0] != tri_idx[:, 2])
    tri_idx = tri_idx[valid]
    if len(tri_idx) == 0:
        return np.zeros((0, 3), np.float32), np.zeros((0, 3), np.float32), np.zeros((0, 3), np.uint32)

    sorted_t = np.ascontiguousarray(np.sort(tri_idx, axis=1).astype(np.int32))
    t_view = sorted_t.view(np.dtype((np.void, 12)))
    _, uniq_ti = np.unique(t_view, return_index=True)
    tri_idx = tri_idx[np.sort(uniq_ti)]

    v0, v1, v2 = cluster_pos[tri_idx[:, 0]], cluster_pos[tri_idx[:, 1]], cluster_pos[tri_idx[:, 2]]
    fn_raw = np.cross(v1 - v0, v2 - v0)
    area2 = np.linalg.norm(fn_raw, axis=1)
    keep = area2 > 1e-10
    tri_idx = tri_idx[keep]
    fn_raw = fn_raw[keep]
    if len(tri_idx) == 0:
        return np.zeros((0, 3), np.float32), np.zeros((0, 3), np.float32), np.zeros((0, 3), np.uint32)

    used_mask = np.zeros(n_clusters, dtype=bool)
    used_mask[tri_idx.ravel()] = True
    keep_v = np.nonzero(used_mask)[0]
    remap = np.zeros(n_clusters, dtype=np.uint32)
    remap[keep_v] = np.arange(len(keep_v), dtype=np.uint32)
    out_tris = remap[tri_idx]
    out_pos = cluster_pos[keep_v]

    vn = np.zeros_like(out_pos)
    for c in range(3):
        np.add.at(vn, out_tris[:, c], fn_raw)
    vlen = np.linalg.norm(vn, axis=1, keepdims=True)
    out_nrm = np.where(vlen > 1e-12, vn / np.maximum(vlen, 1e-12), np.array([[0.0, 1.0, 0.0]]))
    return out_pos.astype(np.float32), out_nrm.astype(np.float32), out_tris.astype(np.uint32)


def extract_from_eir_model_editor(editor_root: Path = DEFAULT_EDITOR_ROOT) -> Dict[str, int]:
    """从 eir_model_editor 提取真实爱湫模型并重塑 ~3.7 头身可爱比例，落盘至 aiqiu/assets/."""
    urdf_path = editor_root / "robots/aiq11_pro_description/urdf/aiq11_pro_pin.urdf"
    mesh_dir = editor_root / "robots/aiq11_pro_description/meshes"
    head_glb_path = editor_root / "src/assets/pro_face/aiq11_pro_head_projector.glb"
    clean_skin_path = editor_root / "src/assets/pro_face/aiq_clean_skin.png"
    iris_path = editor_root / "src/assets/pro_face/aiq_iris_starry.png"

    if not (urdf_path.is_file() and head_glb_path.is_file()):
        raise FileNotFoundError(f"未找到参考模型资产: {urdf_path} 或 {head_glb_path}")

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. 提取面罩底图 (透明外缘填充橄榄绿底色防止 UV 边缘黑边) 与星空虹膜贴图
    resamp = getattr(Image, "Resampling", Image).LANCZOS
    raw_skin = Image.open(clean_skin_path).convert("RGBA")
    bg_skin = Image.new("RGBA", raw_skin.size, (118, 146, 62, 255))
    bg_skin.alpha_composite(raw_skin)
    bg_skin.resize((512, 358), resamp).save(VISOR_BASE_PNG, format="PNG", optimize=True, compress_level=9)

    iris_im = Image.open(iris_path).convert("RGBA").resize((192, 192), resamp)
    iris_im.save(IRIS_STARRY_PNG, format="PNG", optimize=True, compress_level=9)

    # 2. 灵动元气站姿正向运动学 (手掌自然朝下微内收，悬浮于键盘/钓鱼竿握把高度)
    pose_angles: Dict[str, float] = {
        "torso_3": 0.025,
        "l_arm_1": -0.26,
        "r_arm_1": -0.26,
        "l_arm_2": 0.13,
        "r_arm_2": -0.13,
        "l_arm_3": -0.26,
        "r_arm_3": 0.26,
        "l_arm_4": -0.82,
        "r_arm_4": -0.82,
        "l_arm_5": 1.08,
        "r_arm_5": -1.08,
    }

    root_xml = ET.parse(urdf_path).getroot()
    link_tf: Dict[str, np.ndarray] = {"base_link": np.eye(4, dtype=np.float64)}
    joints = root_xml.findall("joint")
    changed = True
    while changed:
        changed = False
        for j in joints:
            par = j.find("parent").attrib["link"]
            chi = j.find("child").attrib["link"]
            if par in link_tf and chi not in link_tf:
                jname = j.attrib["name"]
                orig = j.find("origin")
                xyz = [float(x) for x in orig.attrib.get("xyz", "0 0 0").split()] if orig is not None else [0.0, 0.0, 0.0]
                rpy = [float(x) for x in orig.attrib.get("rpy", "0 0 0").split()] if orig is not None else [0.0, 0.0, 0.0]
                ax_el = j.find("axis")
                axis = tuple(float(x) for x in ax_el.attrib["xyz"].split()) if ax_el is not None else (1.0, 0.0, 0.0)
                q = pose_angles.get(jname, 0.0)
                t_mat = np.eye(4, dtype=np.float64)
                t_mat[:3, :3] = _rpy_matrix(*rpy) @ _axis_angle_matrix(axis, q)
                t_mat[:3, 3] = xyz
                link_tf[chi] = link_tf[par] @ t_mat
                changed = True

    urdf_to_gltf = np.array([[0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [1.0, 0.0, 0.0]], dtype=np.float64)

    def to_gltf_pts(pts_urdf: np.ndarray) -> np.ndarray:
        return pts_urdf @ urdf_to_gltf.T

    bone_index_map = {name: idx for idx, (name, _, _) in enumerate(HUMANOID_BONES)}
    raw_link_pos_gltf = {k: to_gltf_pts(v[:3, 3][None, :])[0] for k, v in link_tf.items()}
    neck_pivot_raw = raw_link_pos_gltf["neck_l3"]
    pelvis_y_raw = float(raw_link_pos_gltf["base_link"][1])

    sole_min_y = 0.0
    for link in root_xml.findall("link"):
        lname = link.attrib["name"]
        if lname not in ("l_foot_l0", "r_foot_l0"):
            continue
        tf = link_tf[lname]
        for vis in link.findall("visual"):
            m_el = vis.find("geometry/mesh")
            if m_el is None:
                continue
            stl_p = mesh_dir / Path(m_el.attrib["filename"]).name
            if stl_p.is_file():
                pts_w = (_load_binary_stl(stl_p).reshape(-1, 3) @ tf[:3, :3].T) + tf[:3, 3]
                sole_min_y = min(sole_min_y, float(to_gltf_pts(pts_w)[:, 1].min()))

    def cute_proportion_warp(pts_g: np.ndarray, is_head: bool = False) -> np.ndarray:
        """
        ~3.7 头身黄金萌系机甲比例:
        - 腿部紧凑有力 (0.76x 高度, 1.11x 饱满度)，双脚完整踩实 y=0；
        - 腰腹间隙自然收拢、胸甲圆润厚实 (0.91x 高度, 1.15x 横向饱满度)，肩宽明显宽于头盔；
        - 真实雕刻头部以颈部为中心刚性等比放大 1.33x，既圆润大眼萌感十足，又绝不头大身小！
        """
        p = pts_g.copy()
        y_rel = p[:, 1] - sole_min_y
        pelvis_h = pelvis_y_raw - sole_min_y
        neck_h = float(neck_pivot_raw[1]) - sole_min_y

        if is_head:
            neck_warped_y = pelvis_h * 0.76 + (neck_h - pelvis_h) * 0.91 - 0.010
            neck_src = np.array([neck_pivot_raw[0], neck_pivot_raw[1], neck_pivot_raw[2]], dtype=np.float64)
            neck_dst = np.array([neck_pivot_raw[0] * 1.13, neck_warped_y, neck_pivot_raw[2] * 1.13 + 0.008], dtype=np.float64)
            return (p - neck_src) * 1.33 + neck_dst

        y_out = np.where(
            y_rel <= pelvis_h,
            y_rel * 0.76,
            pelvis_h * 0.76 + (y_rel - pelvis_h) * 0.91,
        )
        blend_torso = np.clip((y_rel - (pelvis_h - 0.06)) / 0.14, 0.0, 1.0)
        xz_scale = 1.11 + 0.04 * blend_torso
        return np.column_stack([p[:, 0] * xz_scale, y_out, p[:, 2] * xz_scale])

    # 3. 提取并减面全部身体真实 STL 网格
    grouped_tris: Dict[Tuple[int, int, float], List[np.ndarray]] = {}
    for link in root_xml.findall("link"):
        lname = link.attrib["name"]
        if lname == "neck_l3" or lname not in link_tf:
            continue
        bone_id = bone_index_map[_map_urdf_link_to_humanoid_bone(lname)]
        tf_link = link_tf[lname]

        for vis in link.findall("visual"):
            m_el = vis.find("geometry/mesh")
            if m_el is None:
                continue
            stl_p = mesh_dir / Path(m_el.attrib["filename"]).name
            if not stl_p.is_file():
                continue
            stem = stl_p.stem.lower()
            tris_local = _load_binary_stl(stl_p)

            if "scale" in m_el.attrib:
                sc = np.array([float(x) for x in m_el.attrib["scale"].split()], dtype=np.float64)
                tris_local = tris_local * sc[None, None, :]

            v_orig = vis.find("origin")
            if v_orig is not None:
                v_xyz = np.array([float(x) for x in v_orig.attrib.get("xyz", "0 0 0").split()], dtype=np.float64)
                v_rpy = [float(x) for x in v_orig.attrib.get("rpy", "0 0 0").split()]
                tris_local = (tris_local.reshape(-1, 3) @ _rpy_matrix(*v_rpy).T + v_xyz).reshape(-1, 3, 3)

            if stem == "torso_l3_vis_dark":
                # 内层暗色骨架向质心微收 2.2mm，彻底消除减面后穿透橄榄绿外胸甲的黑斑噪点
                c_dark = np.array([0.0, 0.0, 0.17], dtype=np.float64)
                d_vec = tris_local - c_dark[None, None, :]
                d_len = np.maximum(np.linalg.norm(d_vec, axis=-1, keepdims=True), 1e-6)
                tris_local = tris_local - (d_vec / d_len) * 0.0022

            mat_ids = _classify_urdf_material(stem, tris_local.mean(axis=1))
            pts_world_urdf = tris_local.reshape(-1, 3) @ tf_link[:3, :3].T + tf_link[:3, 3]
            pts_gltf = cute_proportion_warp(to_gltf_pts(pts_world_urdf), is_head=False).reshape(-1, 3, 3)

            if stem == "torso_l3_vis_white":
                cell = 0.0040  # 保证胸前立体 EIR 字母锐利清晰
            elif stem in ("torso_l3_vis_blue", "torso_l3_vis_green"):
                cell = 0.0090
            elif lname.startswith(("l_fg", "r_fg")) or "simplified" in stem:
                cell = 0.0195
            else:
                cell = 0.0155

            for mid in np.unique(mat_ids):
                grouped_tris.setdefault((bone_id, int(mid), cell), []).append(pts_gltf[mat_ids == mid])

    all_pos: List[np.ndarray] = []
    all_nrm: List[np.ndarray] = []
    all_uv: List[np.ndarray] = []
    all_mat: List[np.ndarray] = []
    all_bone: List[np.ndarray] = []
    all_idx: List[np.ndarray] = []
    v_offset = 0

    for (bone_id, mat_id, cell), tri_chunks in sorted(grouped_tris.items()):
        merged = np.concatenate(tri_chunks, axis=0)
        v_p, v_n, f_i = _cluster_decimate_and_smooth_normals(merged, cell_size=cell)
        if len(v_p) == 0 or len(f_i) == 0:
            continue
        all_pos.append(v_p)
        all_nrm.append(v_n)
        all_uv.append(np.zeros((len(v_p), 2), dtype=np.float32))
        all_mat.append(np.full(len(v_p), mat_id, dtype=np.uint8))
        all_bone.append(np.full(len(v_p), bone_id, dtype=np.uint8))
        all_idx.append(f_i + v_offset)
        v_offset += len(v_p)

    # 4. 提取真实雕刻头部 aiq11_pro_head_projector.glb
    head_to_neck_urdf = np.array([[0.0, 0.0, 1.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float64)
    head_off_urdf = np.array([0.035, 0.0, 0.102], dtype=np.float64)
    tf_neck3 = link_tf["neck_l3"]
    head_bone_id = bone_index_map["head"]
    head_mat_map = {
        "AIQ11_WhiteHelmet": MAT_INDEX["white_armor"],
        "AIQ11_GreenTrim": MAT_INDEX["head_green_trim"],
        "AIQ11_DarkTrim": MAT_INDEX["carbon_dark"],
        "AIQ11_Projector_Visor": MAT_INDEX["visor_face"],
    }

    for mname, h_pos, h_tris, h_uv in _load_head_projector_glb(head_glb_path):
        pts_neck_u = h_pos @ head_to_neck_urdf.T + head_off_urdf
        pts_world_u = pts_neck_u @ tf_neck3[:3, :3].T + tf_neck3[:3, 3]
        pts_head_g = cute_proportion_warp(to_gltf_pts(pts_world_u), is_head=True)
        mid = head_mat_map.get(mname, MAT_INDEX["white_armor"])

        if mname == "AIQ11_Projector_Visor" and h_uv is not None:
            p0, p1, p2 = pts_head_g[h_tris[:, 0]], pts_head_g[h_tris[:, 1]], pts_head_g[h_tris[:, 2]]
            fn = np.cross(p1 - p0, p2 - p0)
            vn = np.zeros_like(pts_head_g)
            for c in range(3):
                np.add.at(vn, h_tris[:, c], fn)
            vlen = np.linalg.norm(vn, axis=1, keepdims=True)
            vn = np.where(vlen > 1e-12, vn / np.maximum(vlen, 1e-12), np.array([[0.0, 0.0, 1.0]]))

            all_pos.append(pts_head_g.astype(np.float32))
            all_nrm.append(vn.astype(np.float32))
            all_uv.append(np.clip(h_uv, 0.0, 1.0).astype(np.float32))
            all_mat.append(np.full(len(pts_head_g), mid, dtype=np.uint8))
            all_bone.append(np.full(len(pts_head_g), head_bone_id, dtype=np.uint8))
            all_idx.append(h_tris.astype(np.uint32) + v_offset)
            v_offset += len(pts_head_g)
        else:
            if mname == "AIQ11_DarkTrim":
                # 内衬黑框向头心微收 1.2mm，防止减面后在光学面罩边缘渗出黑点
                hc = pts_head_g.mean(axis=0, keepdims=True)
                dv = pts_head_g - hc
                dl = np.maximum(np.linalg.norm(dv, axis=1, keepdims=True), 1e-6)
                pts_head_g = pts_head_g - (dv / dl) * 0.0012
            v_p, v_n, f_i = _cluster_decimate_and_smooth_normals(pts_head_g[h_tris], cell_size=0.0095)
            all_pos.append(v_p)
            all_nrm.append(v_n)
            all_uv.append(np.zeros((len(v_p), 2), dtype=np.float32))
            all_mat.append(np.full(len(v_p), mid, dtype=np.uint8))
            all_bone.append(np.full(len(v_p), head_bone_id, dtype=np.uint8))
            all_idx.append(f_i + v_offset)
            v_offset += len(v_p)

    def warped_joint(link_key: str, is_head: bool = False) -> np.ndarray:
        return cute_proportion_warp(raw_link_pos_gltf[link_key][None, :], is_head=is_head)[0]

    joint_lookup = {
        "root": np.array([0.0, 0.0, 0.0]),
        "hips": warped_joint("base_link"),
        "spine": warped_joint("torso_l1"),
        "chest": warped_joint("torso_l3"),
        "neck": warped_joint("neck_l1"),
        "head": warped_joint("neck_l3", is_head=True) + np.array([0.0, 0.060, 0.015]),
        "leftShoulder": warped_joint("l_arm_l1"),
        "leftUpperArm": warped_joint("l_arm_l2"),
        "leftLowerArm": warped_joint("l_arm_l4"),
        "leftHand": warped_joint("l_arm_l7"),
        "rightShoulder": warped_joint("r_arm_l1"),
        "rightUpperArm": warped_joint("r_arm_l2"),
        "rightLowerArm": warped_joint("r_arm_l4"),
        "rightHand": warped_joint("r_arm_l7"),
        "leftUpperLeg": warped_joint("l_leg_l2"),
        "leftLowerLeg": warped_joint("l_leg_l4"),
        "leftFoot": warped_joint("l_foot_l0"),
        "rightUpperLeg": warped_joint("r_leg_l2"),
        "rightLowerLeg": warped_joint("r_leg_l4"),
        "rightFoot": warped_joint("r_foot_l0"),
    }
    bone_positions = np.zeros((len(HUMANOID_BONES), 3), dtype=np.float32)
    for i, (bname, _, _) in enumerate(HUMANOID_BONES):
        bone_positions[i] = joint_lookup[bname].astype(np.float32)

    final_pos = np.concatenate(all_pos, axis=0).astype(np.float32)
    final_nrm = np.concatenate(all_nrm, axis=0).astype(np.float32)
    final_uv = np.concatenate(all_uv, axis=0).astype(np.float32)
    final_mat = np.concatenate(all_mat, axis=0).astype(np.uint8)
    final_bone = np.concatenate(all_bone, axis=0).astype(np.uint8)

    if len(final_pos) > 62000:
        raise RuntimeError(f"顶点数 ({len(final_pos)}) 超出 uint16 安全预算 (62000)")

    final_tris = np.concatenate(all_idx, axis=0).astype(np.uint16)

    min_b, max_b = final_pos.min(axis=0), final_pos.max(axis=0)
    shift = np.array([-0.5 * (min_b[0] + max_b[0]), -min_b[1], -0.5 * (min_b[2] + max_b[2])], dtype=np.float32)
    final_pos += shift
    bone_positions[1:] += shift

    np.savez_compressed(
        RIG_NPZ_PATH,
        pos_f16=final_pos.astype(np.float16),
        nrm_i8=np.clip(np.round(final_nrm * 127.0), -127, 127).astype(np.int8),
        uv_u16=np.clip(np.round(final_uv * 65535.0), 0, 65535).astype(np.uint16),
        mat_u8=final_mat,
        bone_u8=final_bone,
        tris_u16=final_tris,
        bone_pos_f32=bone_positions,
    )

    return {
        "verts": int(len(final_pos)),
        "tris": int(len(final_tris)),
        "npz_bytes": int(RIG_NPZ_PATH.stat().st_size),
        "height_mm": int(round(float(final_pos[:, 1].max() - final_pos[:, 1].min()) * 1000)),
    }
