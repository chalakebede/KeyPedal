"""Pure Python switching logic for KeyPedal v2 (Ableton-independent for testing)."""

from __future__ import annotations

import copy
import json
import os
from typing import Any, Callable, Dict, List, Optional, Tuple

DEFAULT_CONFIG: Dict[str, Any] = {
    "version": 2,
    "mode": "hybrid",          # "hybrid" | "bank_only" | "stomp_only"
    "target_mode": "rack",     # "rack" | "multi_track"
    "rack_name": "KeyPedal",
    "cpu_saver": True,
    "midi_channel": 0,         # 0 = all channels (1-16)
    "auto_sync": True,
    "active_profile": "Default Rig",
    "banks": [
        {"note": 60, "key": "A", "name": "Clean", "chain_index": 0, "track_name": ""},
        {"note": 62, "key": "S", "name": "AmpliTube", "chain_index": 1, "track_name": ""},
        {"note": 64, "key": "D", "name": "Neural DSP", "chain_index": 2, "track_name": ""},
        {"note": 65, "key": "F", "name": "Guitar Rig 7", "chain_index": 3, "track_name": ""},
        {"note": 67, "key": "G", "name": "Ableton FX", "chain_index": 4, "track_name": ""},
        {"note": 69, "key": "H", "name": "Bank 6", "chain_index": 5, "track_name": ""},
        {"note": 71, "key": "J", "name": "Bank 7", "chain_index": 6, "track_name": ""},
        {"note": 72, "key": "K", "name": "Bank 8", "chain_index": 7, "track_name": ""},
        {"note": 74, "key": "L", "name": "Bank 9", "chain_index": 8, "track_name": ""},
    ],
    "stomps": [
        {"note": 61, "key": "W", "name": "Overdrive", "device_index": 0, "device_name": ""},
        {"note": 63, "key": "E", "name": "Chorus", "device_index": 1, "device_name": ""},
        {"note": 66, "key": "T", "name": "Delay", "device_index": 2, "device_name": ""},
        {"note": 68, "key": "Y", "name": "Reverb", "device_index": 3, "device_name": ""},
        {"note": 70, "key": "U", "name": "Stomp 5", "device_index": 4, "device_name": ""},
        {"note": 73, "key": "O", "name": "Stomp 6", "device_index": 5, "device_name": ""},
    ],
}


def _find_param(device: Any, name: str) -> Optional[Any]:
    target = name.lower()
    for param in getattr(device, "parameters", []):
        if getattr(param, "name", "").lower() == target:
            return param
    return None


def _set_device_active(device: Any, active: bool) -> bool:
    on_param = _find_param(device, "Device On")
    if on_param is None:
        return False
    on_param.value = 1.0 if active else 0.0
    return True


def _is_device_active(device: Any) -> bool:
    on_param = _find_param(device, "Device On")
    if on_param is None:
        return False
    return bool(on_param.value >= 0.5)


