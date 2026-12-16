# -*- coding: utf-8 -*-
# 时间: 2026-12

"""从系统 Python 启动实际的 STDIO 服务，验证端口、路由、输出隔离与版本。"""

import argparse
import asyncio
import base64
import math
from pathlib import Path
import sys
import tempfile

import klayout.db as db
import klayout.rdb as rdb
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def verify(session, folder):
    await session.initialize()
    assert {t.name for t in (await session.list_tools()).tools} == {
        "list_components", "get_component_info", "build_layout",
        "preview_layout", "measure_waveguide_length", "run_drc"}

    async def call(tool, expected_error=None, **args):
        result = await session.call_tool(tool, args)
        if expected_error is not None:
            assert result.isError and expected_error in result.content[0].text, result
            return
        assert not result.isError and result.structuredContent, result
        return result.structuredContent

    libs = (await call("list_components"))["libraries"]
    assert "Taper" in libs["JNULib_Pcell"] and "JNULib_1550" not in libs
    for name, bbox in (("Edge_coupler_maker", [-40, -75, 40, 75]), ("Dicing_maker", [-300, -150, 300, 150])):
        assert name in libs["JNULib_Pcell"]
        info = await call("get_component_info", name=name, library="JNULib_Pcell")
        assert info["bbox_um"] == bbox and not info["parameters"] and not info["ports"]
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

    # 同时验证真实传输的图像和局部视野。限制访问配置目录以外的文件。
    await call("preview_layout", "--input-dir", gds="../escape.gds")
    preview = await session.call_tool("preview_layout", {
        "gds": result["gds"], "box_um": [0, -2, 30, 2], "layers": ["1/0"], "width": 640, "height": 240})
    assert not preview.isError, preview
    metadata = preview.structuredContent
    pixels = base64.b64decode(preview.content[1].data)
    assert pixels.startswith(b"\x89PNG") and pixels == Path(metadata["png"]).read_bytes()
    assert list(metadata["layer_colors"]) == ["1/0"] and metadata["box_um"] == [0, -5.625, 30, 5.625]
    assert int.from_bytes(pixels[16:20], "big") == 640 and int.from_bytes(pixels[20:24], "big") == 240

    # 两个直波导、Bezier 连线和尾段，按实际圆滑后的标注计长。
    measured = await call("measure_waveguide_length", gds="demo_v2.gds")
    assert measured["copies"] == 4 and math.isclose(measured["total_length_um"], 244.612)
    assert measured["by_width"] == [{"width_um": 0.5, "length_um": measured["total_length_um"]}]
    wrapper = layout.create_cell("ARRAY")
    wrapper.insert(db.CellInstArray(top.cell_index(), db.ICplxTrans(2, 90, True, 0, 0),
                                    db.Vector(600000, 0), db.Vector(0, 600000), 2, 3))
    layout.write(str(folder / "array.gds"))
    array = await call("measure_waveguide_length", gds="array.gds", max_details=1)
    assert array["copies"] == 24 and array["details_truncated"]
    assert array["by_width"][0]["width_um"] == 1.0
    assert math.isclose(array["total_length_um"], measured["total_length_um"] * 12)

    # S 弯长于水平投影，Bump 长度为端口间距加实际增量，普通螺旋读取生成后的实际长度。
    sections = [("S_Bend", dict(length=100, height=10, width=0.5, bend_type="Bezier")),
                ("Waveguide_Bump", dict(delta_length=0.2, radius=20)),
                ("Bend_90deg", dict(radius=20, bend_type="Circular")),
                ("Paperclip_Spiral", dict(length=100, loops=2)),
                ("Archimedean_Spiral", dict(length=1000))]
    built = await call("build_layout", output_name="sections", operations=[
        dict(op="place", library="JNULib_Pcell", id=name, name=name, parameters=params, at=[0, i*500])
        for i, (name, params) in enumerate(sections)])
    bends = await call("measure_waveguide_length", gds=built["gds"])
    values = {d["kind"]: d["length_um"] for d in bends["details"]}
    assert values["s_bend"] > 100 and values["bend90"] == 31.416
    assert values["paperclip"] > 100 and values["archimedean"] >= 1000
    pins = built["instances"]["Waveguide_Bump"]
    assert abs(values["bump"] - abs(pins[1]["xy_um"][0] - pins[0]["xy_um"][0]) - 0.2) < 0.003

    # 两个独立顶层，明确所选 cell 的检查范围。两次实际执行违规样例，防止空报告假通过。
    fixture = db.Layout()
    fixture.dbu = 0.001
    silicon = fixture.layer(1, 0)
    fixture.create_cell("CLEAN").shapes(silicon).insert(db.Box(0, 0, 10000, 500))
    bad = fixture.create_cell("BAD")
    for y in [0, 2000]:
        bad.shapes(silicon).insert(db.Box(0, y, 1000, y + 40))
    fixture.create_cell("Paperclip_Spiral_with_Composite_Waveguide").shapes(silicon).insert(
        db.Box(0, 0, 10000, 500))
    fixture.write(str(folder / "rules.gds"))
    await call("run_drc", "Specify cell", gds="rules.gds")
    await call("measure_waveguide_length", "composite_spiral", gds="rules.gds",
               cell="Paperclip_Spiral_with_Composite_Waveguide")
    await call("measure_waveguide_length", "No recognized", gds="rules.gds", cell="CLEAN")
    reports = set()
    for _ in range(2):
        check = await call("run_drc", gds="rules.gds", cell="BAD", max_markers=1)
        assert not check["passed"] and check["by_rule"]["硅宽度违规"] == 2
        assert check["markers_truncated"] and len(check["markers"]) == 1
        assert check["markers"][0]["bbox_um"][2] == 1.0
        saved = rdb.ReportDatabase()
        saved.load(check["report"])
        assert saved.num_items() == check["marker_count"] == 2 and saved.top_cell_name == "BAD"
        reports.add(check["report"])
    assert len(reports) == 2
    clean = await call("run_drc", gds="rules.gds", cell="CLEAN")
    assert clean["passed"] and clean["marker_count"] == 0 and Path(clean["report"]).is_file()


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
    print("PASS: STDIO, libraries, routing, GDS, PNG, scaled arrays, native DRC twice and clean cell")


if __name__ == "__main__":
    asyncio.run(main())
