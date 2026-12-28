"""爱湫 (AiQiu) 纯 3D 真实雕刻骨骼模型、多样化立体装扮与贴图构建模块."""

from .atlas import build_texture_atlas, render_3d_portrait_thumbnail
from .eir_extractor import extract_from_eir_model_editor
from .rig import build_aiqiu_glb, build_aiqiu_variant_bundle

__all__ = [
    "build_aiqiu_glb",
    "build_aiqiu_variant_bundle",
    "build_texture_atlas",
    "extract_from_eir_model_editor",
    "render_3d_portrait_thumbnail",
]
