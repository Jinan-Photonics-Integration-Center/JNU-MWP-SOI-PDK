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
        "preview_layout", "measure_waveguide_length", "run_drc",
        "inspect_layout", "edit_layout", "compare_waveguide_lengths"}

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


    async def build(name, ops):
        return await call("build_layout", output_name=name, operations=ops)

    def straight(key, x, y):
        return dict(op="place", id=key, library="JNULib_Pcell", name="Straight_Waveguide", at=[x, y])

    multi = await build("multi", [
        straight("a", 0, 0), straight("b", 150, 0),
        dict(op="transform", instance="a", copy_id="c", offset=[0, 10]),
        dict(op="transform", instance="b", copy_id="d", offset=[0, 12]),
        dict(op="set_pitch", instances=["a", "c"], axis="y", pitch=127, pin="opt1"),
        dict(op="set_pitch", instances=["b", "d"], axis="y", pitch=127),
        dict(op="replace_instance", instance="b", library="JNULib_Pcell", name="Straight_Waveguide"),
        dict(op="route_bundle", channels=[dict(start=[a, "opt2"], end=[b, "opt1"])
                                          for a, b in [("a", "b"), ("c", "d")]]),
        dict(op="pad_array", first=[0, 250], size=[70, 70], opening=[60, 60],
             pitch=100, count=2, axis="x"),
        dict(op="metal_route", layer="12/0", width=12, points=[[0, 250], [0, 305], [50, 305]]),
        # Extend both external ports on each channel to the die edge.
        *[dict(op="path", layer="1/0", width=0.5, points=[[x, y], [end, y]])
          for y in (0, 127) for x, end in ((0, -10), (200, 210))]])
    assert multi["results"][4]["positions_um"] == [0, 127]
    assert multi["results"][7]["routes"] == ["Waveguide", "Waveguide"]
    assert multi["results"][8]["centers_um"] == [[0, 250], [100, 250]]
    checked = await call("run_drc", gds=multi["gds"])
    assert checked["marker_count"] == 0, checked
    assembly = await build("assembly", [
        dict(op="import_cell", gds=multi["gds"], cell="TOP", id="left"),
        dict(op="place_cell", cell="TOP$1", id="right", at=[1000, 0], rotation=90, mirror=True)])
    placed = await call("inspect_layout", gds=assembly["gds"])
    assert placed["instance_count"] == 2
    await call("build_layout", "allowed", output_name="bad",
               operations=[dict(op="import_cell", gds="../outside.gds", cell="TOP", id="outside")])

    # Material 127 um pitch on the actual TE grating ports, not just instance origins.
    gc = await build("fiber", [
        dict(op="place", id="g0", library="JNULib_BlackBox_1550",
             name="TE_grating_coupler_70nm-etch"),
        dict(op="transform", instance="g0", copy_id="g1", rotation=180),
        dict(op="set_pitch", instances=["g0", "g1"], first=0, pitch=127, axis="y", pin="opt1")])
    assert [gc["instances"][i][0]["xy_um"][1] for i in ("g0", "g1")] == [0, 127]

    routed = await build("two", [straight("a", 0, 0), straight("b", 150, 20),
                                 dict(op="connect_cells", first="a", second="b")])
    assert routed["results"][-1]["kind"] == "S_Bend"
    listed = await call("inspect_layout", gds=routed["gds"])
    assert listed["instance_count"] == 3
    diff = await call("compare_waveguide_lengths", gds=routed["gds"],
                      group_a=["i0", "i1"], group_b=["i2"])
    assert diff["group_a"]["copies"] == 2 and diff["group_b"]["copies"] == 1
    assert diff["absolute_difference_um"] == abs(diff["difference_um"])
    aligned = await build("snap", [straight("a", 0, 0), straight("b", 130, 3),
                                   dict(op="array", instance="b", columns=1, rows=3,
                                        column_step=[0, 0], row_step=[0, 20]),
                                   dict(op="snap", moving=["b"], fixed="a")])
    assert len(aligned["instances"]["b"]) == 6
    assert aligned["results"][-1]["translation_um"] == [-80, -3]
    guide = await build("path", [dict(op="path", path_id="raw", layer="1/99", width=2,
                                       points=[[0, 0], [160, 0], [160, 160]]),
                                  dict(op="path_to_waveguide", path_id="raw", composite={"bend_width": 0.5})])
    original = Path(guide["gds"]).read_bytes()
    measured = await call("measure_waveguide_length", gds=guide["gds"])
    assert len(measured["by_width"]) == 2 and measured["known_bends"] == 1
    restored = await call("edit_layout", gds=guide["gds"], output_name="restored",
                          operations=[dict(op="waveguide_to_path", instance="i0", path_id="p")])
    assert Path(guide["gds"]).read_bytes() == original
    result = await call("inspect_layout", gds=restored["gds"])
    assert result["items"][0]["points_um"] == [[0, 0], [160, 0], [160, 160]]
    reroute = await call("edit_layout", gds=restored["gds"], output_name="redrawn",
                         operations=[dict(op="path_to_waveguide", path_id="p0", width=0.5,
                                          points=[[0, 0], [120, 0], [120, 160], [160, 160]])])
    changed = await call("measure_waveguide_length", gds=reroute["gds"])
    assert changed["known_bends"] == 2
    artwork = await build("art", [
        dict(op="box", layer="1/0", points=[[0, 0], [12, 0.5]]),
        dict(op="make_pins", sides=["L", "R"]),
        dict(op="polygon", layer="12/0", points=[[0, 2], [2, 2], [2, 4]]),
        dict(op="text", text="label", at=[0, 10]),
        dict(op="numerical_text_array", values=[1, 2, 3], at=[0, 15], spacing=10),
        dict(op="path", width=0.5, layer="1/0", points=[[0, 30], [20, 30]]),
        dict(op="cell_block", margin=1)])
    assert artwork["results"][1]["pins"] == 2 and artwork["results"][-1]["blocks"]
    flat = await call("edit_layout", gds=artwork["gds"], output_name="flat",
                      operations=[dict(op="layer_exclude", keep=["1/0", "202/*"], merge=True, paths_to_polygons=True)])
    assert flat["results"][0]["converted_si_paths"] >= 1
    data = await call("inspect_layout", gds=flat["gds"])
    assert data["instance_count"] == 0 and set(data["direct_shapes"]) == {"1/0", "202/0"}
    await call("edit_layout", "--whiteboxes", gds=guide["gds"], output_name="private",
               operations=[dict(op="replace_blackboxes")])
    assert not list(folder.glob("private*.gds"))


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
    print("PASS: STDIO, libraries, routing, GDS, PNG, arrays, editing, pitch, assembly, metal, waveguide recovery, native DRC")


if __name__ == "__main__":
    asyncio.run(main())
