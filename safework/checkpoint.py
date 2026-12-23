"""Mesin status pos cek: Menunggu -> Memeriksa -> Hasil -> Menunggu.

Konfirmasi per APD (asimetris, karena salah hijau jauh lebih berbahaya daripada salah merah):
  * TERPENUHI  : APD terlihat pada `confirm_frames` evaluasi BERTURUT-TURUT. Setelah
    terkonfirmasi, status diingat sementara selama `window_seconds` agar satu miss tidak
    langsung menghapus bukti; bukti yang terlalu lama tetap kedaluwarsa dan tidak boleh
    membuat Hijau.
  * TIDAK TERPENUHI : bukti "tidak dipakai"/"tidak terdeteksi" muncul minimal
    `violation_votes` kali dan mencakup rentang minimal `violation_seconds`, lebih banyak
    daripada bukti terpenuhi, serta tidak ada bukti terpenuhi setelah bukti negatif terakhir.
    Dengan begitu 1-2 miss awal tidak langsung menjadi Merah, tetapi pelanggaran yang
    konsisten tetap terdeteksi dan mencabut konfirmasi sebelumnya.
  * Selain itu TIDAK DAPAT DIPASTIKAN.
Semua waktu dikirim lewat argumen `now` (detik) sehingga mudah diuji tanpa menunggu waktu nyata.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Optional

from .evaluator import overall_status
from .schemas import (CheckResult, FrameEvaluation, ItemResult, ItemState, Phase, Profile, Requirement, Status)

# Alasan evaluator yang membuat APD belum bisa dipastikan pada frame terakhir.
_BLOCKING_UNCERTAIN = frozenset({
    "tidak_terlihat", "belum_diperiksa", "kelas_tidak_didukung", "bukti_bertentangan",
})


@dataclass(frozen=True)
class _Observation:
    t: float
    state: ItemState
    reason: str


@dataclass
class CheckpointConfig:
    confirm_frames: int = 4            # evaluasi berturut-turut "APD terlihat" sebelum dikonfirmasi
    violation_votes: int = 3           # bukti "tidak dipakai"/"tidak terdeteksi" minimum dalam jendela
    window_seconds: float = 4.0        # umur maksimum bukti terkonfirmasi sebelum kedaluwarsa
    violation_seconds: float = 1.0     # rentang waktu minimum bukti negatif sebelum NOT_MET
    check_seconds: float = 3.0         # batas waktu memeriksa; setelahnya hasil diputuskan
    min_check_seconds: float = 1.0     # waktu minimum memeriksa sebelum hasil pasti boleh keluar
    hold_seconds: float = 4.0          # lama hasil ditahan di layar dan lampu
    absent_seconds: float = 1.0        # pekerja dianggap pergi bila tidak terlihat selama ini


@dataclass(frozen=True)
class Snapshot:
    phase: Phase
    status: Optional[Status]
    items: tuple[ItemResult, ...]
    since: float
    hold_remaining: float
    fault: str = ""


class Checkpoint:
    def __init__(self, profile: Profile, config: Optional[CheckpointConfig] = None):
        self.cfg = config or CheckpointConfig()
        self.profile = profile
        self.reset()

    # ------------------------------------------------------------------ kontrol
    def reset(self, profile: Optional[Profile] = None) -> None:
        if profile is not None:
            self.profile = profile
        self.phase = Phase.WAITING
        self.last_result: Optional[CheckResult] = None
        self._since = 0.0
        self._armed = True              # False setelah hasil LENGKAP, sampai pekerja pergi
        self._last_seen = float("-inf")
        self._check_started = 0.0
        self._frames = 0
        self._hist: dict[str, deque[_Observation]] = {}
        self._pos_run: dict[str, int] = {}          # item -> evaluasi MET berturut-turut sampai sekarang
        self._confirmed: dict[str, bool] = {}       # item -> pernah mencapai konfirmasi
        self._last_positive: dict[str, float] = {}  # item -> waktu bukti MET terakhir
        self._finalized: Optional[CheckResult] = None
        self._fault = ""

    def set_profile(self, profile: Profile) -> None:
        self.reset(profile)

    def set_fault(self, reason: Optional[str], now: float) -> None:
        """Tandai gangguan (mis. kamera terputus). reason=None mencabut gangguan."""
        if reason:
            if self.phase != Phase.FAULT:
                self.phase = Phase.FAULT
                self._since = now
                self._fault = reason
                self._clear_evidence()
        elif self.phase == Phase.FAULT:
            self.phase = Phase.WAITING
            self._since = now
            self._fault = ""
            self._armed = True
            self._last_seen = float("-inf")

    def pop_finalized(self) -> Optional[CheckResult]:
        result, self._finalized = self._finalized, None
        return result

    # ------------------------------------------------------------------ pembaruan per frame
    def update(self, ev: FrameEvaluation, now: float) -> Snapshot:
        if self.phase == Phase.FAULT:
            return self.snapshot(now)

        person = ev.person_found
        if person:
            self._last_seen = now
        absent_for = now - self._last_seen   # tak hingga bila belum pernah terlihat

        if self.phase == Phase.WAITING:
            if person and self._armed:
                self._start_check(now)
                self._accumulate(ev, now)
            elif not person and absent_for >= self.cfg.absent_seconds:
                self._armed = True

        elif self.phase == Phase.CHECKING:
            if not person:
                # Hasil hanya diputuskan saat pekerja masih terlihat. Bila ia pergi, batalkan pemeriksaan.
                if absent_for >= self.cfg.absent_seconds:
                    self._abort(now)
                return self.snapshot(now)
            self._accumulate(ev, now)
            elapsed = now - self._check_started
            decided = elapsed >= self.cfg.min_check_seconds and self._all_required_decided(now)
            if decided or elapsed >= self.cfg.check_seconds:
                self._finalize(now)

        elif self.phase == Phase.RESULT:
            if now - self._since >= self.cfg.hold_seconds:
                self._end_result(now, person)

        return self.snapshot(now)

    def snapshot(self, now: float) -> Snapshot:
        if self.phase == Phase.RESULT and self.last_result is not None:
            remaining = max(0.0, self.cfg.hold_seconds - (now - self._since))
            return Snapshot(self.phase, self.last_result.status, self.last_result.items, self._since, remaining)
        if self.phase == Phase.CHECKING:
            return Snapshot(self.phase, None, self._current_items(now), self._since, 0.0)
        return Snapshot(self.phase, None, (), self._since, 0.0, self._fault)

    # ------------------------------------------------------------------ internal
    def _clear_evidence(self) -> None:
        self._frames = 0
        self._hist = {}
        self._pos_run = {}
        self._confirmed = {}
        self._last_positive = {}

    def _start_check(self, now: float) -> None:
        self.phase = Phase.CHECKING
        self._since = now
        self._check_started = now
        self._clear_evidence()

    def _abort(self, now: float) -> None:
        self.phase = Phase.WAITING
        self._since = now
        self._clear_evidence()
        self._armed = True

    def _keep_seconds(self) -> float:
        return max(0.0, self.cfg.window_seconds, self.cfg.violation_seconds)

    def _prune(self, hist: deque[_Observation], now: float) -> None:
        cutoff = now - self._keep_seconds()
        while hist and hist[0].t < cutoff:
            hist.popleft()

    def _accumulate(self, ev: FrameEvaluation, now: float) -> None:
        self._frames += 1
        for it in ev.items:
            hist = self._hist.setdefault(it.item, deque())
            hist.append(_Observation(now, it.state, it.reason))
            self._prune(hist, now)
            if it.state == ItemState.MET:
                run = self._pos_run.get(it.item, 0) + 1
                self._pos_run[it.item] = run
                self._last_positive[it.item] = now
                if run >= max(1, self.cfg.confirm_frames):
                    self._confirmed[it.item] = True
            else:
                self._pos_run[it.item] = 0

    def _recent_obs(self, item: str, now: float) -> list[_Observation]:
        hist = self._hist.get(item)
        if not hist:
            return []
        cutoff = now - self._keep_seconds()
        return [o for o in hist if o.t >= cutoff]

    def _negative_sustained(self, pos: list[_Observation], neg: list[_Observation]) -> bool:
        if len(neg) < max(1, self.cfg.violation_votes):
            return False
        if neg[-1].t - neg[0].t < max(0.0, self.cfg.violation_seconds):
            return False
        # Bukti positif setelah bukti negatif terakhir berarti APD kembali terlihat.
        if pos and pos[-1].t >= neg[-1].t:
            return False
        return len(neg) > len(pos)

    def _verdict(self, item: str, now: float) -> tuple[ItemState, str]:
        hist = self._recent_obs(item, now)
        if not hist:
            return ItemState.UNCERTAIN, "belum_diperiksa"
        last = hist[-1]
        if last.state == ItemState.UNCERTAIN and last.reason in _BLOCKING_UNCERTAIN:
            return ItemState.UNCERTAIN, last.reason

        pos = [o for o in hist if o.state == ItemState.MET]
        neg = [o for o in hist if o.state == ItemState.NOT_MET]
        if self._negative_sustained(pos, neg):
            return ItemState.NOT_MET, neg[-1].reason

        fresh = now - self._last_positive.get(item, float("-inf")) <= max(0.0, self.cfg.window_seconds)
        if self._confirmed.get(item, False) and fresh:
            # Miss singkat setelah konfirmasi tidak langsung menghapus bukti.
            return ItemState.MET, "terlihat"

        return ItemState.UNCERTAIN, "belum_stabil"

    def _all_required_decided(self, now: float) -> bool:
        """Semua APD wajib sudah pasti (terpenuhi atau terbukti tidak dipakai)."""
        required = [r.item for r in self.profile.rules if r.requirement == Requirement.REQUIRED]
        return all(self._verdict(i, now)[0] != ItemState.UNCERTAIN for i in required)

    def _current_items(self, now: float) -> tuple[ItemResult, ...]:
        out = []
        for rule in self.profile.rules:
            if rule.requirement == Requirement.NOT_NEEDED:
                continue
            state, reason = self._verdict(rule.item, now)
            out.append(ItemResult(rule.item, rule.requirement, state, reason))
        return tuple(out)

    def _finalize(self, now: float) -> None:
        items = self._current_items(now)
        required = [i for i in items if i.requirement == Requirement.REQUIRED]
        result = CheckResult(
            status=overall_status(items),
            profile_id=self.profile.id,
            profile_name=self.profile.name,
            items=items,
            missing=tuple(i.item for i in required if i.state == ItemState.NOT_MET),
            uncertain=tuple(i.item for i in required if i.state == ItemState.UNCERTAIN),
            started_at=self._check_started,
            finished_at=now,
        )
        self.last_result = result
        self._finalized = result
        self.phase = Phase.RESULT
        self._since = now

    def _end_result(self, now: float, person: bool) -> None:
        # Hasil belum lengkap + pekerja masih di depan kamera: periksa ulang otomatis
        # (pekerja melengkapi APD lalu langsung dicek lagi).
        if self.last_result is not None and self.last_result.status != Status.COMPLETE:
            if person:
                self._start_check(now)
                return
            # Pekerja sedang tidak terdeteksi tepat saat hold habis: jangan kunci pemeriksaan.
            # Begitu ia terlihat lagi, pemeriksaan berikutnya langsung dimulai tanpa menunggu pergi.
            self.phase = Phase.WAITING
            self._since = now
            self._armed = True
            return
        # Hasil lengkap: tunggu sampai pekerja pergi sebelum memeriksa orang berikutnya.
        self.phase = Phase.WAITING
        self._since = now
        self._armed = False
