"""Versioned T03 synthetic dual-readout fixture. No equipment control."""

from dataclasses import replace

from .gravimetry import review
from .water_gate import gate
from .water_response import ResponseStation
from .water_station import Balance, HZ, TASK

NOMINAL = ("normal", "slow", "vibration", "over")
SINGLE = ("false_over", "bias", "negative", "reference_bias")
STRESS = ("low", "missing", "rim", "offline", "common")


class CrossStation(ResponseStation):
    """A None limit records but ignores the second channel (unchanged C)."""

    def __init__(self, profile, seed, limit_ug=None):
        if profile not in NOMINAL + SINGLE + STRESS:
            raise ValueError(profile)
        aliases = dict(
            negative="normal",
            reference_bias="normal",
            offline="normal",
            common="false_over",
        )
        super().__init__(aliases.get(profile, profile), seed, "C")
        self.profile = profile
        self.limit_ug = limit_ug
        self.secondary = Balance(seed + 3000)
        self.veto = None
        self.checks = []

    def _sensors(self, x, y, z):
        super()._sensors(x, y, z)
        if self.bulk_start is not None and self.profile == "negative":
            self.balance.offset = -12000

    def tick(self, **kwargs):
        if self.balance.zero is not None and self.secondary.zero is None:
            self.secondary.tare()
        super().tick(**kwargs)
        # Both channels measure the full pan, including any exterior water.
        offset = 0
        online = True
        if self.bulk_start is not None:
            offset = {"reference_bias": 12000, "common": 120000}.get(self.profile, 0)
            online = self.profile != "offline"
        raw, stable = self.secondary.read(
            self.inventory.pan_gain_ug + offset, self.balance.contact
        )
        self.reference = replace(
            self.evidence,
            net_ug=raw if online and self.secondary.zero is not None else None,
            stable=online and stable,
        )
        self.frames[-1].update(
            reference=self.reference.net_ug,
            refStable=self.reference.stable,
            blocked=self.veto,
        )

    def _check(self, stage):
        if self.limit_ug is None:
            return None
        veto = gate(TASK, self.evidence, self.reference, self.limit_ug)
        self.checks.append(
            dict(
                stage=stage,
                k=len(self.frames) - 1,
                main=self.evidence.net_ug,
                ref=self.reference.net_ug,
                veto=veto,
            )
        )
        if veto:
            self.veto = self.veto or veto
            self.stop = self.stop or self.veto
            self.frames[-1]["blocked"] = self.veto
        return self.veto

    def settle(self, stage):
        if self.limit_ug is None:
            return super().settle(stage)
        # Original 1 s window and 3 s extension budget, shared by both channels.
        self.hold(stage, HZ + 1)
        for _ in range(3 * HZ):
            if self.evidence.stable and (
                self.reference.stable or self.reference.net_ug is None
            ):
                break
            self.tick()
        if self._check(stage):
            # Withhold an unconfirmed observation from the inherited two-window
            # recovery_request. Raw instrument readings stay in the replay.
            if stage == "confirm":
                self.evidence = replace(self.evidence, net_ug=None)
            return "inspect"
        return review(TASK, self.evidence)

    def hold(self, stage, n):
        super().hold(stage, n)
        if stage == "inspect" and not self.stop:
            self._check(stage)

    def run(self):
        run = super().run()
        return run | dict(
            scenario=self.profile,
            rule="C" if self.limit_ug is None else "D",
            limit_ug=self.limit_ug,
            checks=self.checks,
        )
