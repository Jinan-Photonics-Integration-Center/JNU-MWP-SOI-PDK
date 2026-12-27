# -*- coding: utf-8 -*-
# 时间: 2026-12

"""JNU SOI 本地 MCP 服务，只通过标准输入输出通信。"""

import argparse
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Annotated, Any, Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import CallToolResult, ImageContent, TextContent, ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat

WORKER = Path(__file__).with_name("_worker.py").resolve()
Point = Annotated[list[FiniteFloat], Field(min_length=2, max_length=2)]
Port = Annotated[list[str], Field(min_length=2, max_length=2)]
Parameters = dict[str, float | int | bool | str]
READ = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=False,
                        idempotentHint=False, openWorldHint=False)
Box = Annotated[list[FiniteFloat], Field(min_length=4, max_length=4)]


class _Operation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Place(_Operation):
    op: Literal["place"]
    id: str
    library: str
    name: str
    at: Point = Field(default_factory=lambda: [0, 0])
    parameters: Parameters = Field(default_factory=dict)
    rotation: Literal[0, 90, 180, 270] = 0
    mirror: bool = False


class _Bend(_Operation):
    bend_type: Literal["Circular", "Bezier", "Euler"] = "Circular"
    radius: FiniteFloat = 20
    bezier: FiniteFloat = 0.35
    euler_rmax: FiniteFloat = 30
    euler_rmin: FiniteFloat = 10
    layer: str = "1/0"


class Composite(_Operation):
    """Composite widths in µm. Width on the input path is the straight width."""
    bend_width: FiniteFloat = Field(gt=0)
    taper_length: FiniteFloat = Field(default=20, ge=0)
    transition_length: FiniteFloat = Field(default=2, ge=0)
    start_width_role: Literal["straight", "bend"] = "straight"
    end_width_role: Literal["straight", "bend"] = "straight"


class Waveguide(_Bend):
    op: Literal["waveguide"]
    id: str | None = None
    composite: Composite | None = None
    points: list[Point] = Field(min_length=2)
    width: FiniteFloat = 0.5


class Connect(_Bend):
    op: Literal["connect"]
    id: str | None = None
    start: Port
    end: Port
    via: list[Point] = Field(default_factory=list)


class PathToWaveguide(_Bend):
    """Consume one Path. Optionally replace its centerline with new Manhattan points before conversion."""
    points: list[Point] | None = Field(default=None, min_length=2)
    op: Literal["path_to_waveguide"]
    path_id: str
    id: str | None = None
    width: FiniteFloat | None = None
    composite: Composite | None = None
    snap_to_pins: bool = False
    pin_layer: str = "1/10"


class Recover(_Operation):
    op: Literal["waveguide_to_path"]
    instance: str
    layer: str = "1/99"
    path_id: str


class ConnectCells(_Operation):
    """Nearest facing ports, optionally select exact pins. Collinear or S-bend."""
    op: Literal["connect_cells"]
    first: str
    second: str
    first_pin: str | None = None
    second_pin: str | None = None
    id: str | None = None


class Snap(_Operation):
    """Translate the whole group, aligning the nearest opposite pins."""
    op: Literal["snap"]
    moving: list[str] = Field(min_length=1)
    fixed: str
    fixed_pin: str | None = None
    moving_pin: str | None = None


class Array(_Operation):
    """Turn one placement into a regular array; offsets are in parent coordinates."""
    op: Literal["array"]
    instance: str
    columns: int = Field(ge=1, le=32767)
    rows: int = Field(ge=1, le=32767)
    column_step: Point
    row_step: Point


class Geometry(_Operation):
    """Box uses two opposite corners. Path requires width. Polygon closes automatically."""
    op: Literal["box", "polygon", "path"]
    layer: str
    points: list[Point] = Field(min_length=2, max_length=4000)
    width: FiniteFloat | None = None
    path_id: str | None = None


class Label(_Operation):
    op: Literal["text"]
    text: str
    at: Point
    layer: str = "10/0"
    size: FiniteFloat = Field(default=2, gt=0)


class NumberArray(_Operation):
    op: Literal["numerical_text_array"]
    values: list[int] = Field(min_length=1, max_length=1000)
    at: Point
    direction: Literal["horizontal", "vertical"] = "horizontal"
    layer: str = "1/0"
    spacing: FiniteFloat = Field(ge=0)
    magnification: FiniteFloat = Field(default=1, gt=0)


