"""Shared, opt-in text-processing settings and GTK3 editor.

Persistence and validation do not import GTK, so CLI installs remain usable
without a graphical environment. All text transformations stay in the backend.
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import threading

from vibetype_client import JsonRpcClient, default_socket_path

SECTIONS = ("filler_removal", "repeat_removal", "self_repair", "alias_correction")
DEFAULT_SWITCHES = {"enabled": False, **dict.fromkeys(SECTIONS, True)}
LABELS = {
    "filler_removal": "清理填充词（嗯、呃、um、uh）",
    "repeat_removal": "去除白名单内的相邻重复",
    "self_repair": "修复明确改口（如周四，不对，周五）",
    "alias_correction": "纠正术语写法（如 github → GitHub）",
}


def config_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "vibetype" / "text-processing.json"


def validate_config(doc: dict) -> None:
    if not isinstance(doc, dict):
        raise ValueError("配置必须是 JSON 对象，原文件未修改。")
    if "enabled" in doc and not isinstance(doc["enabled"], bool):
        raise ValueError("enabled 必须是布尔值。")
    for section in SECTIONS:
        if section not in doc:
            continue
        value = doc[section]
        if not isinstance(value, dict):
            raise ValueError(f"{section} 必须是 JSON 对象。")
        if "enabled" in value and not isinstance(value["enabled"], bool):
            raise ValueError(f"{section}.enabled 必须是布尔值。")


def load_config(path: Path | None = None) -> dict:
    path = path if path is not None else config_path()
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    validate_config(doc)
    return doc


def builtin_switches() -> dict:
    """Read packaged switches when available; match backend fallback otherwise."""
    override = os.environ.get("VIBETYPE_DATA_DIR")
    candidates = [Path(override)] if override else [
        Path(__file__).resolve().parent.parent,
        Path(__file__).resolve().parents[2] / "data",
        Path("/usr/share/vibetype"),
    ]
    for directory in candidates:
        path = directory / "text-processing.json"
        if path.is_file():
            try:
                return switch_values(load_config(path), DEFAULT_SWITCHES)
            except (OSError, ValueError):
                return dict(DEFAULT_SWITCHES)
    return dict(DEFAULT_SWITCHES)


def switch_values(doc: dict, defaults: dict | None = None) -> dict:
    validate_config(doc)
    result = dict(DEFAULT_SWITCHES if defaults is None else defaults)
    result["enabled"] = doc.get("enabled", result["enabled"])
    for section in SECTIONS:
        result[section] = doc.get(section, {}).get("enabled", result[section])
    return result


def parse_aliases(text: str) -> list | None:
    # Blank restores builtins; [] explicitly disables the entire dictionary.
    if not text.strip():
        return None
    entries = json.loads(text)
    if not isinstance(entries, list):
        raise ValueError("自定义词典必须是 JSON 数组。")
    for entry in entries:
        if (not isinstance(entry, dict)
                or not isinstance(entry.get("canonical"), str)
                or not entry["canonical"].strip()
                or not isinstance(entry.get("aliases"), list)
                or not entry["aliases"]
                or any(not isinstance(a, str) or not a.strip() for a in entry["aliases"])):
            raise ValueError('词典条目需要非空 canonical 和 aliases，例如 '
                             '[{"canonical":"Vibetype","aliases":["维布泰普"]}]')
    return entries


def updated_config(doc: dict, switches: dict, alias_text: str | None = None) -> dict:
    validate_config(doc)
    result = copy.deepcopy(doc)
    for key in DEFAULT_SWITCHES:
        if not isinstance(switches.get(key), bool):
            raise ValueError(f"{key} 必须是布尔值。")
    result["enabled"] = switches["enabled"]
    for section in SECTIONS:
        result.setdefault(section, {})["enabled"] = switches[section]
    # None means unchanged: retain aliases even if another editor updated them.
    if alias_text is not None:
        entries = parse_aliases(alias_text)
        if entries is None:
            result.pop("aliases", None)
        else:
            result["aliases"] = entries
    return result


def save_settings(path: Path, switches: dict, alias_text: str | None = None) -> dict:
    doc = updated_config(load_config(path), switches, alias_text)
    content = json.dumps(doc, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".text-processing-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return doc


def preview_text(socket_path: str, text: str, config: dict) -> str:
    client = JsonRpcClient(socket_path)
    try:
        result = client.call("vibetype.previewText", {"text": text, "config": config}, timeout=5)
        return result["text"]
    finally:
        client.close()


def create_settings_window(Gtk, GLib, socket_path: str, parent=None):
    path = config_path()
    doc = load_config(path)
    defaults = builtin_switches()
    values = switch_values(doc, defaults)
    window = Gtk.Window(title="Vibetype 文本处理设置")
    window.set_default_size(620, 660)
    window.set_border_width(16)
    if parent is not None:
        window.set_transient_for(parent)
        window.set_destroy_with_parent(True)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    page = Gtk.ScrolledWindow()
    page.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    page.add(box)
    window.add(page)

    def label(text):
        widget = Gtk.Label(label=text)
        widget.set_xalign(0)
        widget.set_line_wrap(True)
        box.pack_start(widget, False, False, 0)
        return widget

    label("基础标点规范化始终保留，URL / 代码保护默认开启。\n文本增强可能改变原意，默认关闭；设置对 CLI、IBus、Fcitx5 共同生效。")
    master = Gtk.CheckButton(label="启用文本增强")
    master.set_active(values["enabled"])
    box.pack_start(master, False, False, 0)
    options = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
    options.set_margin_start(20)
    box.pack_start(options, False, False, 0)
    toggles = {}
    for key in SECTIONS:
        toggle = Gtk.CheckButton(label=LABELS[key])
        toggle.set_active(values[key])
        options.pack_start(toggle, False, False, 0)
        toggles[key] = toggle
    options.set_sensitive(master.get_active())

    def text_view(height, editable=True):
        view = Gtk.TextView()
        view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        view.set_monospace(True)
        view.set_editable(editable)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(height)
        scroll.add(view)
        return scroll, view.get_buffer()

    advanced = Gtk.Expander(label="高级：自定义术语词典")
    advanced_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
    advanced.add(advanced_box)
    hint = Gtk.Label(label='JSON 数组，例如 [{"canonical":"Vibetype","aliases":["维布泰普"]}]\n留空使用内置词典；[] 清空全部术语。其他已有配置不会被删除。')
    hint.set_xalign(0)
    hint.set_line_wrap(True)
    advanced_box.pack_start(hint, False, False, 0)
    scroll, aliases = text_view(110)
    advanced_box.pack_start(scroll, True, True, 0)
    original_aliases = json.dumps(doc["aliases"], ensure_ascii=False, indent=2) if "aliases" in doc else ""
    aliases.set_text(original_aliases)
    box.pack_start(advanced, False, False, 0)
    label("效果预览（使用当前未保存的选项，不录音、不提交文字）")
    scroll, source = text_view(75)
    source.set_text("嗯，今天今天用github。")
    box.pack_start(scroll, True, True, 0)
    preview = Gtk.Button(label="预览处理结果")
    box.pack_start(preview, False, False, 0)
    scroll, output = text_view(75, editable=False)
    box.pack_start(scroll, True, True, 0)
    status = label("预览需要运行中的新版后端；保存设置不需要连接后端。")
    label(f"配置文件：{path}\n保存后需重启后端：systemctl --user restart vibetype-backend.service\n请先结束录音，再手动重启服务。")
    buttons = Gtk.ButtonBox(orientation=Gtk.Orientation.HORIZONTAL)
    buttons.set_layout(Gtk.ButtonBoxStyle.END)
    box.pack_start(buttons, False, False, 0)
    restore = Gtk.Button(label="恢复默认开关")
    close = Gtk.Button(label="关闭")
    save = Gtk.Button(label="保存")
    for button in (restore, close, save):
        buttons.add(button)

    state = {"alive": True, "revision": 0}

    def buffer_text(buffer):
        return buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), True)

    def selections():
        return {"enabled": master.get_active(), **{key: item.get_active() for key, item in toggles.items()}}

    def alias_change():
        text = buffer_text(aliases)
        return None if text == original_aliases else text

    def invalidate(*_args):
        state["revision"] += 1
        output.set_text("")
        options.set_sensitive(master.get_active())
        status.set_text("选项已更改，点击预览查看当前效果。")

    def on_save(_button):
        nonlocal original_aliases
        try:
            saved = save_settings(path, selections(), alias_change())
            original_aliases = json.dumps(saved["aliases"], ensure_ascii=False, indent=2) if "aliases" in saved else ""
            aliases.set_text(original_aliases)
            status.set_text("已保存。请结束录音后手动重启后端，设置才会生效。")
        except (OSError, ValueError) as exc:
            status.set_text(f"保存失败，未覆盖原配置：{exc}")

    def on_restore(_button):
        # Only reset switches, never discard the user's custom dictionary.
        master.set_active(DEFAULT_SWITCHES["enabled"])
        for key, toggle in toggles.items():
            toggle.set_active(DEFAULT_SWITCHES[key])
        invalidate()

    def on_preview(_button):
        try:
            candidate = updated_config(load_config(path), selections(), alias_change())
            text = buffer_text(source)
        except (OSError, ValueError) as exc:
            status.set_text(f"预览失败：{exc}")
            return
        revision = state["revision"]
        preview.set_sensitive(False)
        status.set_text("正在预览…")

        def complete(result, error):
            if not state["alive"]:
                return False
            preview.set_sensitive(True)
            if revision == state["revision"]:
                output.set_text(result)
                status.set_text(f"预览失败（请确认新版后端已运行）：{error}" if error else "预览完成，尚未保存或提交文字。")
            return False

        def worker():
            try:
                result = preview_text(socket_path, text, candidate)
                GLib.idle_add(complete, result, None)
            except Exception as exc:
                GLib.idle_add(complete, "", str(exc))
        threading.Thread(target=worker, daemon=True, name="vibetype-preview").start()

    def on_destroy(*_args):
        state["alive"] = False

    master.connect("toggled", invalidate)
    for toggle in toggles.values():
        toggle.connect("toggled", invalidate)
    source.connect("changed", invalidate)
    aliases.connect("changed", invalidate)
    restore.connect("clicked", on_restore)
    save.connect("clicked", on_save)
    close.connect("clicked", lambda _button: window.destroy())
    preview.connect("clicked", on_preview)
    window.connect("destroy", on_destroy)
    return window


def show_settings(socket_path: str | None = None, parent=None):
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import GLib, Gtk
    return create_settings_window(Gtk, GLib, socket_path or default_socket_path(), parent)


def run_settings(socket_path: str | None = None) -> int:
    try:
        window = show_settings(socket_path)
        from gi.repository import Gtk
        window.connect("destroy", Gtk.main_quit)
        window.show_all()
        Gtk.main()
        return 0
    except Exception as exc:
        print(f"无法打开设置界面：{exc}\n需要 GTK3 / PyGObject；也可手动编辑 {config_path()}", file=sys.stderr)
        return 1
