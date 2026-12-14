"""Ableton Live MIDI Remote Script entry point for KeyPedal v2."""

from .KeyPedalControlSurface import KeyPedalControlSurface


def create_instance(c_instance):
    return KeyPedalControlSurface(c_instance)
