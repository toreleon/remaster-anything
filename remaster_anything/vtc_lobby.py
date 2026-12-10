"""Export the static models in the Audition VTC 6.26 main lobby to glTF."""

from collections import defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import struct
from tempfile import NamedTemporaryFile

import numpy as np
from PIL import Image

from .gltf import glb_bytes, png_bytes


LOBBY = Path("model/mainlobby/lightmap_mainlobby")


class MeshReader:
    """Cursor over little-endian Delight3D records in the verified lobby variant."""

    def __init__(self, data):
        self.data = data
        self.offset = 0

    def take(self, size):
        end = self.offset + size
        if end > len(self.data):
            raise ValueError(f"Truncated record at byte {self.offset}")
        result = memoryview(self.data)[self.offset:end]
        self.offset = end
        return result

    def fields(self, layout):
        return struct.unpack(layout, self.take(struct.calcsize(layout)))

    def uint(self):
        return self.fields("<I")[0]

    def array(self, dtype, count, width):
        size = np.dtype(dtype).itemsize * count * width
        values = np.frombuffer(self.take(size), dtype=dtype).reshape(count, width)
        if not np.isfinite(values).all():
            raise ValueError("Non-finite mesh attribute")
        return values

    def hierarchy(self):
        if bytes(self.take(30)) != b"Delight3D 3D DynamicObjectFile":
            raise ValueError("Unrecognized RGM header")
        self.take(11)
        names, parents, pending = [], [], [-1]
        while pending:
            end = self.data.find(b"\0", self.offset, self.offset + 256)
            if end == -1:
                raise ValueError("Missing node name terminator")
            name = bytes(self.take(end - self.offset + 1))[:-1].decode("cp949", errors="replace")
            parents.append(pending.pop())
            children = self.fields("<B")[0]
            pending.extend([len(names)] * children)
            names.append(name)
        self.take(8)
        return names, parents


@dataclass
class Mesh:
    name: str
    transform: np.ndarray
    vertices: np.ndarray
    second_uv: np.ndarray | None
    faces: np.ndarray
    counts: list
    materials: list


def read_mesh(path):
    reader = MeshReader(path.read_bytes())
    names, parents = reader.hierarchy()
    mesh = None
    while reader.offset < len(reader.data):
        tag, node, parent = reader.fields("<BHh")
        if tag != 42 or not 0 < node < len(names) or parent not in (parents[node], parents[node] - 1):
            raise ValueError("Unsupported RGM node record")
        transform = reader.array("<f4", 4, 3).astype(float)
        count = reader.uint()
        if count == 0:
            continue
        if mesh is not None or not 3 <= count <= 65536 or reader.fields("<B")[0] != 0:
            raise ValueError("Expected a static lobby mesh with one drawable node")
        vertices = reader.array("<f4", count, 8)
        triangles = reader.uint()
        second_uv = None
        if triangles == 0:
            second_uv = reader.array("<f4", count, 2)
            triangles = reader.uint()
        faces = reader.array("<u2", triangles, 3)
        if not triangles or faces.max() >= count:
            raise ValueError("Invalid triangle indices")
        groups = reader.uint()
        if not 1 <= groups <= 1024:
            raise ValueError("Invalid material group count")
        runs = [reader.uint() for _ in range(groups)]
        slots = reader.uint()
        if sum(runs) != triangles or not 1 <= slots <= groups:
            raise ValueError("Material groups do not account for the mesh")
        materials = []
        for _ in range(slots):
            name, flags = reader.fields("<40sB")
            if flags > 7:
                raise ValueError("Unsupported native material flags")
            materials.append((name.split(b"\0", 1)[0].decode("ascii"), flags))
        mesh = Mesh(names[node], transform, vertices, second_uv, faces, runs, materials)
    if mesh is None:
        raise ValueError("No drawable mesh found")
    return mesh


