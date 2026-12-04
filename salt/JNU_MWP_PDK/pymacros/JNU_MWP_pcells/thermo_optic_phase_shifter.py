# -*- coding: utf-8 -*-
# 创建者: Junyi Zhang
# 时间: 2026-12

"""两端带金属接触区的单臂热光移相器。"""

import pya

from JNU_MWP_tools.core.devrec import calculate_device_devrec_box
from JNU_MWP_tools.core.make_pin import make_pin


class ThermoOpticPhaseShifter(pya.PCellDeclarationHelper):
    dimensions = (
        ("heater_length", "Heater length", 100.0),
        ("heater_width", "Heater width", 3.0),
        ("contact_length", "M2 contact length", 15.0),
        ("contact_width", "M2 contact width", 10.0),
        ("wg_width", "Waveguide width", 0.5),
    )

    def __init__(self):
        super().__init__()
        for name, label, default in self.dimensions:
            self.param(name, self.TypeDouble, label, unit="um", default=default)

    def coerce_parameters_impl(self):
        dbu = self.layout.dbu if self.layout is not None else 0.001
        for name, _, _ in self.dimensions:
            setattr(self, name, max(dbu, getattr(self, name)))

    def produce_impl(self):
        dbu = self.layout.dbu
        heater_l, heater_w, contact_l, contact_w, wg_w = (
            max(1, round(getattr(self, name) / dbu)) for name, _, _ in self.dimensions
        )
        right = contact_l + heater_l
        end = right + contact_l
        si = self.layout.layer(1, 0)
        m1 = self.layout.layer(11, 0)
        m2 = self.layout.layer(12, 0)
        pins = self.layout.layer(1, 10)

        bottom = -(wg_w // 2)
        waveguide = pya.Box(0, bottom, end, bottom + wg_w)
        self.cell.shapes(si).insert(waveguide)
        bottom = -(heater_w // 2)
        heater = pya.Region(pya.Box(contact_l, bottom, right, bottom + heater_w))
        for start, stop in ((contact_l, 0), (right, end)):
            contact = pya.Path([pya.Point(start, 0), pya.Point(stop, 0)], contact_w)
            self.cell.shapes(m2).insert(contact)
            # 用同一条 Path 的实际轮廓生成下方 M1，包含奇数 DBU 宽度的舍入。
            heater.insert(contact.polygon())
        self.cell.shapes(m1).insert(heater.merged())
        make_pin(self.cell, "opt1", [0, 0], wg_w, pins, 180)
        make_pin(self.cell, "opt2", [end, 0], wg_w, pins, 0)
        devrec = calculate_device_devrec_box(waveguide + heater.bbox(), {"L", "R"}, 1.0 / dbu)
        self.cell.shapes(self.layout.layer(68, 0)).insert(devrec)
