# -*- coding: utf-8 -*-
# 时间: 2026-12

"""JNU SOI 本地 MCP 服务，只通过标准输入输出通信。"""

import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
from typing import Annotated, Any, Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat

WORKER = Path(__file__).with_name("_worker.py").resolve()
Point = Annotated[list[FiniteFloat], Field(min_length=2, max_length=2)]
Port = Annotated[list[str], Field(min_length=2, max_length=2)]
Parameters = dict[str, float | int | bool | str]
READ = ToolAnnotations(readOnlyHint=True, openWorldHint=False)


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


def create_server(klayout: Path, output_dir: Path, whiteboxes: bool = False):
    server = FastMCP("JNU SOI", log_level="WARNING")

    def execute(tool, **args):
        with tempfile.TemporaryDirectory(prefix="jnu-soi-mcp-") as folder:
            job = Path(folder)
            (job / "request.json").write_text(
                json.dumps({"tool": tool, "args": args}, allow_nan=False), encoding="utf-8")
            env = dict(os.environ, JNU_MCP_JOB=folder, JNU_MCP_OUTPUT=str(output_dir),
                       JNU_MCP_WHITEBOXES="1" if whiteboxes else "0")
            proc = subprocess.run(
                [str(klayout), "-b", "-r", str(WORKER)], env=env, cwd=job,
                stdin=subprocess.DEVNULL, capture_output=True, timeout=90,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            response = job / "response.json"
            if proc.returncode or not response.is_file():
                log = (proc.stderr or proc.stdout)[-800:].decode("utf-8", errors="replace")
                raise RuntimeError(f"KLayout failed ({proc.returncode}): {log}")
            result = json.loads(response.read_text(encoding="utf-8"))
            if "error" in result:
                raise ValueError(result["error"])
            return result

    @server.tool(annotations=READ)
    def list_components(library: str = "", query: str = "") -> dict[str, Any]:
        """List installed JNU SOI component names by registered library. Optional exact library and case-insensitive name substring. BlackBox devices are placeholders."""
        return execute("list_components", library=library, query=query)

    @server.tool(annotations=READ)
    def get_component_info(library: str, name: str, parameters: Parameters | None = None) -> dict[str, Any]:
        """Get editable PCell defaults and choices, local ports and bounding box [left,bottom,right,top] in µm. Pass optional PCell parameters to measure the actual variant."""
        return execute("get_component_info", library=library, name=name, parameters=parameters or {})

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False,
                                             idempotentHint=False, openWorldHint=False))
    def build_layout(
        output_name: Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,100}$")],
        operations: Annotated[list[Place | Waveguide | Connect], Field(min_length=1)],
        top: str = "TOP", dbu: Annotated[FiniteFloat, Field(gt=0)] = 0.001,
    ) -> dict[str, Any]:
        """Write a new versioned GDS in the configured folder. output_name is a base name without extension or version. Use µm and [x,y]. Place devices by library, name, unique id, at and CCW rotation. Connect equal-width [id,pin] pairs with explicit Manhattan via corners (excluding endpoints), or draw waveguide points. Euler uses euler_rmax/euler_rmin. No obstacle routing or DRC."""
        return execute("build_layout", output_name=output_name, top=top, dbu=dbu,
                       operations=[op.model_dump() for op in operations])

    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--klayout", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--whiteboxes", action="store_true", help="允许使用已授权安装的白盒库")
    options = parser.parse_args()
    if not options.klayout.is_file():
        parser.error("KLayout executable not found")
    create_server(options.klayout.resolve(), options.output_dir.resolve(),
                  options.whiteboxes).run(transport="stdio")