class Pins(_Operation):
    op: Literal["make_pins"]
    sides: list[Literal["L", "R", "T", "B"]] = Field(min_length=1, max_length=4)


class Blocks(_Operation):
    op: Literal["cell_block"]
    margin: FiniteFloat = Field(default=0, ge=0)
    scope: Literal["current", "children"] = "current"


class Exclude(_Operation):
    """Final operation only. Flatten selected cell to a standalone copy on specified layers."""
    op: Literal["layer_exclude"]
    keep: list[str] = Field(min_length=1)
    merge: bool = False
    paths_to_polygons: bool = False


class Replace(_Operation):
    """Layout-wide. Requires an authorized installation and --whiteboxes."""
    op: Literal["replace_blackboxes"]


class Transform(_Operation):
    """Mirror about X then rotate CCW around pivot (default instance origin), finally translate. Set copy_id to duplicate."""
    op: Literal["transform"]
    instance: str
    offset: Point = Field(default_factory=lambda: [0, 0])
    pivot: Point | None = None
    rotation: Literal[0, 90, 180, 270] = 0
    mirror: bool = False
    copy_id: str | None = None


class Pitch(_Operation):
    """Distribute independent instances in given order along one axis. Other coordinate unchanged. Does not reroute attached wires."""
    op: Literal["set_pitch"]
    instances: list[str] = Field(min_length=2)
    axis: Literal["x", "y"]
    pitch: FiniteFloat
    pin: str | None = None
    first: FiniteFloat | None = None


class ImportCell(_Operation):
    """Copy a named hierarchy from a permitted GDS. DBU must match. Reuse local cells with place_cell."""
    op: Literal["import_cell"]
    gds: str
    cell: str
    id: str
    at: Point = Field(default_factory=lambda: [0, 0])
    rotation: Literal[0, 90, 180, 270] = 0
    mirror: bool = False


class PlaceCell(_Operation):
    op: Literal["place_cell"]
    cell: str
    id: str
    at: Point
    rotation: Literal[0, 90, 180, 270] = 0
    mirror: bool = False


class Swap(_Operation):
    """Replace one placement with a library variant; preserve transform and require identical optical ports."""
    op: Literal["replace_instance"]
    instance: str
    library: str
    name: str
    parameters: Parameters = Field(default_factory=dict)


class Channel(_Operation):
    start: Port
    end: Port
    via: list[Point] = Field(default_factory=list)


class Bundle(_Bend):
    """Explicit port pairs. Empty via uses the menu straight/S-bend on Si. Waypoints select the specified bend settings."""
    op: Literal["route_bundle"]
    channels: list[Channel] = Field(min_length=1, max_length=512)


class Pads(_Operation):
    """M2 pads and centered M_Open windows. All dimensions and center pitches in µm."""
    op: Literal["pad_array"]
    first: Point
    axis: Literal["x", "y"]
    pitch: FiniteFloat
    count: int = Field(ge=1, le=1024)
    size: Point
    opening: Point


class Metal(_Operation):
    """Orthogonal Ti heater or Au interconnect path. Specified vertices, no obstacle routing."""
    op: Literal["metal_route"]
    layer: Literal["11/0", "12/0"]
    points: list[Point] = Field(min_length=2, max_length=4000)
    width: FiniteFloat = Field(gt=0)


Operation = Annotated[Place | Waveguide | Connect | ConnectCells | Geometry | Label | Array |
                      Snap | PathToWaveguide | Recover | NumberArray | Pins | Blocks |
                      Exclude | Replace | Transform | Pitch | ImportCell | PlaceCell |
                      Swap | Bundle | Pads | Metal, Field(discriminator="op")]
OutputName = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,100}$")]


def _publish(source, folder, stem):
    """保留历次预览和报告，即使多个客户端同时分析同一版图也不覆盖。"""
    folder.mkdir(parents=True, exist_ok=True)
    version = 1
    while True:
        dest = folder / f"{stem}_v{version}{source.suffix}"
        try:
            out = dest.open("xb")
        except FileExistsError:
            version += 1
            continue
        try:
            with out, source.open("rb") as src:
                shutil.copyfileobj(src, out)
            return str(dest)
        except Exception:
            dest.unlink(missing_ok=True)
            raise