class LobbyScene:
    def __init__(self, directory):
        self.directory = directory
        self.textures_by_name = defaultdict(list)
        for path in sorted(directory.rglob("*.dds")):
            self.textures_by_name[path.stem.casefold()].append(path)
        self.binary = bytearray()
        self.views = []
        self.accessors = []
        self.materials = []
        self.images = []
        self.meshes = []
        self.nodes = []
        self.material_index = {}
        self.image_index = {}

    def append(self, data, target=None):
        self.binary.extend(b"\0" * (-len(self.binary) % 4))
        view = {"buffer": 0, "byteOffset": len(self.binary), "byteLength": len(data)}
        if target is not None:
            view["target"] = target
        self.views.append(view)
        self.binary.extend(data)
        return len(self.views) - 1

    def accessor(self, values, index=False):
        array = np.ascontiguousarray(values, dtype="<u2" if index else "<f4")
        columns = 1 if array.ndim == 1 else array.shape[1]
        accessor = {"bufferView": self.append(array.tobytes(), 34963 if index else 34962),
                    "componentType": 5123 if index else 5126, "count": len(array),
                    "type": {1: "SCALAR", 2: "VEC2", 3: "VEC3"}[columns]}
        if not index:
            accessor.update(min=array.min(axis=0).tolist(), max=array.max(axis=0).tolist())
        self.accessors.append(accessor)
        return len(self.accessors) - 1

    def material(self, path, name, flags, unresolved):
        candidates = self.textures_by_name.get(Path(name).stem.casefold(), [])
        nearby = [p for p in candidates if p.parent == path.parent]
        matches = nearby or candidates
        texture = matches[0] if len(matches) == 1 else None
        if texture is None:
            unresolved.add(name)
        key = (texture, name.casefold(), flags)
        if key not in self.material_index:
            pbr = {"metallicFactor": 0, "roughnessFactor": 1}
            if texture:
                if texture not in self.image_index:
                    with Image.open(texture) as image:
                        pixels = png_bytes(image.convert("RGBA"))
                    self.image_index[texture] = len(self.images)
                    self.images.append({"name": texture.relative_to(self.directory).as_posix(),
                                        "mimeType": "image/png", "bufferView": self.append(pixels)})
                pbr["baseColorTexture"] = {"index": self.image_index[texture]}
            material = {"name": f"{name} / {flags}", "doubleSided": flags in (0, 2, 4, 6),
                        "alphaMode": "BLEND" if flags in (4, 5, 6, 7) else "OPAQUE",
                        "pbrMetallicRoughness": pbr, "extras": {"native_material_flag": flags}}
            self.material_index[key] = len(self.materials)
            self.materials.append(material)
        return self.material_index[key]

    def add(self, path):
        mesh = read_mesh(path)
        # Source matrices act on row vectors. Reflect Z for glTF's handedness.
        basis = mesh.transform[:3]
        determinant = np.linalg.det(basis)
        if abs(determinant) < 1e-10:
            raise ValueError("Singular native transform")
        reflection = np.array([1., 1., -1.])
        positions = (mesh.vertices[:, :3] @ basis + mesh.transform[3]) * reflection
        normals = (mesh.vertices[:, 3:6] @ np.linalg.inv(basis).T) * reflection
        lengths = np.linalg.norm(normals, axis=1)
        if np.any(lengths < 1e-6):
            raise ValueError("Degenerate vertex normal")
        attrs = {"POSITION": self.accessor(positions), "NORMAL": self.accessor(normals / lengths[:, None]),
                 "TEXCOORD_0": self.accessor(mesh.vertices[:, 6:8])}
        if mesh.second_uv is not None:
            attrs["TEXCOORD_1"] = self.accessor(mesh.second_uv)
        batches, unresolved = defaultdict(list), set()
        start = 0
        for index, count in enumerate(mesh.counts):
            chunk = mesh.faces[start:start + count]
            start += count
            if not count:
                continue
            slot = 0 if len(mesh.materials) == 1 else index
            name, flags = mesh.materials[slot] if slot < len(mesh.materials) else ("", 3)
            material = self.material(path, name or "(no diffuse binding)", flags, unresolved)
            batches[material].append(chunk[:, [0, 2, 1]] if determinant > 0 else chunk)
        primitives = [{"attributes": attrs, "material": material,
                       "indices": self.accessor(np.concatenate(chunks).ravel(), index=True)}
                      for material, chunks in batches.items()]
        self.nodes.append({"name": f"{path.stem} / {mesh.name}", "mesh": len(self.meshes)})
        self.meshes.append({"name": mesh.name, "primitives": primitives})
        return {"file": path.name, "source_vertices": len(positions), "triangles": len(mesh.faces),
                "second_uv": mesh.second_uv is not None, "unresolved_diffuse": sorted(unresolved)}

    def encode(self):
        document = {"asset": {"version": "2.0", "generator": "Remaster Anything native Audition study"},
                    "scene": 0, "scenes": [{"nodes": list(range(len(self.nodes)))}],
                    "nodes": self.nodes, "meshes": self.meshes, "materials": self.materials,
                    "accessors": self.accessors, "bufferViews": self.views,
                    "buffers": [{"byteLength": len(self.binary)}]}
        if self.images:
            document.update(images=self.images, textures=[{"source": i} for i in range(len(self.images))])
        return glb_bytes(document, self.binary)


def export_lobby(native, scene_name, output):
    if output.suffix.lower() != ".glb":
        raise ValueError("Choose a .glb output file")
    directory = native / LOBBY
    if scene_name == "main-lobby":
        manifest = native / "manifest.json"
        if manifest.is_file():
            members = (Path(member["path"]) for member in json.loads(manifest.read_text(encoding="utf-8"))["members"])
            sources = sorted(native / name for name in members if name.parent == LOBBY and name.suffix == ".rgm")
        else:
            sources = sorted(directory.glob("*.rgm"))
    elif scene_name == "dancinghall":
        sources = [directory / "dancinghall.rgm", directory / "dancinghall_ani.rgm"]
    else:
        raise ValueError(f"Unknown lobby scene: {scene_name}")
    if not sources:
        raise ValueError(f"No native RGM files found in {directory}")
    scene = LobbyScene(directory)
    files = []
    for path in sources:
        try:
            files.append(scene.add(path))
        except ValueError as error:
            raise ValueError(f"{path.name}: {error}") from error
    data = scene.encode()
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = NamedTemporaryFile(dir=output.parent, delete=False)
    temporary = Path(stage.name)
    try:
        with stage:
            stage.write(data)
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)
    return {"scene": scene_name, "meshes": len(files), "source_vertices": sum(f["source_vertices"] for f in files),
            "triangles": sum(f["triangles"] for f in files), "embedded_diffuse_textures": len(scene.images),
            "files": files}
