"""CH1 titration cup, simulated. Units: s, mL, g, mmol, mol/L. Not a validated physical model.

A policy may call only Cup.observe, Cup.weigh, Cup.dose and Cup.wait. Names starting with
an underscore are hidden state and belong to the judge.
"""
import math

KW = 1e-14
KHP_MOLAR_MASS = 204.22
BASE_DENSITY = 1.004  # g/mL, assumed for about 0.1 mol/L NaOH
ACIDS = {"acetic": (1.75e-5,), "khp": (1.3e-3, 3.9e-6)}
CARBONIC = (4.45e-7, 4.69e-11)


def _charge(h, ks):
    """Mean negative charge of an acid at hydrogen concentration h."""
    if len(ks) == 1:
        return ks[0] / (ks[0] + h)
    a, b = ks[0] * h, ks[0] * ks[1]
    return (a + 2 * b) / (h * h + a + b)


def equilibrium_ph(kind, acid, base, co2, volume, extra=(), kw=KW):
    """Solve the charge balance. Amounts in mmol, volume in mL, activity ignored.

    extra holds further monoprotic acids as (mmol, Ka).
    """
    fixed = acid if kind == "khp" else 0.0  # K+ already balances one KHP charge
    low, high = 0.0, 14.0
    for _ in range(50):
        mid = (low + high) / 2
        h = 10 ** -mid
        net = (base + fixed - acid * _charge(h, ACIDS[kind]) - co2 * _charge(h, CARBONIC)
               - sum(n * _charge(h, (ka,)) for n, ka in extra)) / volume
        if net + h - kw / h > 0:
            low = mid
        else:
            high = mid
    return (low + high) / 2


