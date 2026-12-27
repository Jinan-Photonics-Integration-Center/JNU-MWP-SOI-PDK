# -*- coding: utf-8 -*-
# 时间: 2026-12

"""本地 MCP 的 KLayout 批处理进程。坐标、尺寸及端口宽度均以 µm 表示。"""

from dataclasses import dataclass
import importlib
import json
import math
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "pymacros"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pya
from _editing import Editing, capacity, layer_info

from JNU_MWP_tools.actions import path_to_waveguide as waveguide
from JNU_MWP_tools.core.component_libraries import (
    BLACK, WHITE, PCELL_LIBRARY,
)
from JNU_MWP_tools.core.common import PIN_LAYER
from JNU_MWP_tools.core.internal_waveguide_registry import ensure_internal_waveguide_pcells
from JNU_MWP_tools.core.pdk_identity import PDK_VERSION, TECHNOLOGY_NAME

_LIBRARIES = (PCELL_LIBRARY, *BLACK.values())
if os.environ.get("JNU_MCP_WHITEBOXES") == "1":
    _LIBRARIES += tuple(WHITE.values())


def _library(name, *, optional=False):
    if name not in _LIBRARIES:
        raise ValueError(f"Unknown JNU SOI library: {name}")
    lib = pya.Library.library_by_name(name)
    if lib is None:
        module = "JNULib_BlackBox" if name in BLACK.values() else "JNULib"
        try:
            importlib.import_module(module)
        except ModuleNotFoundError as error:
            if error.name != module:
                raise
        lib = pya.Library.library_by_name(name)
    if lib is None:
        if optional:
            return None
        raise ValueError(f"Library is not installed: {name}")
    return lib.layout()


def _number(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"Expected a finite number, got {value!r}")
    return float(value)


def _xy(point):
    if not isinstance(point, (list, tuple)) or len(point) != 2:
        raise ValueError("Coordinates must be [x, y] in µm.")
    return tuple(_number(value) for value in point)


@dataclass(frozen=True)
class Port:
    name: str
    xy_um: tuple
    width_um: float
    direction_deg: int


