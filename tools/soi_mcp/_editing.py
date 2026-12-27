"""File-based equivalents of layout menu actions. No GUI selection or active view."""
import os
import re
from types import SimpleNamespace

import pya

from JNU_MWP_tools.actions import path_to_waveguide as wg
from JNU_MWP_tools.core.component_libraries import BLACK, WHITE


def layer_info(key):
    if not re.fullmatch(r"[0-9]{1,5}/[0-9]{1,5}", key):
        raise ValueError("Use layer/datatype, for example 1/0.")
    layer, datatype = map(int, key.split("/"))
    if max(layer, datatype) > 65535:
        raise ValueError("Layer or datatype out of range.")
    return pya.LayerInfo(layer, datatype)


def bounds(box):
    return None if box.empty() else [box.left, box.bottom, box.right, box.top]


def read_cell(gds, cell):
    layout = pya.Layout()
    layout.read(gds)
    tops = [c.name for c in layout.top_cells()]
    if not cell and len(tops) != 1:
        raise ValueError(f"Specify cell. Top cells: {tops[:30]}")
    target = layout.cell(cell or tops[0])
    if target is None or target.is_empty():
        raise ValueError(f"Missing or empty cell: {cell}")
    return layout, target


def capacity(path, params, dbu):
    # Same endpoint taper reservations as the interactive converter.
    radius = params["effective_radius"]
    if params["mode"] != wg.TAB_COMPOSITE:
        return wg._analyze_path_capacity(path, radius, 0, dbu)
    taper = params["taper_length"]
    reserve = (taper + 2 * params["transition_length"]
               if abs(params["straight_width"] - params["bend_width"]) > dbu else 0)
    a = params["start_width_role"] == "bend"
    b = params["end_width_role"] == "bend"
    return wg._analyze_path_capacity(path, radius, reserve, dbu, 1,
                                     taper if reserve and a and not b else 0,
                                     taper if reserve and b and not a else 0,
                                     0 if a else reserve, 0 if b else reserve)


