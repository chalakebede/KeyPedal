"""Unit tests for KeyPedal v2 pure switching logic."""

import json
import os
import sys
import tempfile
import unittest

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from keypedal_engine import KeyPedalEngine


class FakeParam:
    def __init__(self, name, value=0.0, min_val=0.0, max_val=127.0):
        self.name = name
        self.value = value
        self.min = min_val
        self.max = max_val


class FakeDevice:
    def __init__(self, name, can_have_chains=False, chains=None, active=True):
        self.name = name
        self.can_have_chains = can_have_chains
        self.chains = chains or []
        self.parameters = [FakeParam("Device On", 1.0 if active else 0.0, 0.0, 1.0)]
        if can_have_chains:
            self.parameters.append(FakeParam("Chain Selector", 0.0, 0.0, 127.0))


class FakeChain:
    def __init__(self, name, devices):
        self.name = name
        self.devices = devices


class FakeTrack:
    def __init__(self, name, devices=None):
        self.name = name
        self.devices = devices or []
        self.mute = False


class FakeView:
    def __init__(self, selected_track):
        self.selected_track = selected_track


class FakeSong:
    def __init__(self, tracks, selected_track=None):
        self.tracks = tracks
        self.view = FakeView(selected_track or tracks[0])


class TestKeyPedalEngine(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.config_path = os.path.join(self.tmpdir.name, "config.json")
        self.messages = []

        self.c0_dev = FakeDevice("Clean Amp")
        self.c1_dev = FakeDevice("AmpliTube")
        self.c2_dev = FakeDevice("Neural DSP")
        self.rack = FakeDevice(
            "KeyPedal",
            can_have_chains=True,
            chains=[
                FakeChain("Clean", [self.c0_dev]),
                FakeChain("AmpliTube", [self.c1_dev]),
                FakeChain("Neural DSP", [self.c2_dev]),
            ],
        )
        self.stomp0 = FakeDevice("Overdrive", active=False)
        self.stomp1 = FakeDevice("Delay", active=False)
        self.guitar_track = FakeTrack("Guitar Live Rig", [self.rack, self.stomp0, self.stomp1])
        self.song = FakeSong([self.guitar_track])
        self.engine = KeyPedalEngine(
            config_path=self.config_path,
            show_message=self.messages.append,
        )

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_rack_bank_switch_and_cpu_saver(self):
        # Note 64 = "D" -> chain index 2 (Neural DSP)
        handled = self.engine.handle_midi_bytes((0x90, 64, 100), self.song)
        self.assertTrue(handled)

        selector = [p for p in self.rack.parameters if p.name == "Chain Selector"][0]
        self.assertEqual(selector.value, 2.0)
        self.assertEqual(self.c0_dev.parameters[0].value, 0.0)
        self.assertEqual(self.c1_dev.parameters[0].value, 0.0)
        self.assertEqual(self.c2_dev.parameters[0].value, 1.0)
        self.assertEqual(self.messages[-1], "KeyPedal: Neural DSP")

    def test_note_off_and_zero_velocity_ignored(self):
        self.assertFalse(self.engine.handle_midi_bytes((0x80, 64, 0), self.song))
        self.assertFalse(self.engine.handle_midi_bytes((0x90, 64, 0), self.song))
        self.assertEqual(self.messages, [])

    def test_stompbox_toggles_independently(self):
        # Note 61 = "W" -> stomp 0 (Overdrive)
        self.assertTrue(self.engine.handle_midi_bytes((0x90, 61, 100), self.song))
        self.assertEqual(self.stomp0.parameters[0].value, 1.0)
        self.assertEqual(self.messages[-1], "KeyPedal: Overdrive ON")

        self.assertTrue(self.engine.handle_midi_bytes((0x90, 61, 100), self.song))
        self.assertEqual(self.stomp0.parameters[0].value, 0.0)
        self.assertEqual(self.messages[-1], "KeyPedal: Overdrive OFF")

    def test_multi_track_mode(self):
        t1 = FakeTrack("[1] Clean")
        t2 = FakeTrack("[2] AmpliTube")
        t3 = FakeTrack("[3] Neural DSP")
        song = FakeSong([t1, t2, t3])

        cfg = dict(self.engine.config)
        cfg["target_mode"] = "multi_track"
        with open(self.config_path, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh)

        # Note 62 = "S" -> bank index 1 ([2] AmpliTube)
        self.assertTrue(self.engine.handle_midi_bytes((0x90, 62, 100), song))
        self.assertTrue(t1.mute)
        self.assertFalse(t2.mute)
        self.assertTrue(t3.mute)
        self.assertEqual(self.messages[-1], "KeyPedal: [2] AmpliTube")

    def test_mode_filtering_and_hot_reload(self):
        cfg = dict(self.engine.config)
        cfg["mode"] = "bank_only"
        with open(self.config_path, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh)

        # Stomp note 61 should be ignored in bank_only mode
        self.assertFalse(self.engine.handle_midi_bytes((0x90, 61, 100), self.song))
        # Bank note 62 should still work
        self.assertTrue(self.engine.handle_midi_bytes((0x90, 62, 100), self.song))


if __name__ == "__main__":
    unittest.main()
