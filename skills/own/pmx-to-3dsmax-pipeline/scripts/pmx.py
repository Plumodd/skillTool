"""Minimal, dependency-free PMX 2.0/2.1 reader for mesh and skeletal transfer.

Scope note (see review item #11): this reader intentionally covers only the
basics needed for mesh + skeleton + skin transfer. Morph, rigid bodies, joints
and physics are NOT parsed and will not appear in the exported scene.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
import struct
from typing import BinaryIO


class PMXError(ValueError):
    """Raised when a PMX file is malformed or unsupported."""


@dataclass
class Header:
    version: float
    encoding: str
    additional_uvs: int
    vertex_index_size: int
    texture_index_size: int
    material_index_size: int
    bone_index_size: int
    morph_index_size: int
    rigid_index_size: int


@dataclass
class Vertex:
    position: tuple[float, float, float]
    normal: tuple[float, float, float]
    uv: tuple[float, float]
    weights: list[tuple[int, float]] = field(default_factory=list)
    deform_type: str = "BDEF1"


@dataclass
class Material:
    name: str
    name_en: str
    diffuse: tuple[float, float, float, float]
    specular: tuple[float, float, float]
    specular_power: float
    ambient: tuple[float, float, float]
    draw_flags: int
    texture_index: int
    sphere_index: int
    sphere_mode: int
    index_count: int


@dataclass
class Bone:
    name: str
    name_en: str
    position: tuple[float, float, float]
    parent_index: int
    layer: int
    flags: int
    tail_index: int = -1
    tail_offset: tuple[float, float, float] = (0.0, 1.0, 0.0)
    inherit_parent_index: int = -1
    inherit_weight: float = 0.0
    ik_target_index: int = -1
    ik_iterations: int = 0
    ik_angle_limit: float = 0.0


@dataclass
class PMXModel:
    name: str
    name_en: str
    header: Header
    vertices: list[Vertex]
    faces: list[tuple[int, int, int]]
    textures: list[str]
    materials: list[Material]
    bones: list[Bone]
    source: Path
    deform_types: set = field(default_factory=set)
    warnings: list = field(default_factory=list)


class Reader:
    def __init__(self, stream: BinaryIO):
        self.stream = stream

    def read(self, size: int) -> bytes:
        data = self.stream.read(size)
        if len(data) != size:
            raise PMXError(f"文件意外结束：需要 {size} 字节，仅读到 {len(data)} 字节")
        return data

    def unpack(self, fmt: str):
        return struct.unpack("<" + fmt, self.read(struct.calcsize("<" + fmt)))

    def u8(self) -> int:
        return self.unpack("B")[0]

    def i32(self) -> int:
        return self.unpack("i")[0]

    def f32(self) -> float:
        return self.unpack("f")[0]

    def vec2(self):
        return self.unpack("2f")

    def vec3(self):
        return self.unpack("3f")

    def vec4(self):
        return self.unpack("4f")

    def text(self, encoding: str) -> str:
        size = self.i32()
        if size < 0 or size > 256 * 1024 * 1024:
            raise PMXError(f"非法文本长度：{size}")
        raw = self.read(size)
        try:
            return raw.decode(encoding).rstrip("\x00")
        except UnicodeDecodeError as exc:
            raise PMXError(f"文本解码失败（{encoding}）：{exc}") from exc

    def index(self, size: int, signed: bool) -> int:
        formats = {
            (1, False): "B", (2, False): "H", (4, False): "i",
            (1, True): "b", (2, True): "h", (4, True): "i",
        }
        if size not in (1, 2, 4):
            raise PMXError(f"非法索引宽度：{size}")
        return self.unpack(formats[(size, signed)])[0]


def _count(reader: Reader, label: str, maximum: int = 100_000_000) -> int:
    value = reader.i32()
    if value < 0 or value > maximum:
        raise PMXError(f"{label} 数量非法：{value}")
    return value


def _finite(values: tuple[float, ...]) -> bool:
    return all(math.isfinite(v) for v in values)


def load_pmx(path: str | Path) -> PMXModel:
    source = Path(path).expanduser().resolve()
    if not source.is_file():
        raise PMXError(f"找不到 PMX 文件：{source}")
    with source.open("rb") as stream:
        r = Reader(stream)
        if r.read(4) != b"PMX ":
            raise PMXError("不是有效的 PMX 文件（文件头必须为 'PMX '）")
        version = r.f32()
        if not (2.0 <= version <= 2.11):
            raise PMXError(f"仅支持 PMX 2.0/2.1，当前版本为 {version}")
        globals_count = r.u8()
        if globals_count != 8:
            raise PMXError(f"不支持的 PMX 全局字段数：{globals_count}（应为 8）")
        settings = r.read(globals_count)
        encoding = "utf-16-le" if settings[0] == 0 else "utf-8" if settings[0] == 1 else None
        if encoding is None:
            raise PMXError(f"未知文本编码标记：{settings[0]}")
        if settings[1] > 4:
            raise PMXError(f"附加 UV 数量非法：{settings[1]}")
        if any(size not in (1, 2, 4) for size in settings[2:]):
            raise PMXError("PMX 索引宽度只能为 1、2 或 4 字节")
        header = Header(version, encoding, settings[1], *settings[2:8])
        name = r.text(encoding)
        name_en = r.text(encoding)
        r.text(encoding)  # Local comment.
        r.text(encoding)  # English comment.

        vertices: list[Vertex] = []
        unbound = 0
        deform_types: set = set()
        for vertex_index in range(_count(r, "顶点")):
            position = r.vec3()
            normal = r.vec3()
            uv = r.vec2()
            for _ in range(header.additional_uvs):
                r.vec4()
            if not _finite(position):
                raise PMXError(f"顶点 {vertex_index} 坐标含非法值（NaN/Inf）")
            if not _finite(normal):
                raise PMXError(f"顶点 {vertex_index} 法线含非法值（NaN/Inf）")
            deform = r.u8()
            weights: list[tuple[int, float]] = []
            if deform == 0:  # BDEF1
                weights = [(r.index(header.bone_index_size, True), 1.0)]
            elif deform == 1:  # BDEF2
                b0 = r.index(header.bone_index_size, True)
                b1 = r.index(header.bone_index_size, True)
                w0 = r.f32()
                weights = [(b0, w0), (b1, 1.0 - w0)]
            elif deform == 2:  # BDEF4
                bones = [r.index(header.bone_index_size, True) for _ in range(4)]
                raw_weights = list(r.unpack("4f"))
                weights = list(zip(bones, raw_weights))
            elif deform == 3:  # SDEF
                deform_types.add("SDEF")
                b0 = r.index(header.bone_index_size, True)
                b1 = r.index(header.bone_index_size, True)
                w0 = r.f32()
                weights = [(b0, w0), (b1, 1.0 - w0)]
                r.vec3()  # C
                r.vec3()  # R0
                r.vec3()  # R1
            elif deform == 4:  # PMX 2.1 QDEF
                deform_types.add("QDEF")
                bones = [r.index(header.bone_index_size, True) for _ in range(4)]
                raw_weights = list(r.unpack("4f"))
                weights = list(zip(bones, raw_weights))
            else:
                raise PMXError(f"顶点 {vertex_index} 使用未知权重类型 {deform}")
            r.f32()  # Edge scale.
            # 过滤非法/负权重，并合并重复骨骼索引（QDEF/BDEF4 可能重复）
            merged: dict = {}
            for b, w in weights:
                if not math.isfinite(w):
                    raise PMXError(f"顶点 {vertex_index} 的权重含非法值（NaN/Inf）")
                if b >= 0 and w > 0.0:
                    merged[b] = merged.get(b, 0.0) + w
            weights = [(b, merged[b]) for b in merged]
            if not weights:
                # 真正的「无绑定」顶点（MMD 允许 bone=-1）：绑定到 0 号骨骼作为兜底，
                # 但记录计数以便导出时告警；这里不再静默伪装成合法数据。
                unbound += 1
                weights = [(0, 1.0)]
            total = sum(w for _, w in weights)
            if total <= 0.0:
                weights = [(weights[0][0], 1.0)]
            else:
                weights = [(b, w / total) for b, w in weights]
            vertices.append(Vertex(position, normal, uv, weights,
                                   "SDEF" if "SDEF" in deform_types and deform == 3
                                   else "QDEF" if "QDEF" in deform_types and deform == 4
                                   else {0: "BDEF1", 1: "BDEF2", 2: "BDEF4"}[deform]))

        index_count = _count(r, "面索引")
        if index_count % 3:
            raise PMXError(f"面索引数 {index_count} 不是 3 的倍数")
        flat_faces = [r.index(header.vertex_index_size, False) for _ in range(index_count)]
        if any(index < 0 or index >= len(vertices) for index in flat_faces):
            raise PMXError("面数据引用了不存在的顶点（含负数索引）")
        faces = [tuple(flat_faces[i:i + 3]) for i in range(0, index_count, 3)]

        textures = [r.text(encoding) for _ in range(_count(r, "贴图", 1_000_000))]
        materials: list[Material] = []
        material_index_total = 0
        for _ in range(_count(r, "材质", 1_000_000)):
            mat_name = r.text(encoding)
            mat_name_en = r.text(encoding)
            diffuse = r.vec4()
            specular = r.vec3()
            specular_power = r.f32()
            ambient = r.vec3()
            draw_flags = r.u8()
            r.vec4()  # Edge colour.
            r.f32()  # Edge size.
            texture_index = r.index(header.texture_index_size, True)
            sphere_index = r.index(header.texture_index_size, True)
            sphere_mode = r.u8()
            toon_shared = r.u8()
            if toon_shared:
                r.u8()
            else:
                r.index(header.texture_index_size, True)
            r.text(encoding)  # Memo.
            mat_indices = _count(r, "材质面索引")
            if mat_indices % 3:
                raise PMXError(f"材质「{mat_name}」的索引数 {mat_indices} 不是 3 的倍数")
            material_index_total += mat_indices
            if not _finite(diffuse) or not _finite(specular) or not _finite(ambient):
                raise PMXError(f"材质「{mat_name}」的颜色含非法值（NaN/Inf）")
            materials.append(Material(
                mat_name, mat_name_en, diffuse, specular, specular_power,
                ambient, draw_flags, texture_index, sphere_index, sphere_mode,
                mat_indices,
            ))
        if material_index_total != index_count:
            raise PMXError(
                f"材质面索引总和 {material_index_total} 与总面索引数 {index_count} 不一致")
        if any(not _finite(d) for m in materials for d in (m.diffuse, m.specular, m.ambient)):
            # 二次保险（上面已检查，这里保留防御性约束）
            pass

        bones: list[Bone] = []
        for _ in range(_count(r, "骨骼", 1_000_000)):
            bone_name = r.text(encoding)
            bone_name_en = r.text(encoding)
            position = r.vec3()
            parent_index = r.index(header.bone_index_size, True)
            layer = r.i32()
            flags = r.unpack("H")[0]
            tail_index = -1
            tail_offset = (0.0, 1.0, 0.0)
            if flags & 0x0001:
                tail_index = r.index(header.bone_index_size, True)
            else:
                tail_offset = r.vec3()
            inherit_parent_index = -1
            inherit_weight = 0.0
            if flags & 0x0300:
                inherit_parent_index = r.index(header.bone_index_size, True)
                inherit_weight = r.f32()
            if flags & 0x0400:
                r.vec3()  # Fixed axis.
            if flags & 0x0800:
                r.vec3()  # Local X axis.
                r.vec3()  # Local Z axis.
            if flags & 0x2000:
                r.i32()  # External parent key.
            ik_target_index = -1
            ik_iterations = 0
            ik_angle_limit = 0.0
            if flags & 0x0020:
                ik_target_index = r.index(header.bone_index_size, True)
                ik_iterations = r.i32()
                ik_angle_limit = r.f32()
                for _ in range(_count(r, "IK 链接", 100_000)):
                    r.index(header.bone_index_size, True)
                    limited = r.u8()
                    if limited:
                        r.vec3()
                        r.vec3()
            if not _finite(position):
                raise PMXError(f"骨骼「{bone_name}」坐标含非法值（NaN/Inf）")
            bones.append(Bone(
                bone_name, bone_name_en, position, parent_index, layer, flags,
                tail_index, tail_offset, inherit_parent_index, inherit_weight,
                ik_target_index, ik_iterations, ik_angle_limit,
            ))

        bone_count = len(bones)
        # 顶点权重引用的骨骼必须存在
        for vi, v in enumerate(vertices):
            for b, w in v.weights:
                if b < 0 or b >= bone_count:
                    raise PMXError(f"顶点 {vi} 引用了不存在的骨骼索引 {b}")
        # 骨骼索引边界与父链环检测
        _validate_bone_hierarchy(bones)

    if len({bone.name for bone in bones}) != len(bones):
        raise PMXError("PMX 中存在重名骨骼；为避免 FBX/3ds Max 权重错绑，请先修正重名骨骼")

    warnings: list = []
    if unbound:
        warnings.append(f"{unbound} 个顶点在 PMX 中无绑定骨骼，已兜底绑定到 0 号骨骼。")
    if "SDEF" in deform_types:
        warnings.append("模型含 SDEF 顶点：本工具按近似线性混合蒙皮(LBS)处理，"
                        "肩/肘/腕的旋转中心与体积保真会丢失。")
    if "QDEF" in deform_types:
        warnings.append("模型含 QDEF 顶点：本工具按近似线性混合蒙皮(LBS)处理，"
                        "双四元数的抗糖纸效应会丢失。")
    return PMXModel(name, name_en, header, vertices, faces, textures, materials,
                    bones, source, deform_types, warnings)


def _validate_bone_hierarchy(bones: list[Bone]) -> None:
    count = len(bones)
    for i, bone in enumerate(bones):
        for label, idx in (("parent", bone.parent_index),
                           ("tail", bone.tail_index),
                           ("inherit", bone.inherit_parent_index),
                           ("ik_target", bone.ik_target_index)):
            if idx != -1 and not (0 <= idx < count):
                raise PMXError(f"骨骼「{bone.name}」的 {label}_index={idx} 越界")
        # 父链环检测
        if bone.parent_index != -1:
            seen = {i}
            cur = bone.parent_index
            while cur != -1:
                if cur in seen:
                    raise PMXError(f"骨骼「{bone.name}」的父链存在环（节点 {cur}）")
                if not (0 <= cur < count):
                    break
                seen.add(cur)
                cur = bones[cur].parent_index