class Editing:
    def load(self, gds, cell):
        self.layout, self.cell = read_cell(gds, cell)
        self._instances = {f"i{i}": inst for i, inst in enumerate(self.cell.each_inst())}
        self._paths = {}
        for li in sorted(self.layout.layer_indices()):
            for shape in self.cell.shapes(li).each(pya.Shapes.SPaths):
                self._paths[f"p{len(self._paths)}"] = (li, shape)

    def inspect(self, offset, limit, pin_layer):
        result = []
        for key in (list(self._instances) + list(self._paths))[offset:offset + limit]:
            if key in self._instances:
                inst = self._instances[key]
                array = inst.is_regular_array()
                result.append(dict(id=key, cell=inst.cell.name, transform=inst.dcplx_trans.to_s(),
                                   bbox_um=bounds(inst.dbbox()), copies=inst.size(),
                                   array_steps_um=[[v.x, v.y] for v in (inst.da, inst.db)] if array else [],
                                   array_shape=[inst.na, inst.nb] if array else [],
                                   ports=[p.__dict__ for p in self.ports(key, pin_layer)]
                                   if inst.size() <= 1000 else [], ports_omitted=inst.size() > 1000))
            else:
                li, shape = self._paths[key]
                path = shape.dpath
                result.append(dict(id=key, layer=self.layout.get_info(li).to_s(), width_um=path.width,
                                   points_um=[[p.x, p.y] for p in path.each_point()]))
        return dict(cell=self.cell.name, dbu=self.layout.dbu, bbox_um=bounds(self.cell.dbbox()),
                    direct_shapes={self.layout.get_info(i).to_s(): self.cell.shapes(i).size()
                                   for i in self.layout.layer_indices() if not self.cell.shapes(i).is_empty()},
                    instance_count=len(self._instances), path_count=len(self._paths), items=result)

    def _pins(self, key, name):
        ports = [self._port([key, name])] if name else self.ports(key)
        return [SimpleNamespace(center=self._point(p.xy_um), rotation=p.direction_deg, name=p.name,
                                width=round(p.width_um / self.layout.dbu), instance=key) for p in ports]

    def connect_cells(self, first, second, first_pin, second_pin):
        from JNU_MWP_tools.actions import cell_connect_by_waveguide as connect
        from JNU_MWP_tools.actions.sbend_connect import _choose_sbend_pin_pair
        if first == second:
            raise ValueError("Choose two different instances.")
        pair = _choose_sbend_pin_pair(self._pins(first, first_pin), self._pins(second, second_pin))
        if not pair:
            raise ValueError("No facing ports with positive axial separation.")
        if pair[0].width != pair[1].width:
            raise ValueError("Port widths differ; insert a Taper before connecting.")
        plan = connect._prepare_connection(self.layout, *pair)
        inst = connect._insert_prepared_connection(self.cell, plan)
        if inst.cell.is_empty():
            raise ValueError("Connection produced no geometry.")
        return inst, dict(kind=plan["kind"], ports=[[p.instance, p.name] for p in pair[:2]])

    def snap(self, moving, fixed, fixed_pin, moving_pin):
        from JNU_MWP_tools.actions.snap_components import choose_snap_pin_pair, snap_translation
        if fixed in moving or len(set(moving)) != len(moving):
            raise ValueError("The fixed instance and the moving IDs must be distinct.")
        a = [SimpleNamespace(pins=self._pins(fixed, fixed_pin))]
        b = [SimpleNamespace(pins=self._pins(k, moving_pin)) for k in moving]
        pair = choose_snap_pin_pair(a, b)
        if not pair:
            raise ValueError("No opposing pins for snap.")
        delta = snap_translation(pair)
        for key in moving:
            self._instances[key].transform(pya.Trans(delta))
        return {"translation_um": [delta.x * self.layout.dbu, delta.y * self.layout.dbu]}

    def array(self, instance, columns, rows, column_step, row_step):
        inst = self._instances[instance]
        if inst.is_regular_array() or columns * rows <= 1:
            raise ValueError("Choose a single placement and at least two elements.")
        a, b = [self._point(step) - pya.Point(0, 0) for step in (column_step, row_step)]
        if (columns > 1 and not a.abs()) or (rows > 1 and not b.abs()) or (
                min(columns, rows) > 1 and a.x * b.y == b.x * a.y):
            raise ValueError("Invalid array basis.")
        inst.cell_inst = pya.CellInstArray(inst.cell_index, inst.cplx_trans, a, b, columns, rows)
        return {"copies": columns * rows}

    def _remember_path(self, key, li, path):
        if key is not None and (not key or key in self._paths):
            raise ValueError("Duplicate or empty path ID.")
        shape = self.cell.shapes(li).insert(path)
        if key is not None:
            self._paths[key] = li, shape

    def geometry(self, kind, layer, points, width, path_id):
        li = self.layout.layer(layer_info(layer))
        pts = [self._point(p) for p in points]
        if kind == "path":
            if width is None or width < self.layout.dbu or any(a == b for a, b in zip(pts, pts[1:])):
                raise ValueError("Path needs a positive width and distinct consecutive points.")
            self._remember_path(path_id, li, pya.Path(pts, round(width / self.layout.dbu)))
            return
        if width is not None or path_id is not None or (kind == "box" and len(pts) != 2):
            raise ValueError("Only paths accept width/path_id. Boxes need two corners.")
        shape = pya.Box(*pts) if kind == "box" else pya.Polygon(pts)
        if not shape.area():
            raise ValueError("Zero-area primitive.")
        self.cell.shapes(li).insert(shape)

    def text(self, text, at, size, layer):
        if not text.strip():
            raise ValueError("Empty text.")
        obj = pya.Text(text, pya.Trans(self._point(at) - pya.Point(0, 0)))
        obj.size = max(1, round(size / self.layout.dbu))
        self.cell.shapes(self.layout.layer(layer_info(layer))).insert(obj)

    def numerical_text_array(self, at, values, direction, layer, spacing, magnification):
        from JNU_MWP_tools.actions.numerical_text_array import create_numerical_text_array_cell
        child = create_numerical_text_array_cell(self.layout, values, direction, layer_info(layer),
                                                 spacing, magnification)
        pos = self._point(at)
        self.cell.insert(pya.CellInstArray(child.cell_index(), pya.Trans(pos.x, pos.y)))
        return {"cell": child.name, "count": len(values)}

    def make_pins(self, sides):
        from JNU_MWP_tools.actions.make_pins_for_cell import make_pins_for_cell_impl
        count = make_pins_for_cell_impl(self.cell, sides)
        if not count:
            raise ValueError("No boundary ports generated.")
        return {"pins": count}

    def cell_block(self, scope, margin):
        from JNU_MWP_tools.actions.cell_blocks import plan_cell_blocks, apply_cell_blocks
        cells = [self.cell] if scope == "current" else [i.cell for i in self.cell.each_inst()]
        plan = plan_cell_blocks(self.layout, cells, margin)
        return {"blocks": apply_cell_blocks(self.layout, plan), "skipped": plan["skipped"]}

    def layer_exclude(self, keep, merge, paths_to_polygons):
        from JNU_MWP_tools.actions import layer_exclude as exclude
        specs = []
        for key in keep:
            info = layer_info(key.replace("/*", "/0") if key.endswith("/*") else key)
            datatype = None if key.endswith("/*") else info.datatype
            tag = "LayerSi" if info.layer == 1 and datatype in (None, 0) else key
            specs.append((tag, info.layer, datatype, ""))
        export = pya.Layout()
        export.dbu = self.layout.dbu
        target = export.create_cell(self.cell.name)
        target.copy_tree(self.cell)
        export.flatten(target.cell_index(), -1, True)
        deleted = exclude._delete_unselected_layers(export, specs)
        converted = exclude._convert_si_paths_to_polygons(export, target, specs, paths_to_polygons)
        if merge:
            exclude._merge_selected_layers(export, target, specs)
        if target.is_empty():
            raise ValueError("No geometry on requested output layers.")
        self.layout, self.cell = export, target
        self._instances.clear()
        self._paths.clear()
        return {"deleted_layers": deleted, "converted_si_paths": converted, "flattened": True}

    def path_to_waveguide(self, path_id, width, snap_to_pins, pin_layer, points=None, **opts):
        li, shape = self._paths[path_id]
        path = shape.path
        if points:
            path = pya.Path([self._point(pt) for pt in points], path.width)
        info = self.layout.get_info(li)
        if (info.layer, info.datatype) in ((1, 10), (1, 11)) or info == layer_info(pin_layer):
            raise ValueError("Do not convert a PinRec path.")
        if snap_to_pins:
            pins = wg._find_pins_in_cell(self.cell, self.layout, layer_info(pin_layer))
            wg._snap_path_to_pins(path, pins, self.layout.dbu)
        result = self.waveguide([[p.x * self.layout.dbu, p.y * self.layout.dbu] for p in path.each_point()],
                                width=path.width * self.layout.dbu if width is None else width, **opts)
        shape.delete()
        del self._paths[path_id]
        return result

    def waveguide_to_path(self, instance, layer, path_id):
        from JNU_MWP_tools.actions import waveguide_to_path as recover
        inst = self._instances[instance]
        if inst.is_regular_array() or not recover._is_waveguide_cell(inst.cell):
            raise ValueError("Choose one recoverable Waveguide or Composite_Waveguide.")
        path = recover._path_from_waveguide_cell(inst.cell, self.layout, inst)
        if path is None:
            raise ValueError("No recoverable Manhattan path.")
        path = path.transformed(inst.cplx_trans)
        if not recover._path_is_manhattan(path):
            raise ValueError("Transformed guide is not Manhattan.")
        self._remember_path(path_id, self.layout.layer(layer_info(layer)), path)
        child = inst.cell_index
        inst.delete()
        del self._instances[instance]
        recover._cleanup_unreferenced_waveguide_cells(self.layout, [child])
        return {"path_id": path_id}

    def replace_blackboxes(self):
        from JNU_MWP_tools.actions.replace_blackboxes import replace_in_layout
        if os.environ.get("JNU_MCP_WHITEBOXES") != "1":
            raise ValueError("Requires --whiteboxes and the installed authorized whitebox library.")
        for lib in (*BLACK.values(), *WHITE.values()):
            self.ensure_library(lib, optional=True)
        count = replace_in_layout(self.layout)
        marker = self.layout.find_layer(998, 0)
        remaining = [] if marker is None else [c.name for c in self.layout.each_cell()
                                               if not c.shapes(marker).is_empty()]
        return {"replaced_definitions": count, "remaining_blackbox_cells": remaining}

    def _new_id(self, key):
        if not key or key in self._instances:
            raise ValueError(f"Duplicate or empty ID: {key!r}")

    def transform(self, instance, offset, pivot, rotation, mirror, copy_id):
        inst = self._instances[instance]
        if copy_id is not None:
            self._new_id(copy_id)
            props = inst.prop_id
            inst = self.cell.insert(inst.cell_inst, props)
            self._instances[copy_id] = inst
        origin = pya.Point(0, 0)
        center = inst.cplx_trans.disp if pivot is None else self._point(pivot) - origin
        move = self._point(offset) - origin
        trans = pya.Trans(rotation // 90, mirror, center + move) * pya.Trans(-center)
        inst.transform(trans)
        return {"id": copy_id or instance, "bbox_um": bounds(inst.dbbox())}

    def set_pitch(self, instances, axis, pitch, pin, first):
        if len(set(instances)) != len(instances):
            raise ValueError("Select distinct instances in placement order.")
        dbu = self.layout.dbu
        step = round(pitch / dbu)
        if not step:
            raise ValueError("Pitch must span at least one DBU.")
        start = None if first is None else round(first / dbu)
        coords = []
        for i, key in enumerate(instances):
            inst = self._instances[key]
            if inst.is_regular_array():
                raise ValueError("Select independent placements for set_pitch.")
            anchor = self._point(self._port([key, pin]).xy_um) if pin else inst.cplx_trans.disp
            current = getattr(anchor, axis)
            if start is None:
                start = current
            target = start + step * i
            delta = target - current
            inst.transform(pya.Trans(delta, 0) if axis == "x" else pya.Trans(0, delta))
            coords.append(target * dbu)
        return {"axis": axis, "positions_um": coords, "wires_moved": False}

    def place_cell(self, cell, id, at, rotation, mirror):
        self._new_id(id)
        child = self.layout.cell(cell)
        if child is None or child.is_empty():
            raise ValueError("Missing or empty cell: " + cell)
        if child == self.cell or self.cell.cell_index() in child.called_cells():
            raise ValueError("Recursive cell placement.")
        point = self._point(at)
        trans = pya.Trans(rotation // 90, mirror, point.x, point.y)
        self._instances[id] = self.cell.insert(pya.CellInstArray(child.cell_index(), trans))
        return {"cell": child.name, "id": id}

    def import_cell(self, gds, cell, **placement):
        source, original = read_cell(gds, cell)
        if abs(self.layout.dbu - source.dbu) > 1e-12:
            raise ValueError("DBU mismatch. Align the source and target grids before assembly.")
        clone = self.layout.create_cell(self.layout.unique_cell_name(original.name))
        clone.copy_tree(original)
        if clone.bbox() != original.bbox():
            raise ValueError("Copied hierarchy has a different bounding box.")
        return self.place_cell(clone.name, **placement)

    def replace_instance(self, instance, library, name, parameters):
        inst = self._instances[instance]
        if inst.is_regular_array():
            raise ValueError("Select one non-array placement.")
        trial = self.layout.unique_cell_name("__variant__")
        while trial in self._instances:
            trial += "_"
        old = inst.cell
        pins = self.ports(instance)
        replacement = self.place(trial, name, library=library, parameters=parameters)
        replacement.cplx_trans = inst.cplx_trans
        if not pins or pins != self.ports(trial):
            raise ValueError("Replacement needs identical named optical ports, widths and directions.")
        inst.cell_index = replacement.cell_index
        replacement.delete()
        del self._instances[trial]
        if old != inst.cell and old.is_top():
            self.layout.prune_cell(old.cell_index(), -1)
        return {"id": instance, "cell": inst.cell.name}

    def route_bundle(self, channels, **options):
        seen = set()
        routes = []
        for i, channel in enumerate(channels, 1):
            first, last = channel["start"], channel["end"]
            for port in (first, last):
                if tuple(port) in seen:
                    raise ValueError(f"Channel {i}: repeated port {port}")
                seen.add(tuple(port))
            if channel["via"] or options["layer"] != "1/0":
                self.connect(**channel, **options)
                routes.append("Waveguide")
            else:
                self.ensure_library("JNULib_Pcell")
                _, detail = self.connect_cells(first[0], last[0], first[1], last[1])
                routes.append(detail["kind"])
        return {"routes": routes}

    def pad_array(self, first, axis, pitch, count, size, opening):
        dbu = self.layout.dbu
        dims = [round(s / dbu) for s in size]
        holes = [round(s / dbu) for s in opening]
        if min(dims) * dbu < 10 or any(h <= 0 or h >= s for h, s in zip(holes, dims)):
            raise ValueError("M2 pad must be >=10 um with a smaller positive opening.")
        step = round(pitch / dbu)
        if count > 1 and (abs(step) - dims[0 if axis == "x" else 1]) * dbu < 8:
            raise ValueError("M2 pad gap must be at least 8 um.")
        centers = []
        for i in range(count):
            origin = self._point(first) + pya.Vector(i * step if axis == "x" else 0,
                                                     i * step if axis == "y" else 0)
            centers.append([origin.x * dbu, origin.y * dbu])
            for layer, (w, h) in [(12, dims), (13, holes)]:
                x, y = origin.x - w // 2, origin.y - h // 2
                self.cell.shapes(self.layout.layer(layer, 0)).insert(pya.Box(x, y, x + w, y + h))
        return {"centers_um": centers}

    def metal_route(self, layer, points, width):
        minimum = 1 if layer == "11/0" else 10
        if min(width, round(width / self.layout.dbu) * self.layout.dbu) < minimum:
            raise ValueError(f"Minimum width on {layer} is {minimum} um.")
        pts = [self._point(p) for p in points]
        if any(a.x != b.x and a.y != b.y for a, b in zip(pts, pts[1:])):
            raise ValueError("Metal route requires orthogonal segments.")
        self.geometry("path", layer, points, width, None)