class Cup:
    _kw = KW
    """One open, stirred cup fed from a sealed base bottle."""

    def __init__(self, rng, kind, acid_mmol, base_molar, *, solid=False, fault=None,
                 severity=1.0, extra=(), probe_lag=1.0, lab_parts=False):
        """severity scales the injected fault; probe_lag multiplies the probe time constant.

        lab_parts applies library/parts/lab-v1-sim.json: a noisier bottle scale,
        two pumps, and scales that are only accurate with the stirrer stopped.
        """
        self._lab, self._stirring = lab_parts, True
        self._rng, self._kind, self._base_molar, self._fault = rng, kind, base_molar, fault
        self._severity, self._extra = severity, extra
        self._acid = 0.0 if solid else acid_mmol
        self._solid = acid_mmol if solid else 0.0
        self._stuck = 0.1 * severity * acid_mmol if solid and fault == "undissolved" else 0.0
        self._volume, self._base, self._unmixed, self._co2 = 50.0, 0.0, 0.0, 0.0
        self._lost, self._delivered, self._hanging = 0.0, 0.0, 0.0
        self._tau_mix = rng.uniform(1.0, 3.0)
        self._tau_probe = rng.uniform(2.0, 6.0) * probe_lag
        self._tau_dissolve = rng.uniform(15.0, 40.0)
        # Film estimate: k_L 2e-5 m/s x area 2e-3 m2 x 1.3e-5 mol/L at 400 ppm CO2
        # = about 5e-7 mmol/s. Uptake enhancement at high pH is ignored.
        self._co2_rate = rng.uniform(2e-7, 1e-6)
        self._offset = rng.gauss(0, 0.05)
        self._drift = 0.3 * severity / 60 if fault == "probe_drift" else rng.gauss(0, 0.002) / 60
        self._clock, self._additions, self._frozen = 0.0, 0, None
        self._probe = self._true_ph()

    def _true_ph(self):
        return equilibrium_ph(self._kind, max(self._acid, 1e-9), self._base, self._co2, self._volume, self._extra, self._kw)

    def wait(self, seconds):
        """Advance time by whole 0.5 s steps."""
        if not 0 < seconds <= 120:
            raise ValueError("wait must be in (0, 120] s")
        for _ in range(math.ceil(seconds / 0.5)):
            self._clock += 0.5
            fall = self._hanging * (1 - math.exp(-0.5 / 10))  # a hanging drop falls slowly
            self._hanging -= fall
            self._deliver(fall)
            moved = self._unmixed * (1 - math.exp(-0.5 / (self._tau_mix * (1 if self._stirring else 10))))
            self._unmixed -= moved
            self._base += moved
            free = max(self._solid - self._stuck, 0.0)
            moved = free * (1 - math.exp(-0.5 / self._tau_dissolve))
            self._solid -= moved
            self._acid += moved
            self._co2 += self._co2_rate * 0.5
            self._probe += (self._true_ph() - self._probe) * (1 - math.exp(-0.5 / self._tau_probe))

    def _deliver(self, ml):
        self._delivered += ml
        self._volume += ml
        self._unmixed += ml * self._base_molar

    def dose(self, ml):
        """Command one addition. The actual amount differs from the command."""
        if not 0.005 <= ml <= 25:
            raise ValueError("dose must be in [0.005, 25] mL")
        actual = max(0.0, ml * (1 + self._rng.gauss(0, 0.02)) + self._rng.gauss(0, 0.001))
        if self._lab and ml > 1.0:  # syringe20; smaller doses use zeus
            error = max(-0.02, min(0.02, self._rng.gauss(0, 0.01)))
            actual = round(ml * (1 + error) - self._rng.uniform(0.0005, 0.003), 3)
        self._additions += 1
        if self._fault == "pump_stall" and self._additions > 8:
            actual = 0.0
        self._lost += actual
        arriving = actual * (1 - 0.05 * self._severity if self._fault == "leak" else 1.0)
        hang = min(arriving, self._rng.uniform(0, 0.004))
        self._hanging += hang
        self._deliver(arriving - hang)

    _bottle_noise = 1e-4  # balance.primary_readability_mg, library primary-balance

    def observe(self):
        """Public sensor values. Scales are zeroed before the first addition."""
        gain = 1 + 0.02 * self._severity if self._fault == "scale_bias" else 1.0
        noise = self._rng.gauss
        cup_noise = bottle_noise = 0.0005
        if self._lab:  # stirring disturbance of 10 mg is assumed
            cup_noise, bottle_noise = (0.01 if self._stirring else 0.0005), self._bottle_noise
        probe = self._probe
        if self._fault == "probe_stuck" and self._additions > 8:
            self._frozen = probe if self._frozen is None else self._frozen
            probe = self._frozen
        elif self._fault == "probe_spikes" and self._rng.random() < 0.02 * self._severity:
            probe += self._rng.choice((-1.0, 1.0))
        return {
            "time_s": self._clock,
            "ph": probe + self._offset + self._drift * self._clock + noise(0, 0.005),
            "bottle_loss_g": self._lost * BASE_DENSITY + noise(0, bottle_noise),
            "cup_gain_g": self._delivered * BASE_DENSITY * gain + noise(0, cup_noise),
            "turbidity": max(0.0, self._solid / 2.5 + noise(0, 0.0005)),
        }

    def weigh(self):
        """Masses with the stirrer stopped for 3 s, then stirring resumes."""
        if not self._lab:
            return {}
        self._stirring = False
        self.wait(3)
        seen = self.observe()
        self._stirring = True
        return {k: seen[k] for k in ("bottle_loss_g", "cup_gain_g")}

    def step_test(self, start_ph=4.0, end_ph=7.0, seconds=120):
        """Move a settled probe between two buffers and read it once a second.

        The cup stays open meanwhile, and the probe returns to it afterwards.
        """
        error = self._offset + self._drift * self._clock
        trace = [(t, end_ph + (start_ph - end_ph) * math.exp(-t / self._tau_probe)
                  + error + self._rng.gauss(0, 0.005)) for t in range(seconds + 1)]
        for _ in range(seconds // 60):
            self.wait(60)
        if seconds % 60:
            self.wait(seconds % 60)
        self._probe = trace[-1][1] - error
        return trace

    def buffer_check(self, reference):
        """Read a standard buffer after the run, with the current probe error."""
        return reference + self._offset + self._drift * self._clock + self._rng.gauss(0, 0.005)