class KeyPedalEngine:
    """Handles MIDI note parsing, config hot-reload, and Ableton LOM mutations."""

    def __init__(
        self,
        config_path: Optional[str] = None,
        show_message: Optional[Callable[[str], None]] = None,
        log_message: Optional[Callable[[str], None]] = None,
    ) -> None:
        self.config_path = config_path or os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "config.json"
        )
        self._show_message = show_message or (lambda _msg: None)
        self._log_message = log_message or (lambda _msg: None)
        self._last_mtime: float = -1.0
        self.config: Dict[str, Any] = copy.deepcopy(DEFAULT_CONFIG)
        self.reload_config_if_needed(force=True)

    def reload_config_if_needed(self, force: bool = False) -> bool:
        """Hot-reloads config.json when modified on disk."""
        if not self.config_path or not os.path.exists(self.config_path):
            if force:
                self.config = copy.deepcopy(DEFAULT_CONFIG)
            return False

        try:
            mtime = os.path.getmtime(self.config_path)
            if not force and mtime == self._last_mtime:
                return False
            with open(self.config_path, "r", encoding="utf-8") as fh:
                loaded = json.load(fh)
            if isinstance(loaded, dict):
                merged = copy.deepcopy(DEFAULT_CONFIG)
                merged.update(loaded)
                self.config = merged
                self._last_mtime = mtime
                return True
        except Exception as exc:
            self._log_message(f"KeyPedal config load error: {exc}")
        return False

    def monitored_notes(self) -> List[int]:
        """Returns all MIDI notes the Remote Script should ask Ableton to forward."""
        self.reload_config_if_needed()
        notes = set()
        for bank in self.config.get("banks", []):
            n = bank.get("note")
            if isinstance(n, int) and 0 <= n <= 127:
                notes.add(n)
        for stomp in self.config.get("stomps", []):
            n = stomp.get("note")
            if isinstance(n, int) and 0 <= n <= 127:
                notes.add(n)
        return sorted(notes)

    def handle_midi_bytes(self, midi_bytes: Tuple[int, ...], song: Any) -> bool:
        """Processes raw MIDI bytes from Ableton. Returns True if an action ran."""
        if not midi_bytes or len(midi_bytes) < 3:
            return False

        status, note, velocity = midi_bytes[0], midi_bytes[1], midi_bytes[2]
        msg_type = status & 0xF0
        channel = (status & 0x0F) + 1

        # Strictly ignore Note Off (0x80) and Note On with velocity 0.
        if msg_type != 0x90 or velocity == 0:
            return False

        self.reload_config_if_needed()

        cfg_channel = int(self.config.get("midi_channel", 0) or 0)
        if cfg_channel != 0 and channel != cfg_channel:
            return False

        mode = str(self.config.get("mode", "hybrid"))

        if mode in ("hybrid", "bank_only"):
            for bank in self.config.get("banks", []):
                if int(bank.get("note", -1)) == note:
                    return self._trigger_bank(bank, song)

        if mode in ("hybrid", "stomp_only"):
            for stomp in self.config.get("stomps", []):
                if int(stomp.get("note", -1)) == note:
                    return self._trigger_stomp(stomp, song)

        return False

    def _find_guitar_rack(self, song: Any) -> Tuple[Optional[Any], Optional[Any], int]:
        """Returns (track, rack_device, device_index) for the target Audio Effect Rack."""
        rack_name = str(self.config.get("rack_name", "KeyPedal")).strip().lower()
        candidates: List[Any] = []

        selected = getattr(getattr(song, "view", None), "selected_track", None)
        if selected is not None:
            candidates.append(selected)
        for track in getattr(song, "tracks", []):
            if track not in candidates:
                candidates.append(track)

        for track in candidates:
            devices = list(getattr(track, "devices", []))
            for idx, device in enumerate(devices):
                if getattr(device, "can_have_chains", False):
                    dev_name = getattr(device, "name", "").lower()
                    if rack_name and rack_name in dev_name:
                        return track, device, idx
        return None, None, -1

    def _trigger_bank(self, bank: Dict[str, Any], song: Any) -> bool:
        target_mode = str(self.config.get("target_mode", "rack"))
        if target_mode == "multi_track":
            return self._trigger_multi_track_bank(bank, song)
        return self._trigger_rack_bank(bank, song)

    def _trigger_rack_bank(self, bank: Dict[str, Any], song: Any) -> bool:
        _track, rack, _rack_idx = self._find_guitar_rack(song)
        if rack is None:
            self._show_message(f"KeyPedal: Rack '{self.config.get('rack_name', 'KeyPedal')}' not found")
            return False

        chain_index = int(bank.get("chain_index", 0))
        chains = list(getattr(rack, "chains", []))
        if chain_index < 0 or chain_index >= len(chains):
            self._show_message(f"KeyPedal: No chain at index {chain_index}")
            return False

        selector = _find_param(rack, "Chain Selector")
        if selector is not None:
            min_val = getattr(selector, "min", 0.0)
            max_val = getattr(selector, "max", 127.0)
            selector.value = float(max(min(chain_index, max_val), min_val))

        if bool(self.config.get("cpu_saver", True)):
            for i, chain in enumerate(chains):
                is_active = i == chain_index
                for dev in getattr(chain, "devices", []):
                    _set_device_active(dev, is_active)

        label = self._resolve_bank_label(bank, chains[chain_index])
        self._show_message(f"KeyPedal: {label}")
        return True

    def _resolve_bank_label(self, bank: Dict[str, Any], chain: Any) -> str:
        if bool(self.config.get("auto_sync", True)):
            chain_name = str(getattr(chain, "name", "")).strip()
            if chain_name:
                return chain_name
        return str(bank.get("name", f"Bank {bank.get('chain_index', 0) + 1}"))

    def _trigger_multi_track_bank(self, bank: Dict[str, Any], song: Any) -> bool:
        tracks = list(getattr(song, "tracks", []))
        bank_list = self.config.get("banks", [])

        # Collect track objects mapped to bank slots.
        slot_tracks: List[Tuple[Dict[str, Any], Optional[Any]]] = []
        for entry in bank_list:
            matched = self._find_track_for_bank(entry, tracks)
            slot_tracks.append((entry, matched))

        target_track = self._find_track_for_bank(bank, tracks)
        if target_track is None:
            name = bank.get("track_name") or f"[{int(bank.get('chain_index', 0)) + 1}]"
            self._show_message(f"KeyPedal: Track '{name}' not found")
            return False

        for _entry, tr in slot_tracks:
            if tr is not None:
                tr.mute = tr is not target_track

        label = getattr(target_track, "name", None) or bank.get("name", "Track")
        self._show_message(f"KeyPedal: {label}")
        return True

    def _find_track_for_bank(self, bank: Dict[str, Any], tracks: List[Any]) -> Optional[Any]:
        explicit_name = str(bank.get("track_name", "")).strip().lower()
        if explicit_name:
            for track in tracks:
                if getattr(track, "name", "").strip().lower() == explicit_name:
                    return track
            for track in tracks:
                if explicit_name in getattr(track, "name", "").lower():
                    return track
            return None

        prefix = f"[{int(bank.get('chain_index', 0)) + 1}]"
        for track in tracks:
            if getattr(track, "name", "").strip().startswith(prefix):
                return track
        return None

    def _trigger_stomp(self, stomp: Dict[str, Any], song: Any) -> bool:
        track, _rack, rack_idx = self._find_guitar_rack(song)
        if track is None:
            track = getattr(getattr(song, "view", None), "selected_track", None)
        if track is None:
            self._show_message("KeyPedal: No target track found")
            return False

        devices = list(getattr(track, "devices", []))
        target_device = None
        explicit_name = str(stomp.get("device_name", "")).strip().lower()

        if explicit_name:
            for dev in devices:
                if explicit_name in getattr(dev, "name", "").lower():
                    target_device = dev
                    break
        else:
            start = (rack_idx + 1) if rack_idx >= 0 else 0
            post_devices = devices[start:]
            dev_idx = int(stomp.get("device_index", 0))
            if 0 <= dev_idx < len(post_devices):
                target_device = post_devices[dev_idx]

        if target_device is None:
            self._show_message(f"KeyPedal: Stomp '{stomp.get('name', '?')}' not found")
            return False

        new_state = not _is_device_active(target_device)
        if not _set_device_active(target_device, new_state):
            return False

        dev_name = (
            getattr(target_device, "name", None)
            if bool(self.config.get("auto_sync", True))
            else stomp.get("name")
        ) or stomp.get("name", "Stomp")
        self._show_message(f"KeyPedal: {dev_name} {'ON' if new_state else 'OFF'}")
        return True
