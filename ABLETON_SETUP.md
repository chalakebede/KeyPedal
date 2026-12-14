# KeyPedal v2 — Ableton Live 12 Setup Guide

**100% Ableton-only · Zero Mac apps · Zero global hooks · Zero Accessibility permissions**

---

## 1. One-Time macOS IAC Driver Setup (30 seconds)
1. Open **Audio MIDI Setup** (`Cmd + Space` → type `Audio MIDI Setup`).
2. Menu bar: **Window → Show MIDI Studio**.
3. Double-click **IAC Driver**.
4. Check **Device is online** and click **Apply**.

---

## 2. Enable `KeyPedal` in Ableton Live 12 Suite
1. Open **Ableton Live 12 Suite → Settings (`Cmd + ,`) → Link, Tempo & MIDI**.
2. Under **Control Surface**, select **`KeyPedal`**.
3. Under **Input**, select **`IAC Driver (Bus 1)`**.
4. Leave **Output** as `None`.

---

## 3. Set Up Your Session Tracks

### Track 1: `KeyPedal Input` (MIDI Track)
- **MIDI From**: `Computer Keyboard`
- **Monitor**: `In`
- **MIDI To**: `IAC Driver (Bus 1)`

### Track 2: `Guitar DI` (Audio Track — optional clean recording)
- **Audio From**: `Ext. In` (your guitar input channel)
- **Monitor**: `Off`

### Track 3: `Guitar Live Rig` (Audio Track)
- **Audio From**: `Ext. In` (your guitar input channel)
- **Monitor**: `In`
- **Low Latency**: Set Buffer Size to `64` or `128` samples, and enable **Options → Reduce Latency when Monitoring**.
- Drop an **Audio Effect Rack** on Track 3 and rename the rack to **`KeyPedal`** (`Cmd + R`).
- Add one Chain per plugin/effect inside the Rack:
  - Chain 0: Clean (EQ / Comp)
  - Chain 1: **AmpliTube**
  - Chain 2: **Neural DSP**
  - Chain 3: **Guitar Rig 7**
  - Chain 4: **Ableton FX**
- Open the **Chain Select Editor** (`Chain` button) and place each chain's blue zone bar on its single index (`0`, `1`, `2`, `3`, `4`).
- *(Optional)* Drop **post-rack stompboxes** (Overdrive, Chorus, Delay, Reverb) *after* the `KeyPedal` Rack.

---

## 4. Play!
Press **`M`** inside Ableton Live to turn the **Computer MIDI Keyboard** ON (default octave `C3`):
- **Bank Keys (Exclusive Rig Switch)**: `A`, `S`, `D`, `F`, `G`, `H`, `J`, `K`, `L`
- **Stompbox Keys (Toggle On/Off)**: `W`, `E`, `T`, `Y`, `U`, `O`
- Watch Ableton's bottom status bar confirm every switch (e.g., `KeyPedal: Neural DSP`).
- Press **`M`** again to turn pedalboard mode OFF so your keyboard types normally in Ableton.

---

## 5. Customize Anytime
Run this command in Terminal:
```bash
keypedal
```
It opens `configurator.html` in your browser—no background process! Customize modes (`Hybrid` / `Bank Only` / `Stomp Only`), `Rack` vs `Multi-Track` mode, `CPU Auto-Bypass`, custom keys, labels, and profiles, then save `config.json` into:
```
~/Music/Ableton/User Library/Remote Scripts/KeyPedal/config.json
```
Ableton Live hot-reloads `config.json` on the very next key press (no restart needed).
