"""Integer-only accounting for a raw CH592 counter and manual meter readings.

Two independent values are maintained:

* ``total`` — the mechanical meter reading last entered by the user. It only
  changes when the user inputs a new reading; device pulses never move it.
* ``consumption`` — cumulative gas consumption derived solely from positive
  deltas of the device raw counter, reset only by an explicit user reset.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

COUNTER_MAX = 0xFFFFFFFF
COUNTER_MODULO = COUNTER_MAX + 1
# Only a natural uint32 wrap or a normal burst should produce a small delta.
MAX_COUNTER_DELTA = 100_000


def _integer(value, name, *, minimum=None, maximum=None):
    if type(value) is not int:
        raise ValueError(f"{name} must be an integer")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} is below its minimum")
    if maximum is not None and value > maximum:
        raise ValueError(f"{name} is above its maximum")
    return value


@dataclass
class GasAccounting:
    # offset is the difference (manual reading - raw) captured at input time.
    offset: int | None = None
    # total is the manually entered mechanical meter reading (0.001 m3).
    total: int | None = None
    # consumption is the sum of positive device raw deltas (0.001 m3).
    consumption: int = 0
    last_raw: int | None = None
    wraps: int = 0
    reset_detected: bool = False
    calibrated_at: str | None = None

    @property
    def calibrated(self) -> bool:
        return self.offset is not None and self.total is not None

    @property
    def has_state(self) -> bool:
        return (
            self.total is not None
            or self.last_raw is not None
            or self.consumption != 0
        )

    @property
    def effective_offset(self) -> int | None:
        if self.offset is None:
            return None
        return self.offset + self.wraps * COUNTER_MODULO

    def calibrate(self, raw: int, actual: int, when: str | None = None) -> None:
        """Store a manually observed meter reading and align the raw baseline."""
        raw = _integer(raw, "raw", minimum=0, maximum=COUNTER_MAX)
        actual = _integer(actual, "actual", minimum=0)
        self.offset = actual - raw
        self.total = actual
        self.last_raw = raw
        self.wraps = 0
        self.reset_detected = False
        self.calibrated_at = when or datetime.now(UTC).isoformat()

    def accept_raw(self, raw: int) -> bool:
        """Accumulate consumption from device raw counter deltas.

        Works with or without a manually entered meter reading. The manual
        ``total`` is deliberately left untouched.
        """
        raw = _integer(raw, "raw", minimum=0, maximum=COUNTER_MAX)
        if self.last_raw is None:
            self.last_raw = raw
            self.reset_detected = False
            return True
        if raw == self.last_raw:
            self.reset_detected = False
            return True

        delta = (raw - self.last_raw) % COUNTER_MODULO
        if delta > MAX_COUNTER_DELTA:
            self.reset_detected = True
            return False

        if raw < self.last_raw:
            self.wraps += 1
        self.last_raw = raw
        self.consumption += delta
        self.reset_detected = False
        return True

    def reset_consumption(self) -> None:
        """Clear the cumulative consumption statistic; keep manual reading."""
        self.consumption = 0

    def apply_device_decrement(self, units: int = 10) -> bool:
        """Mirror an explicit device-side decrement of the raw counter.

        The device counter drops by ``units`` (0.001 m3 each) and floors at
        zero. ``last_raw`` is shifted first so the next broadcast is treated
        as a normal delta, while consumption is reduced by the same amount.
        """
        units = _integer(units, "units", minimum=1)
        if self.last_raw is None:
            return False
        self.last_raw = max(0, self.last_raw - units)
        self.consumption = max(0, self.consumption - units)
        self.reset_detected = False
        return True

    def rebase_after_clear(self, raw: int = 0) -> None:
        """Accept a device-side counter clear without changing consumption.

        The device counter restarts at zero (or at a small value if a pulse
        slipped in before the first broadcast). The manual reading and the
        cumulative consumption are preserved; the raw baseline is rebased.
        """
        raw = _integer(raw, "raw", minimum=0, maximum=COUNTER_MAX)
        self.last_raw = raw
        self.wraps = 0
        self.reset_detected = False
        if self.total is not None:
            self.offset = self.total - raw

    def to_dict(self) -> dict[str, object]:
        return {
            "offset": self.offset,
            "total": self.total,
            "consumption": self.consumption,
            "last_raw": self.last_raw,
            "wraps": self.wraps,
            "reset_detected": self.reset_detected,
            "calibrated_at": self.calibrated_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> GasAccounting:
        if not isinstance(data, dict):
            raise ValueError("gas accounting state must be a dict")
        offset = data.get("offset")
        total = data.get("total")
        last_raw = data.get("last_raw")
        if offset is not None:
            offset = _integer(offset, "offset")
        if total is not None:
            total = _integer(total, "total", minimum=0)
        if last_raw is not None:
            last_raw = _integer(last_raw, "last_raw", minimum=0, maximum=COUNTER_MAX)
        calibrated_at = data.get("calibrated_at")
        if calibrated_at is not None and not isinstance(calibrated_at, str):
            raise ValueError("calibrated_at must be a string or None")
        return cls(
            offset=offset,
            total=total,
            consumption=_integer(data.get("consumption", 0), "consumption", minimum=0),
            last_raw=last_raw,
            wraps=_integer(data.get("wraps", 0), "wraps", minimum=0),
            reset_detected=bool(data.get("reset_detected", False)),
            calibrated_at=calibrated_at,
        )
