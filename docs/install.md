# Install and Run

## Install from source

Build the backend, tests, and any detected Fcitx5 addon:

```bash
cmake -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr
cmake --build build -j$(nproc)
ctest --test-dir build --output-on-failure
```

Install **one** standalone variant, not all components together:

```bash
sudo cmake --install build --component cli
# Or: --component ibus
# Or: --component fcitx5 (requires the Fcitx5 addon to have been built)
```

Each variant includes the backend, CLI, shared settings tool, Python modules, user service, text-processing data, and core documentation. The IBus and Fcitx5 variants additionally include their respective frontend. Fcitx5 uses a native C++ addon, not a Python recording helper.

For a personal install, configure with `-DCMAKE_INSTALL_PREFIX="$HOME/.local"`, omit `sudo`, copy the service to `~/.config/systemd/user`, and change its `ExecStart` to `%h/.local/bin/vibetype-backend`.

The shared GUI needs GTK3/PyGObject; the CLI and backend do not. See [settings](settings.md) for dependencies and configuration.

## Build packages

Generate standalone Debian and tar packages with CPack; RPM packages are also generated when `rpmbuild` is available:

```bash
cmake -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr
cmake --build build --target package -j$(nproc)
```

The version is taken from Git tags. Outputs include:

```text
build/vibetype-<version>-<arch>.tar.gz
build/vibetype-ibus-<version>-<arch>.tar.gz
build/vibetype-fcitx5-<version>-<arch>.tar.gz

build/vibetype_<version>_<arch>.deb
build/vibetype-ibus_<version>_<arch>.deb
build/vibetype-fcitx5_<version>_<arch>.deb

build/vibetype-<version>-<release>.<arch>.rpm
build/vibetype-ibus-<version>-<release>.<arch>.rpm
build/vibetype-fcitx5-<version>-<release>.<arch>.rpm
```

These package variants are mutually exclusive; each contains its own backend/runtime files. Select exactly one artifact, using its actual filename:

```bash
sudo apt install ./build/vibetype_<version>_<arch>.deb
# Or install the selected IBus/Fcitx5 .deb instead.

sudo dnf install ./build/<selected-package>.rpm
```

For tar packages, select exactly one variant (the core-package glob below deliberately excludes IBus/Fcitx5):

```bash
tar -tf build/vibetype-[0-9]*.tar.gz
sudo tar -C / -xzf build/vibetype-[0-9]*.tar.gz
# IBus alternative: sudo tar -C / -xzf build/vibetype-ibus-*.tar.gz
# Fcitx5 alternative: sudo tar -C / -xzf build/vibetype-fcitx5-*.tar.gz
```

If several versions are present, use the exact filename rather than a glob. Tar archives do not install dependencies automatically.

## Enable the systemd user service

If the installed service is not in your active user unit search path, copy it manually:

```bash
mkdir -p ~/.config/systemd/user
cp packaging/systemd/vibetype-backend.service ~/.config/systemd/user/
```

Enable and start the backend:

```bash
systemctl --user daemon-reload
systemctl --user enable --now vibetype-backend.service
journalctl --user -u vibetype-backend.service -f
```

## Model location

Default model:

```text
${XDG_CONFIG_HOME:-$HOME/.config}/vibetype/models/sensevoice-small-q8.gguf
```

If it is missing, the backend still starts its JSON-RPC socket and downloads the model in the background. Frontends use `vibetype.modelStatus` / `vibetype.modelStatusChanged` to report progress and must wait for model readiness before recording. Only `vibetype.finalResult` is committed to applications.

Override the model path or URL:

```bash
vibetype-backend \
  --model ~/.config/vibetype/models/sensevoice-small-q8.gguf \
  --model-url https://huggingface.co/FunAudioLLM/SenseVoiceSmall-GGUF/resolve/main/sensevoice-small-q8.gguf
```

## Frontends and settings

- **CLI**: run `vibetype-cli`; default delivery copies to the clipboard for manual paste. See [CLI usage](cli.md).
- **IBus**: the IBus variant installs `/usr/bin/vibetype-ibus` and `/usr/share/ibus/component/vibetype.xml`. Run `ibus restart`, then add Vibetype in IBus settings. Frontend configuration is in `${XDG_CONFIG_HOME:-$HOME/.config}/vibetype/ibus.conf`; open it with `vibetype-ibus --setup`. See [IBus](ibus-frontend.md).
- **Fcitx5**: the Fcitx5 variant installs `vibetype.so` under the configured Fcitx5 library directory plus addon/input-method metadata under `share/fcitx5/`. Run `fcitx5 -rd`, then add Vibetype in Fcitx5 settings. See [Fcitx5](fcitx5-frontend.md).
- **Shared text settings**: run `vibetype-settings` or `vibetype-cli --settings`. Enhancements are disabled by default; all frontends share `${XDG_CONFIG_HOME:-$HOME/.config}/vibetype/text-processing.json`. Save, finish recording, then restart the backend manually. See [settings](settings.md).
