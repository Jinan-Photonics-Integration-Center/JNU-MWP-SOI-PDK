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


class Waveguide(_Bend):
    op: Literal["waveguide"]
    points: list[Point] = Field(min_length=2)
    width: FiniteFloat = 0.5


class Connect(_Bend):
    op: Literal["connect"]
    start: Port
    end: Port
    via: list[Point] = Field(default_factory=list)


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

    def execute(tool, **args):
        if "gds" in args:
            source = (output_dir / args["gds"]).resolve()
            if source.suffix.lower() != ".gds" or not any(source.is_relative_to(r) for r in roots):
                raise ValueError("Expected a GDS in --output-dir or an allowed --input-dir.")
            if not source.is_file():
                raise ValueError(f"GDS not found: {source}")
            args["gds"] = str(source)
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
        output_name: Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,100}$")],
        operations: Annotated[list[Place | Waveguide | Connect], Field(min_length=1)],
        top: str = "TOP", dbu: Annotated[FiniteFloat, Field(gt=0)] = 0.001,
    ) -> dict[str, Any]:
        """Write a new versioned GDS in the configured folder. output_name is a base name without extension or version. Use µm and [x,y]. Place devices by library, name, unique id, at and CCW rotation. Connect equal-width [id,pin] pairs with explicit Manhattan via corners (excluding endpoints), or draw waveguide points. Euler uses euler_rmax/euler_rmin. No obstacle routing or DRC."""
        return execute("build_layout", output_name=output_name, top=top, dbu=dbu,
                       operations=[op.model_dump() for op in operations])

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