def _ports(cell, transform=None, pin_layer=PIN_LAYER):
    """递归匹配同一坐标的 PinRec 文字和两点端口 Path。"""
    layout = cell.layout()
    layer = layout.find_layer(pin_layer)
    if layer is None:
        return []
    labels, paths = {}, {}
    iterator = cell.begin_shapes_rec(layer)
    while not iterator.at_end():
        shape = iterator.shape()
        trans = iterator.itrans()
        if transform is not None:
            trans = transform * trans
        if shape.is_text():
            text = shape.text
            disp = text.trans.disp
            point = trans * pya.Point(disp.x, disp.y)
            labels.setdefault((point.x, point.y), set()).add(text.string)
        elif shape.is_path() and shape.path.width > 0:
            path = shape.path.transformed(trans)
            points = list(path.each_point())
            if len(points) == 2:
                a, b = points
                dx, dy = b.x - a.x, b.y - a.y
                if (dx == 0) != (dy == 0):
                    # PinRec 奇数 DBU 端点按源局部坐标的整数中心处理。
                    a0, b0 = list(shape.path.each_point())
                    center = trans * pya.Point((a0.x + b0.x)//2, (a0.y + b0.y)//2)
                    direction = (0 if dx > 0 else 180) if dx else (90 if dy > 0 else 270)
                    paths.setdefault((center.x, center.y), set()).add((path.width, direction))
        iterator.next()
    return [Port(name, (x * layout.dbu, y * layout.dbu), width * layout.dbu, direction)
            for (x, y), records in sorted(paths.items())
            for name in sorted(labels.get((x, y), ()))
            for width, direction in sorted(records)]


def _editable(library_layout, name):
    decl = library_layout.pcell_declaration(name)
    return {p.name: p for p in decl.get_parameters() if not p.hidden and not p.readonly} if decl else {}


def _parameter_value(spec, value):
    types = pya.PCellDeclarationHelper
    if spec.type == types.TypeLayer:
        value = waveguide._parse_waveguide_layer(value)
    elif spec.type == types.TypeDouble:
        value = _number(value)
    elif spec.type == types.TypeInt and type(value) is not int:
        raise ValueError(f"{spec.name} requires an integer.")
    elif spec.type == types.TypeBoolean and type(value) is not bool:
        raise ValueError(f"{spec.name} requires a boolean.")
    elif spec.type == types.TypeString and not isinstance(value, str):
        raise ValueError(f"{spec.name} requires a string.")
    choices = spec.choice_values()
    if choices and value not in choices:
        raise ValueError(f"{spec.name} must be one of {choices!r}.")
    return value


def _json_value(value):
    return f"{value.layer}/{value.datatype}" if isinstance(value, pya.LayerInfo) else value


def _list_components(library, query):
    entries = {}
    for name in ([library] if library else _LIBRARIES):
        lib = _library(name, optional=not library)
        if lib is None:
            continue
        names = list(lib.pcell_names())
        names.extend(cell.name for cell in lib.top_cells() if not cell.is_pcell_variant())
        entries[name] = sorted(n for n in names if query.casefold() in n.casefold())
    return {"libraries": entries}


def _component_info(library, name, parameters):
    design = _Design()
    inst = design.place("device", name, library=library, parameters=parameters)
    bbox = inst.dbbox()
    return {
        "library": library, "name": name,
        "bbox_um": [bbox.left, bbox.bottom, bbox.right, bbox.top],
        "ports": [p.__dict__ for p in design.ports("device")],
        "parameters": {
            p.name: {"default": _json_value(p.default), "description": p.description,
                     "choices": [_json_value(v) for v in p.choice_values()]}
            for p in _editable(_library(library), name).values()
        },
    }


class _Design(Editing):
    """新建独立版图，使用调用方指定的实例 ID 引用器件。"""

    ensure_library = staticmethod(_library)

    def __init__(self, top="TOP", dbu=0.001):
        dbu = _number(dbu)
        if dbu <= 0:
            raise ValueError("dbu must be positive.")
        if not isinstance(top, str) or not top.strip():
            raise ValueError("top must be a non-empty cell name.")
        self.layout = pya.Layout()
        self.layout.dbu = dbu
        self.layout.technology_name = TECHNOLOGY_NAME
        self.cell = self.layout.create_cell(top)
        self._instances = {}
        self._paths = {}

    def _point(self, point):
        x, y = _xy(point)
        return pya.DPoint(x, y).to_itype(self.layout.dbu)

    def place(self, id, name, at=(0, 0), *, library, parameters=None, rotation=0, mirror=False):
        """放置固定器件或公开 PCell；旋转以逆时针角度表示。"""
        if not isinstance(id, str) or not id or id in self._instances:
            raise ValueError(f"Instance ID is empty or already used: {id!r}")
        if not isinstance(name, str) or not name:
            raise ValueError("name must be a non-empty cell name.")
        if type(rotation) is not int or rotation not in (0, 90, 180, 270) or type(mirror) is not bool:
            raise ValueError("rotation must be 0/90/180/270 and mirror must be boolean.")
        point = self._point(at)
        lib = _library(library)
        if parameters is None:
            parameters = {}
        if not isinstance(parameters, dict):
            raise ValueError("parameters must be an object.")
        if name in lib.pcell_names():
            specs = _editable(lib, name)
            if set(parameters) - specs.keys():
                raise ValueError(f"Unknown or read-only parameters: {sorted(set(parameters) - specs.keys())}")
            values = {key: _parameter_value(specs[key], value) for key, value in parameters.items()}
            child = self.layout.create_cell(name, library, values)
        else:
            fixed = lib.cell(name)
            if fixed is None or fixed.is_pcell_variant() or not fixed.is_top():
                raise ValueError(f"Device not found: {library}/{name}. Whiteboxes require installation.")
            if parameters:
                raise ValueError("Fixed cells do not take parameters.")
            child = self.layout.create_cell(name, library)
        if child is None or child.is_empty() or not child.is_library_cell():
            raise ValueError(f"Device produced no geometry: {library}/{name}")
        trans = pya.Trans(rotation // 90, mirror, point.x, point.y)
        instance = self.cell.insert(pya.CellInstArray(child.cell_index(), trans))
        self._instances[id] = instance
        return instance

    def ports(self, id, pin_layer="1/10"):
        """返回实例在顶层中的光端口坐标、朝向及宽度。"""
        try:
            inst = self._instances[id]
        except KeyError as error:
            raise ValueError(f"Unknown instance ID: {id!r}") from error
        layer = layer_info(pin_layer)
        if not inst.is_regular_array():
            return _ports(inst.cell, inst.cplx_trans, layer)
        if inst.size() > 1000:
            raise ValueError("Array too large to expand individual pins (limit 1000).")
        base = _ports(inst.cell, inst.cplx_trans, layer)
        ports = []
        for col in range(inst.na):
            for row in range(inst.nb):
                delta = inst.a * col + inst.b * row
                for pin in base:
                    x, y = pin.xy_um
                    ports.append(Port(f"{pin.name}[{col},{row}]",
                                      (x + delta.x * self.layout.dbu, y + delta.y * self.layout.dbu),
                                      pin.width_um, pin.direction_deg))
        return ports

    def _port(self, reference):
        if not isinstance(reference, (list, tuple)) or len(reference) != 2:
            raise ValueError("A port reference must be [instance_id, pin_name].")
        id, name = reference
        matches = [port for port in self.ports(id) if port.name == name]
        if len(matches) != 1:
            raise ValueError(f"Port must exist and be unique: {id}/{name}")
        return matches[0]

    def waveguide(self, points, *, width=0.5, radius=20.0, bend_type="Circular",
                  bezier=0.35, euler_rmax=30.0, euler_rmin=10.0, layer="1/0", composite=None):
        """从曼哈顿点列生成原生单宽度或复合宽度 Waveguide；不自动缩小半径。"""
        if bend_type not in ("Circular", "Bezier", "Euler"):
            raise ValueError("bend_type must be Circular, Bezier or Euler.")
        layer = waveguide._parse_waveguide_layer(layer)
        if (layer.layer, layer.datatype) in ((1, 10), (1, 99), (68, 0), (10, 0), (998, 0)):
            raise ValueError("Choose a physical layer for the waveguide.")
        width = _number(width)
        if width < self.layout.dbu:
            raise ValueError("Width must be at least one database unit.")
        dbu = self.layout.dbu
        path = pya.Path([self._point(point) for point in points], round(width / dbu))
        values = {"width": path.width * dbu, "radius": _number(radius), "bend_type": bend_type,
                  "bezier": _number(bezier), "Euler_Rmax": _number(euler_rmax), "Euler_Rmin": _number(euler_rmin)}
        mode = waveguide.TAB_SINGLE
        if composite:
            mode = waveguide.TAB_COMPOSITE
            if composite["bend_width"] < dbu:
                raise ValueError("Bend width is less than one DBU.")
            values["straight_width"] = values.pop("width")
            values.update(composite)
        params = waveguide._result_from_editable_params(mode, values, dbu)
        analysis = capacity(path, params, dbu)
        if not analysis["possible"] or analysis["issues"]:
            issues = [f"segment {x['segment_number']}: {x['length_um']:.6g} / {x['required_um']:.6g} um"
                      for x in analysis["issues"][:10]]
            raise ValueError("Route segments cannot fit the requested effective bend radius. " + ", ".join(issues))
        params["waveguide_layer"] = layer
        path = pya.Path(analysis["points"], path.width)
        dpath, trans = waveguide._normalize_dpath_to_origin(path.to_dtype(dbu), dbu)
        child = waveguide._create_waveguide_cell(self.layout, dpath, params, 1)
        if child is None or child.is_empty():
            raise ValueError("Waveguide produced no geometry.")
        inst = self.cell.insert(pya.CellInstArray(child.cell_index(), trans))
        metadata = waveguide._composite_recovery_metadata(params) or {}
        metadata["waveguide_layer"] = layer.to_s()
        waveguide._store_waveguide_recovery_property(inst, dpath, metadata)
        waveguide._mark_waveguide(inst, mode)
        return inst

    def connect(self, start, end, via=(), **options):
        """按名称连接等宽端口，校验首尾线段方向；via 只填写中间拐点。"""
        first, last = self._port(start), self._port(end)
        if not math.isclose(first.width_um, last.width_um, rel_tol=0, abs_tol=self.layout.dbu / 2):
            raise ValueError("Port widths differ; insert a Taper before connecting.")
        if "width" in options:
            raise ValueError("Connection width is determined by the two ports.")
        points = [first.xy_um, *via, last.xy_um]
        coords = [self._point(point) for point in points]
        def along(a, b, direction):
            delta = b - a
            dx, dy = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[direction]
            return delta.x * dy == delta.y * dx and delta.x * dx + delta.y * dy > 0
        if not along(coords[0], coords[1], first.direction_deg) or not along(coords[-1], coords[-2], last.direction_deg):
            raise ValueError("The route must leave each port along its outward direction.")
        return self.waveguide(points, width=first.width_um, **options)

    def save_gds(self, path):
        """原子创建 GDS；不覆盖已有文件。重读确认顶层存在后再发布。"""
        target = Path(path)
        if target.suffix.lower() != ".gds":
            raise ValueError("Output must have a .gds extension.")
        if target.exists():
            raise FileExistsError(target)
        if self.cell.is_empty():
            raise ValueError("Cannot save an empty layout.")
        with tempfile.TemporaryDirectory(prefix=".jnu-mcp-", dir=target.parent) as folder:
            staged = Path(folder) / "layout.gds"
            options = pya.SaveLayoutOptions()
            options.gds2_write_cell_properties = True
            options.gds2_max_cellname_length = 255
            self.layout.write(str(staged), options)
            reread = pya.Layout()
            ensure_internal_waveguide_pcells(reread)
            reread.read(str(staged))
            top = reread.cell(self.cell.name)
            if top is None or top.is_empty():
                raise RuntimeError("GDS reread did not preserve the top cell.")
            if os.name == "nt":
                os.rename(staged, target)
            else:
                os.link(staged, target)
        return target


def _inspect(gds, cell, **opts):
    design = _Design()
    design.load(gds, cell)
    return design.inspect(**opts)


def _compare(gds, cell, group_a, group_b):
    from _analysis import _measure
    design = _Design()
    design.load(gds, cell)

    def group(keys):
        if len(keys) != len(set(keys)) or not set(keys) <= design._instances.keys():
            raise ValueError("Use distinct direct instance IDs from inspect_layout within each group.")
        return _measure(design.layout, design.cell, 100,
                        [design._instances[key] for key in keys])

    a, b = group(group_a), group(group_b)
    diff = round(a["total_length_um"] - b["total_length_um"], 9)
    return dict(group_a=a, group_b=b, difference_um=diff, absolute_difference_um=abs(diff))


def _build_layout(operations, output_name, top="TOP", dbu=0.001, gds=None, cell=""):
    design = _Design(top, dbu)
    if gds:
        design.load(gds, cell)
        if design.cell.is_proxy() or design.cell.is_locked():
            raise ValueError("Choose an editable local cell.")
    methods = {name: getattr(design, name) for name in (
        "place", "waveguide", "connect", "connect_cells", "snap", "array", "text",
        "numerical_text_array", "make_pins", "cell_block", "layer_exclude",
        "path_to_waveguide", "waveguide_to_path", "replace_blackboxes", "transform", "set_pitch",
        "import_cell", "place_cell", "replace_instance", "route_bundle", "pad_array", "metal_route")}
    results = []
    for index, op in enumerate(operations, 1):
        kind = op.pop("op")
        entry = {"op": kind}
        try:
            if kind == "layer_exclude" and index != len(operations):
                raise ValueError("layer_exclude must be the last operation.")
            if kind in ("box", "path", "polygon"):
                design.geometry(kind, **op)
            elif kind in ("connect", "connect_cells", "waveguide", "path_to_waveguide"):
                key = op.pop("id", None)
                if key is not None and (not key or key in design._instances):
                    raise ValueError("Instance ID empty or already used.")
                if kind == "connect_cells":
                    _library(PCELL_LIBRARY)
                    inst, detail = design.connect_cells(**op)
                    entry.update(detail)
                else:
                    inst = methods[kind](**op)
                if key:
                    design._instances[key] = inst
            else:
                detail = methods[kind](**op)
                if isinstance(detail, dict):
                    entry.update(detail)
            results.append(entry)
        except (KeyError, TypeError, ValueError, RuntimeError) as error:
            raise ValueError(f"Operation {index}: {kind}: {error}") from error
    ports = {key: [p.__dict__ for p in design.ports(key)] for key, inst in design._instances.items()
             if not gds and inst.size() <= 1000}
    folder = Path(os.environ["JNU_MCP_OUTPUT"])
    folder.mkdir(parents=True, exist_ok=True)
    # 只在指定目录中生成新版本，并发写入同名时继续尝试下一版。
    version = 1
    for path in folder.iterdir():
        base, _, number = path.stem.rpartition("_v")
        if (path.suffix.lower() == ".gds" and base.casefold() == output_name.casefold()
                and number.isdecimal()):
            version = max(version, int(number) + 1)
    while True:
        try:
            target = design.save_gds(folder / f"{output_name}_v{version}.gds")
            break
        except FileExistsError:
            version += 1
    return {"gds": str(target), "top": design.cell.name, "dbu": design.layout.dbu, "results": results,
            "instances": ports, "operation_count": len(operations), "drc_run": False}


if __name__ == "__main__":
    # KLayout 的加载日志与 MCP 标准输出隔离，结果仅通过本次请求的临时目录传回。
    directory = Path(os.environ["JNU_MCP_JOB"])
    try:
        job = json.loads((directory / "request.json").read_text(encoding="utf-8"))
        if job["tool"] in ("preview_layout", "measure_waveguide_length", "run_drc"):
            from _analysis import analyze
            result = analyze(directory, job["tool"], **job["args"])
        else:
            handler = {"list_components": _list_components, "get_component_info": _component_info,
                       "build_layout": _build_layout, "edit_layout": _build_layout,
                       "inspect_layout": _inspect, "compare_waveguide_lengths": _compare}[job["tool"]]
            result = handler(**job["args"])
        result.update(pdk_version=PDK_VERSION, technology=TECHNOLOGY_NAME, units="um")
        response = json.dumps(result, allow_nan=False)
    except Exception as exc:
        response = json.dumps({"error": str(exc) or type(exc).__name__})
    (directory / "response.json").write_text(response, encoding="utf-8")
