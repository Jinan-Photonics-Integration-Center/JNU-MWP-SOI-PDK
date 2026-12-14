# -*- coding: utf-8 -*-
# 时间: 2026-12

"""从系统 Python 启动实际的 STDIO 服务，验证端口、路由、输出隔离与版本。"""

import argparse
import asyncio
from pathlib import Path
import sys
import tempfile

import klayout.db as db
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def verify(session, folder):
    await session.initialize()
    assert {t.name for t in (await session.list_tools()).tools} == {
        "list_components", "get_component_info", "build_layout"}

    async def call(tool, expected_error=None, **args):
        result = await session.call_tool(tool, args)
        if expected_error is not None:
            assert result.isError and expected_error in result.content[0].text, result
            return
        assert not result.isError and result.structuredContent, result
        return result.structuredContent

    libs = (await call("list_components"))["libraries"]
    assert "Taper" in libs["JNULib_Pcell"] and "JNULib_1550" not in libs
    for band, count in (("1310", 4), ("1550", 3)):
        info = await call("get_component_info", name="PBS", library="JNULib_BlackBox_" + band)
        assert len(info["ports"]) == count
    await call("get_component_info", "Unknown JNU SOI library", name="PBS", library="JNULib_1550")

    straight = dict(op="place", library="JNULib_Pcell", name="Straight_Waveguide",
                    parameters={"width": 0.5, "length": 30})
    devices = [dict(straight, id="a", at=[0, 0]), dict(straight, id="b", at=[180, 60], rotation=180)]
    route = dict(op="connect", start=["a", "opt2"], end=["b", "opt2"], bend_type="Bezier")
    bad = devices + [dict(route, via=[[35, 0], [35, 60]])]
    await call("build_layout", "output_name", output_name="../escape", operations=devices)
    await call("build_layout", "Operation 3", output_name="demo", operations=bad)
    assert not list(folder.glob("*.gds"))

    # 模拟已有成果，验证连续出图不会覆盖旧版。
    first = folder / "demo_v1.gds"
    first.write_bytes(b"existing")
    operations = devices + [dict(route, via=[[80, 0], [80, 60]]),
                            dict(op="waveguide", points=[[180, 60], [200, 60]], width=0.5)]
    result = await call("build_layout", output_name="demo", top="MCP_TEST", operations=operations)
    end = next(port for port in result["instances"]["b"] if port["name"] == "opt2")
    assert end["xy_um"] == [150.0, 60.0] and end["direction_deg"] == 180
    assert first.read_bytes() == b"existing" and Path(result["gds"]) == folder / "demo_v2.gds"

    # 在没有注册器件库的进程读回实际存储的几何，排除 PCell 重算掩盖断口。
    layout = db.Layout()
    layout.read(result["gds"])
    top = layout.top_cell()
    instances = list(top.each_inst())
    assert top.name == "MCP_TEST" and len(instances) == 4
    assert sum(bool(inst.property(126)) for inst in instances) == 2
    si = db.Region(top.begin_shapes_rec(layout.layer(1, 0))).merged()
    assert si.count() == 1 and si.bbox() == db.Box(0, -250, 200000, 60250)


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--klayout", required=True)
    args = parser.parse_args()
    server = Path(__file__).resolve().parents[3] / "tools" / "soi_mcp" / "server.py"
    with tempfile.TemporaryDirectory(prefix="jnu-soi-check-") as folder:
        params = StdioServerParameters(command=sys.executable, args=[
            "-X", "utf8", str(server), "--klayout", args.klayout, "--output-dir", folder])
        async with stdio_client(params) as (reader, writer):
            async with ClientSession(reader, writer) as session:
                await verify(session, Path(folder))
    print("PASS: STDIO, public libraries, named ports, routing, errors, versioning, GDS reread")


if __name__ == "__main__":
    asyncio.run(main())
