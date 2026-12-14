"""Ableton Live 12 Control Surface wrapper for KeyPedal v2."""

from __future__ import annotations

import os
import Live
from _Framework.ControlSurface import ControlSurface

from .keypedal_engine import KeyPedalEngine


class KeyPedalControlSurface(ControlSurface):
    def __init__(self, c_instance):
        super().__init__(c_instance)
        config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
        self._engine = KeyPedalEngine(
            config_path=config_path,
            show_message=self.show_message,
            log_message=self.log_message,
        )
        self.log_message("KeyPedal v2 loaded (Ableton-only, zero global hooks)")
        self.show_message("KeyPedal v2 ready — press M in Ableton to switch rigs")

    def build_midi_map(self, midi_map_handle):
        super().build_midi_map(midi_map_handle)
        notes = self._engine.monitored_notes()
        cfg_channel = int(self._engine.config.get("midi_channel", 0) or 0)
        channels = range(16) if cfg_channel == 0 else [max(0, min(15, cfg_channel - 1))]
        script_handle = self._c_instance.handle()

        for ch in channels:
            for note in notes:
                Live.MidiMap.forward_midi_note(script_handle, midi_map_handle, ch, note)

    def receive_midi(self, midi_bytes):
        handled = self._engine.handle_midi_bytes(tuple(midi_bytes), self.song())
        if not handled:
            super().receive_midi(midi_bytes)

    def disconnect(self):
        self.log_message("KeyPedal v2 disconnected")
        super().disconnect()