def create_server(klayout: Path, output_dir: Path, whiteboxes: bool = False, input_dirs=()):
    server = FastMCP("JNU SOI", log_level="WARNING")
    output_dir = output_dir.resolve()
    roots = (output_dir, *(path.resolve() for path in input_dirs))

    def allowed_gds(name):
        source = (output_dir / name).resolve()
        if source.suffix.lower() != ".gds" or not any(source.is_relative_to(r) for r in roots):
            raise ValueError("Expected a GDS in --output-dir or an allowed --input-dir.")
        if not source.is_file():
            raise ValueError(f"GDS not found: {source}")
        return source

    def execute(tool, **args):
        if "gds" in args:
            source = allowed_gds(args["gds"])
            args["gds"] = str(source)
        for op in args.get("operations", []):
            if op["op"] == "import_cell":
                op["gds"] = str(allowed_gds(op["gds"]))
        with tempfile.TemporaryDirectory(prefix="jnu-soi-mcp-") as folder:
            job = Path(folder)
            (job / "request.json").write_text(
                json.dumps({"tool": tool, "args": args}, allow_nan=False), encoding="utf-8")
            env = dict(os.environ, JNU_MCP_JOB=folder, JNU_MCP_OUTPUT=str(output_dir),
                       JNU_MCP_WHITEBOXES="1" if whiteboxes else "0")
            proc = subprocess.run(
                [str(klayout), "-b", "-r", str(WORKER)], env=env, cwd=job,
                stdin=subprocess.DEVNULL, capture_output=True, timeout=300 if tool == "run_drc" else 90,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            response = job / "response.json"
            if proc.returncode or not response.is_file():
                log = (proc.stderr or proc.stdout)[-800:].decode("utf-8", errors="replace")
                raise RuntimeError(f"KLayout failed ({proc.returncode}): {log}")
            result = json.loads(response.read_text(encoding="utf-8"))
            if "error" in result:
                raise ValueError(result["error"])
            if tool == "preview_layout":
                result["png"] = _publish(job / "preview.png", output_dir, source.stem + "_preview")
            elif tool == "run_drc":
                result["report"] = _publish(job / "report.lyrdb", output_dir, source.stem + "_drc")
            return result

    @server.tool(annotations=READ)
    def list_components(library: str = "", query: str = "") -> dict[str, Any]:
        """List installed JNU SOI component names by registered library. Optional exact library and case-insensitive name substring. BlackBox devices are placeholders."""
        return execute("list_components", library=library, query=query)

    @server.tool(annotations=READ)
    def get_component_info(library: str, name: str, parameters: Parameters | None = None) -> dict[str, Any]:
        """Get editable PCell defaults and choices, local ports and bounding box [left,bottom,right,top] in µm. Pass optional PCell parameters to measure the actual variant."""
        return execute("get_component_info", library=library, name=name, parameters=parameters or {})

    @server.tool(annotations=WRITE)
    def build_layout(
        output_name: OutputName,
        operations: Annotated[list[Operation], Field(min_length=1)],
        top: str = "TOP", dbu: Annotated[FiniteFloat, Field(gt=0)] = 0.001,
    ) -> dict[str, Any]:
        """Write a new versioned GDS in the configured folder. output_name is a base name without extension or version. Use µm and [x,y]. Place devices by library, name, unique id, at and CCW rotation. Connect equal-width [id,pin] pairs with explicit Manhattan via corners (excluding endpoints), or draw waveguide points. Euler uses euler_rmax/euler_rmin. Use connect_cells for automatic straight/S-bend, snap for group alignment. Supports arrays, composite waveguides, primitives, pins, labels and cell blocks. Use set_pitch for gratings, route_bundle for channels, pad_array/metal_route for electrodes and import_cell for assembly. No obstacle routing or DRC."""
        return execute("build_layout", output_name=output_name, top=top, dbu=dbu,
                       operations=[op.model_dump() for op in operations])

    @server.tool(annotations=READ)
    def inspect_layout(gds: str, cell: str = "", offset: Annotated[int, Field(ge=0)] = 0,
                       limit: Annotated[int, Field(ge=1, le=500)] = 100,
                       pin_layer: str = "1/10") -> dict[str, Any]:
        """Inspect direct instances, transformed optical ports, paths, layer counts and bounds. iN/pN identifiers belong to this GDS and cell only; inspect again after saving. Array pins use [column,row] suffixes starting at 0."""
        return execute("inspect_layout", gds=gds, cell=cell, offset=offset, limit=limit, pin_layer=pin_layer)

    @server.tool(annotations=WRITE)
    def edit_layout(gds: str, output_name: OutputName,
                    operations: Annotated[list[Operation], Field(min_length=1)],
                    cell: str = "") -> dict[str, Any]:
        """Apply build_layout operations to a saved GDS cell definition (affects all its references), save as a new version. Use inspect_layout IDs. layer_exclude exports only the selected cell flattened, replace_blackboxes is layout-wide. No access to unsaved GUI state."""
        return execute("edit_layout", gds=gds, output_name=output_name, cell=cell,
                       operations=[op.model_dump() for op in operations])

    @server.tool(annotations=READ)
    def compare_waveguide_lengths(gds: str, group_a: Annotated[list[str], Field(min_length=1)],
                                  group_b: Annotated[list[str], Field(min_length=1)],
                                  cell: str = "") -> dict[str, Any]:
        """Compare two groups of direct instance IDs from inspect_layout, including their descendants, array copies, per-width lengths and known bends. Returns signed A-B and absolute difference (µm)."""
        return execute("compare_waveguide_lengths", gds=gds, cell=cell, group_a=group_a, group_b=group_b)

    @server.tool(annotations=WRITE)
    def preview_layout(
        gds: str, cell: str = "", box_um: Box | None = None, layers: list[str] | None = None,
        width: Annotated[int, Field(ge=256, le=2400)] = 1400,
        height: Annotated[int, Field(ge=192, le=1800)] = 800, inline: bool = True,
    ) -> CallToolResult:
        """Render saved GDS with KLayout. Pass build_layout's gds or a filename in the output directory. Optional cell, crop [left,bottom,right,top] in µm and layers e.g. ["1/0","1/10"]. Set inline=false to keep pixels local. Saves a PNG."""
        result = execute("preview_layout", gds=gds, cell=cell, box_um=box_um, layers=layers,
                         width=width, height=height)
        content = [TextContent(type="text", text=json.dumps(result, ensure_ascii=False))]
        if inline:
            data = base64.b64encode(Path(result["png"]).read_bytes()).decode("ascii")
            content.append(ImageContent(type="image", data=data, mimeType="image/png"))
        return CallToolResult(content=content, structuredContent=result)

    @server.tool(annotations=READ)
    def measure_waveguide_length(gds: str, cell: str = "",
                                 max_details: Annotated[int, Field(ge=0, le=500)] = 50) -> dict[str, Any]:
        """Sum recognized JNU waveguide centerlines recursively in a saved GDS or named cell. Includes straights, S-bends, bumps, 90° bends, simple spirals, arrays and magnification. Excludes tapers and unrecognized devices. Returns geometric lengths in µm by width."""
        return execute("measure_waveguide_length", gds=gds, cell=cell, max_details=max_details)

    @server.tool(annotations=WRITE)
    def run_drc(gds: str, cell: str = "",
                max_markers: Annotated[int, Field(ge=0, le=200)] = 20) -> dict[str, Any]:
        """Run the saved native KLayout JNU_MWP_DRC rules on the selected GDS cell and descendants. Returns full counts, bounded marker samples in µm and a complete .lyrdb report. Warnings count as markers."""
        return execute("run_drc", gds=gds, cell=cell, max_markers=max_markers)

    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--klayout", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--input-dir", type=Path, action="append", default=[],
                        help="允许分析的额外 GDS 目录，可重复指定")
    parser.add_argument("--whiteboxes", action="store_true", help="允许使用已授权安装的白盒库")
    options = parser.parse_args()
    if not options.klayout.is_file():
        parser.error("KLayout executable not found")
    create_server(options.klayout.resolve(), options.output_dir.resolve(),
                  options.whiteboxes, options.input_dir).run(transport="stdio")
