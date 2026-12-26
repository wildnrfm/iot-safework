"""Lapisan layanan tanpa framework web. app.py (FastAPI) hanya membungkus fungsi-fungsi ini,
sehingga logikanya bisa diuji tanpa server dan mudah dipindah ke framework lain (mis. Next.js API)."""
from __future__ import annotations

import hmac
from typing import Iterator, Optional

from .indicators import Indicator, Lamp
from .labels import APD_ITEMS, ITEM_NAMES_ID
from .profiles import ProfileStore
from .runner import Runner
from .schemas import Requirement, Status
from .storage import HistoryStore


class Service:
    def __init__(self, runner: Runner, profiles: ProfileStore, history: HistoryStore, indicator: Indicator,
                 mode: str = "nyata", admin_token: Optional[str] = None, retention_days: int = 30):
        self.runner = runner
        self.profiles = profiles
        self.history = history
        self.indicator = indicator
        self.mode = mode
        self.admin_token = admin_token
        self.retention_days = retention_days
        self.sound_enabled = True
        self.manual_result: Optional[dict] = None   # status palsu dari tombol manual
        self._prev_real_phase = ""                  # fase nyata sebelumnya (untuk deteksi hasil sungguhan)

    # ------------------------------------------------------------------ siklus hidup
    def start(self) -> None:
        if self.retention_days:
            self.history.purge_older_than(self.retention_days)
        self.runner.start()

    def request_stop(self) -> None:
        """Dipanggil saat Ctrl+C, sebelum server menunggu koneksi terbuka (stream video) ditutup."""
        self.runner.request_stop()

    def stop(self) -> None:
        self.runner.stop()
        self.indicator.close()
        self.history.close()

    # ------------------------------------------------------------------ data
    def state(self) -> dict:
        state = self.runner.state()
        state["mode"] = self.mode
        state["sound"] = self.sound_enabled
        real_phase = state.get("phase")
        if self.manual_result is not None:
            # Hasil sungguhan (transisi memeriksa -> hasil) mengambil alih tampilan.
            if self._prev_real_phase == "memeriksa" and real_phase == "hasil":
                self.manual_result = None
            else:
                state["phase"] = "hasil"
                state["status"] = self.manual_result["status"]
                state["headline"] = self.manual_result["headline"]
                state["detail"] = self.manual_result["detail"]
                if self.manual_result["items"] is not None:
                    state["items"] = self.manual_result["items"]
                if self.manual_result["lamp"] == "RED":
                    missing = [i["name"] for i in (state.get("items") or [])
                               if i.get("requirement") == "wajib" and i.get("state") == "tidak_terpenuhi"]
                    state["detail"] = (("Lengkapi: " + ", ".join(missing) + ".")
                                       if missing else "Pemeriksaan visual belum terpenuhi.")
        self._prev_real_phase = real_phase
        return state

    def profiles_payload(self) -> dict:
        return {
            "active": self.profiles.active_id,
            "profiles": [p.to_dict() for p in self.profiles.list()],
            "items": [{"item": i, "name": ITEM_NAMES_ID[i]} for i in APD_ITEMS],
        }

    def save_profile(self, payload: dict) -> dict:
        """Melempar ValueError bila payload tidak valid."""
        return self.profiles.upsert(payload).to_dict()

    def delete_profile(self, pid: str) -> None:
        """Melempar KeyError bila tidak ada, ValueError bila itu profil terakhir."""
        self.profiles.delete(pid)

    def set_active(self, pid: str) -> dict:
        """Melempar KeyError bila profil tidak ada."""
        return self.profiles.set_active(pid).to_dict()

    def history_list(self, limit: int = 50) -> list[dict]:
        rows = self.history.recent(max(1, min(int(limit), 500)))
        for row in rows:
            row["missing_names"] = [ITEM_NAMES_ID.get(i, i) for i in row["missing"]]
            row["uncertain_names"] = [ITEM_NAMES_ID.get(i, i) for i in row["uncertain"]]
        return rows

    def summary(self) -> dict:
        data = self.history.summary()
        for key in ("top_missing", "top_uncertain"):
            for row in data[key]:
                row["name"] = ITEM_NAMES_ID.get(row["item"], row["item"])
        return data

    def history_csv(self) -> str:
        return self.history.to_csv()

    def test_indicator(self) -> None:
        self.indicator.test()

    def manual_lamp(self, lamp) -> None:
        """Tombol cadangan demo: set lampu + bunyi paksa (tetap berbunyi meski Suara OFF)
        dan tampilkan status palsu di dashboard.
        - HIJAU: wajib tercentang, opsional tidak, status Lengkap.
        - KUNING: semua tidak dapat dipastikan.
        - MERAH: item mengikuti deteksi kamera saat ini, status tetap Belum Lengkap."""
        if not isinstance(lamp, Lamp):
            lamp = Lamp(lamp)
        self.indicator.manual(lamp)
        self.manual_result = self._build_manual_result(lamp.value)
        self._prev_real_phase = self.runner.state().get("phase", "")

    def _build_manual_result(self, lamp: str) -> dict:
        profile = self.profiles.active()
        items: Optional[list] = [] if lamp in ("GREEN", "YELLOW") else None
        if lamp == "GREEN":
            for rule in profile.rules:
                if rule.requirement == Requirement.NOT_NEEDED:
                    continue  # "tidak diperlukan" tidak muncul di daftar
                state = ("terpenuhi" if rule.requirement == Requirement.REQUIRED else "menunggu")
                items.append({"item": rule.item, "name": ITEM_NAMES_ID.get(rule.item, rule.item),
                              "requirement": rule.requirement.value, "state": state, "reason": ""})
            return {"lamp": lamp, "status": Status.COMPLETE.value,
                    "headline": "Lengkap", "detail": "Pemeriksaan visual terpenuhi.", "items": items}
        if lamp == "YELLOW":
            for rule in profile.rules:
                if rule.requirement == Requirement.NOT_NEEDED:
                    continue
                items.append({"item": rule.item, "name": ITEM_NAMES_ID.get(rule.item, rule.item),
                              "requirement": rule.requirement.value,
                              "state": "tidak_dapat_dipastikan", "reason": ""})
            return {"lamp": lamp, "status": Status.UNCERTAIN.value,
                    "headline": "Tidak dapat dipastikan",
                    "detail": "Tidak terlihat jelas. Perbaiki posisi atau pencahayaan, "
                              "atau minta pendamping memeriksa.",
                    "items": items}
        # RED: item mengikuti deteksi kamera saat ini; status tetap belum lengkap.
        return {"lamp": lamp, "status": Status.INCOMPLETE.value,
                "headline": "Belum lengkap", "detail": "Pemeriksaan visual belum terpenuhi.",
                "items": None}

    def set_sound(self, enabled: bool) -> None:
        """Atur bunyi status (LED tetap menyala). Tombol Uji selalu berbunyi."""
        self.sound_enabled = bool(enabled)
        self.indicator.set_sound(self.sound_enabled)

    # ------------------------------------------------------------------ keamanan sederhana
    def is_admin(self, token: Optional[str]) -> bool:
        """Bila admin_token tidak diatur, semua perubahan diizinkan (cukup untuk demo lokal)."""
        if not self.admin_token:
            return True
        return token is not None and hmac.compare_digest(token, self.admin_token)

    # ------------------------------------------------------------------ video
    def mjpeg(self) -> Iterator[bytes]:
        last = 0
        while not self.runner.stopped:
            frame_id, jpeg = self.runner.wait_for_frame(last, timeout=1.0)
            if jpeg is None or frame_id == last:
                continue
            last = frame_id
            yield (b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(jpeg)).encode("ascii")
                   + b"\r\n\r\n" + jpeg + b"\r\n")
