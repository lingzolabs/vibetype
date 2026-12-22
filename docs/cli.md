# Vibetype CLI

`vibetype-cli` records from an ALSA input device, sends live WAV segments to `vibetype-backend`, waits for `vibetype.finalResult`, then inputs the final text. If no device is specified, it uses ALSA `default`.

## Shared text-processing settings

Run `vibetype-cli --settings` (or `vibetype-settings`) to open the GTK3 editor. Enhancements are opt-in; punctuation normalization and content protection remain enabled. Preview uses the backend without recording. Save, finish recording, then restart the backend manually. See [settings](settings.md).

## Start backend

For protocol testing:

```bash
./build/bin/vibetype-backend --fake-asr -s /tmp/vibetype.sock
```

For real ASR:

```bash
./build/bin/vibetype-backend \
  -s /tmp/vibetype.sock \
  --model /path/to/sensevoice-small-q8.gguf \
  -t 4
```

## Record until Ctrl+C

```bash
./frontend/cli/vibetype_cli.py \
  --socket /tmp/vibetype.sock \
  --segment-seconds 5 \
  --input-method stdout \
  --print-final
```

The CLI reads raw PCM from ALSA:

```bash
arecord -D default -f S16_LE -r 16000 -c 1 -t raw
```

List available ALSA devices:

```bash
vibetype-cli --list-audio-devices
```

Use a specific sound card / PCM device:

```bash
vibetype-cli --audio-device plughw:1,0
vibetype-cli --audio-device hw:1,0
vibetype-cli --audio-device default
```

It writes 16 kHz mono PCM16 WAV segments under `${XDG_RUNTIME_DIR}/vibetype/<session>/`, sends each segment as it is completed, and finalizes on Ctrl+C.

## Record fixed duration

```bash
./frontend/cli/vibetype_cli.py \
  --socket /tmp/vibetype.sock \
  --audio-device default \
  --duration 8 \
  --segment-seconds 4 \
  --input-method stdout
```

## Hold a key to record

Use evdev key events: press the key to start one independent recognition, release it to stop audio capture, finalize that recognition, and output only that result. Press the key again for a new independent recognition. The CLI does not read the sound card while the key is released.

```bash
./frontend/cli/vibetype_cli.py \
  --socket /tmp/vibetype.sock \
  --audio-device plughw:1,0 \
  --hold-key F12 \
  --segment-seconds 5 \
  --input-method auto
```

If the default scan cannot read input devices, specify the keyboard event device:

```bash
./frontend/cli/vibetype_cli.py \
  --socket /tmp/vibetype.sock \
  --hold-key KEY_F12 \
  --input-device /dev/input/eventX
```

Notes:

- `--key-backend auto` tries terminal key handling first, then evdev. Explicit `--key-backend evdev` needs permission to read the keyboard event device (for example via the `input` group).
- Supported names include `F12`, `KEY_F12`, `SPACE`, `RIGHTCTRL`, `LEFTCTRL`, or a numeric evdev key code such as `88`.
- Each press/release pair is a separate backend session; results are not accumulated across presses.

## Deliver final text

The default `auto` method copies final text to the clipboard for manual paste. It does not simulate typing or send Ctrl+V automatically.

```bash
vibetype-cli --input-method auto
```

Clipboard selection tries `wl-copy` first, then `xclip`. If neither can copy the text, output falls back to stdout.

Use an explicit method when needed:

```bash
vibetype-cli --input-method auto       # clipboard, or stdout fallback
vibetype-cli --input-method clipboard  # clipboard, or stdout fallback with a warning
vibetype-cli --input-method stdout
```

Notes:

- With `auto` / `clipboard`, paste in the target application manually (for example with Ctrl+V).
- `paste` is not a supported `--input-method` value.
- `stdout` avoids clipboard dependencies and is suitable for deterministic tests.
