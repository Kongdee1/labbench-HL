"""CH1 cup with the conditions a real bench adds. Simulated, all numbers assumed.

Always present: evaporation from the open cup and a probe slope slightly under
the ideal. `world` switches on one special condition at a time.
"""
from .baseline import Stop
from .plant import BASE_DENSITY, Cup

EVAPORATION_G_S = (2e-5, 8e-5)  # open 100 mL beaker indoors, about 0.05 mg/s


class LabCup(Cup):
    def __init__(self, rng, kind, acid_mmol, base_molar, *, world=None, bottle=None, **options):
        world = world or {}
        self._world, self._bottle = world, bottle or {"left": 130.0}
        self._bottle_noise = world.get("bottle_noise", Cup._bottle_noise)
        self._slope = world.get("slope", rng.uniform(0.98, 1.0))
        self._evap_rate = rng.uniform(*EVAPORATION_G_S) * world.get("evaporation", 1.0)
        self._evaporated = self._zero_evap = self._false_mass = 0.0
        self._kw = 10 ** -world.get("pkw", 14.0)
        super().__init__(rng, kind, acid_mmol, base_molar, lab_parts=True, **options)
        self._co2 = world.get("dissolved_co2_mmol", 0.0)
        self._co2_rate *= world.get("co2", 1.0)
        self._tau_mix *= world.get("slow_mix", 1.0)
        self._tau_dissolve *= world.get("slow_dissolve", 1.0)
        self._base += world.get("alkali_mmol", 0.0)
        self._probe = self._true_ph()

    def tare(self):
        """Zero both scales and restart the titration clock."""
        self._zero_evap, self._zero_time = self._evaporated, self._clock

    _zero_time = 0.0

    def wait(self, seconds):
        before = self._clock
        super().wait(seconds)
        lost = self._evap_rate * (self._clock - before)
        self._evaporated += lost
        self._volume -= lost

    def _deliver(self, ml):
        super()._deliver(ml)
        self._co2 += self._world.get("carbonate", 0.0) * self._base_molar * ml

    def dose(self, ml):
        w = self._world
        if "clog" in w and self._additions >= 8:
            ml = ml * w["clog"]
        if "bubbles" in w and self._rng.random() < w["bubbles"]:
            ml = ml * self._rng.uniform(0.0, 0.7)
        ml = min(ml, self._bottle["left"])
        if ml < 0.005:
            self._additions += 1
            return
        before = self._lost
        super().dose(ml)
        self._bottle["left"] -= self._lost - before
        if w.get("big_drops"):
            held = min(self._rng.uniform(0, w["big_drops"]), 0.9 * (self._lost - before))
            self._hanging += held
            self._delivered -= held
            self._volume -= held
            self._unmixed = self._unmixed - held * self._base_molar

    def observe(self):
        w = self._world
        seen = super().observe()
        error = self._offset + self._drift * self._clock
        ph = 7 + (seen["ph"] - error - 7) * self._slope + error
        if "ph_noise" in w:
            ph += self._rng.gauss(0, w["ph_noise"])
        if self._rng.random() < w.get("lost_readings", 0.0):
            ph = None
        seen["ph"] = ph
        seen["time_s"] -= self._zero_time
        seen["cup_gain_g"] -= self._evaporated - self._zero_evap
        if "collar" in w and self._additions >= 3:
            seen["cup_gain_g"] += w["collar"]
        if "scale_noise" in w:
            seen["cup_gain_g"] += self._rng.gauss(0, w["scale_noise"])
            seen["bottle_loss_g"] += self._rng.gauss(0, w["scale_noise"])
        if "bottle_drift" in w:
            seen["bottle_loss_g"] += w["bottle_drift"] * (self._clock - self._zero_time)
        if w.get("stir_while_weighing"):
            seen["cup_gain_g"] += self._rng.gauss(0, 0.01)
        return seen

    def weigh(self):
        """Mean of three readings with the stirrer stopped."""
        if self._world.get("dead_cup_scale"):
            first = super().weigh()
            return {**first, "cup_gain_g": 0.0}
        self._stirring = False
        self.wait(3)
        seen = [self.observe() for _ in range(3)]
        self._stirring = True
        return {k: sum(s[k] for s in seen) / 3 for k in ("bottle_loss_g", "cup_gain_g")}

    def step_test(self, start_ph=4.0, end_ph=7.0, seconds=120):
        if self._world.get("broken_probe"):
            self.wait(40)
            return [(t, 7.0 + self._rng.gauss(0, 0.005)) for t in range(seconds + 1)]
        shift = self._world.get("bad_buffer", 0.0)
        error = self._offset + self._drift * self._clock
        return [(t, 7 + (p - error - 7) * self._slope + error + shift * (p - error - start_ph) / 3)
                for t, p in super().step_test(start_ph, end_ph, seconds)]

    def buffer_check(self, reference):
        """Mean of nine readings in a standard buffer."""
        error = self._offset + self._drift * self._clock
        shift = self._world.get("bad_buffer", 0.0) if reference == 7.0 else 0.0
        return 7 + (reference + shift - 7) * self._slope + error + self._rng.gauss(0, 0.005 / 3)
