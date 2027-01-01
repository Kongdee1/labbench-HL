"""QP1：闭管 qPCR 工单。对照属于工单本身，缺了就拒绝，不靠人记得加。"""

from dataclasses import dataclass, field

from .contract import Refused

LETTERS = "ABCDEFGH"


def grid_of(well):
    row, column = well[0], well[1:]
    if row not in LETTERS or not column.isdigit():
        raise Refused(f"well:{well}")
    return LETTERS.index(row), int(column) - 1


@dataclass(frozen=True)
class Order:
    order: str
    target: str
    samples: tuple
    amount_ul: float = 18.0
    template_ul: float = 2.0
    tolerance_ul: float = 1.0
    layout: dict = field(default_factory=dict)
    controls: dict = field(
        default_factory=lambda: {
            "NTC": "A12",
            "STD1": "B12",
            "STD2": "C12",
            "STD3": "D12",
        }
    )
    plate: str = "plate-qp1"
    rows: int = 8
    columns: int = 12
    unit: str = "µL"
    revision: int = 1
    approved: bool = True

    def bindings(self):
        """样本和对照各自占哪个孔。没给布局就按列顺序排。"""
        wells = dict(self.layout)
        if not wells:
            free = [
                f"{LETTERS[i]}{j + 1}"
                for j in range(self.columns - 1)
                for i in range(self.rows)
            ]
            taken = set(self.controls.values())
            wells = {
                name: well
                for name, well in zip(
                    self.samples, [w for w in free if w not in taken]
                )
            }
        return {**wells, **self.controls}

    @property
    def grid(self):
        return {well: grid_of(well) for well in self.bindings().values()}

    @property
    def fractions(self):
        total = self.amount_ul + self.template_ul
        return {"mix": self.amount_ul / total, "template": self.template_ul / total}

    def recipe(self, total_ul):
        share = self.fractions
        return {k: max(v * total_ul, 1e-9) for k, v in share.items()}

    def well_of(self):
        return {well: name for name, well in self.bindings().items()}

    def expected(self, well):
        """这个孔按工单应该装什么。阴性对照就是不加模板的那个孔。"""
        name = self.well_of().get(well)
        if name is None:
            raise Refused(f"well:{well}")
        if name == "NTC":
            return {"mix": self.amount_ul}
        return {"mix": self.amount_ul, "template": self.template_ul}

    def reference(self, well):
        parts = self.expected(well)
        total = sum(parts.values())
        return {k: v / total for k, v in parts.items()}

    def check(self):
        """结构性检查。这里过不去，整张单都不开始。"""
        if not self.order or not self.target or not self.samples:
            raise Refused("order:incomplete")
        if not self.approved:
            raise Refused("order:unapproved")
        if min(self.amount_ul, self.template_ul, self.tolerance_ul) <= 0:
            raise Refused("order:amount")
        if "NTC" not in self.controls:
            raise Refused("controls:no-template-control")
        standards = [k for k in self.controls if k.startswith("STD")]
        if len(standards) < 3 and "PTC" not in self.controls:
            raise Refused("controls:no-curve")
        bindings = self.bindings()
        missing = [s for s in self.samples if s not in bindings]
        if missing:
            raise Refused(f"layout:unplaced:{missing[0]}")
        wells = list(bindings.values())
        if len(set(wells)) != len(wells):
            raise Refused("layout:duplicate-well")
        for well in wells:
            row, column = grid_of(well)
            if not (0 <= row < self.rows and 0 <= column < self.columns):
                raise Refused(f"layout:off-plate:{well}")
        return bindings
