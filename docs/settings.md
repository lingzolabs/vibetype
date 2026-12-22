# 文本处理设置 / Text-processing settings

文本增强默认关闭。基础标点及空格规范化、URL / 邮箱 / 路径 / 代码保护仍然启用。
CLI、IBus、Fcitx5 共用同一份后端配置，不会因前端不同而改变文本处理规则。

## 打开界面

- 应用菜单中的 **Vibetype 设置**，或运行 `vibetype-settings`。
- CLI：`vibetype-cli --settings`。
- IBus：`vibetype-ibus --setup` 中点击 **文本处理设置**。
- Fcitx5：Vibetype 配置页的 **Text Processing (shared backend settings)** 配置按钮。
- 自定义后端 socket：`vibetype-settings --socket /path/to/vibetype.sock`；仅影响预览连接。
- 源码运行：`python3 frontend/settings/vibetype_settings_app.py`。

界面需要 GTK3 和 PyGObject：Debian/Ubuntu 可安装 `python3-gi gir1.2-gtk-3.0`，Arch 可安装 `python-gobject gtk3`。缺少图形依赖不会影响普通 CLI 录音及后端运行，可继续编辑 JSON 文件。

## 开关与预览

先勾选“启用文本增强”，再选择填充词清理、白名单去重、明确改口修复、术语纠正。
各子项的选择会在总开关关闭时保留，但不会执行。

输入一句话后点击“预览处理结果”，由运行中的后端使用**当前未保存的选项和词典**处理；预览不会录音、创建识别会话、修改运行中的设置或向应用提交文本。
旧版或未启动的后端无法预览，但仍可保存配置。预览文本最多 16384 UTF-8 字节，配置最多 65536 序列化 JSON 字节。

## 自定义术语词典

展开“高级：自定义术语词典”，填写 JSON 数组：

```json
[
  {"canonical": "Vibetype", "aliases": ["维布泰普", "vibe type"]}
]
```

用户条目优先于内置词典。留空恢复内置词典，`[]` 清空所有术语映射。URL、代码等受保护内容不参与术语替换。
“恢复默认开关”只重置开关，不会删除自定义词典。

## 保存与生效

配置文件：`${XDG_CONFIG_HOME:-$HOME/.config}/vibetype/text-processing.json`。
界面保留已有的自定义填充词、去重白名单、保护规则和未知字段，使用临时文件加原子替换保存。无效 JSON 不会被静默覆盖。

**保存不会立即影响运行中的后端，也不会自动重启服务。** 请结束当前录音后手动执行：

```bash
systemctl --user restart vibetype-backend.service
```

如后端由命令行启动，请退出后重新启动。

手动启用的最小配置：

```json
{"enabled": true}
```

关闭总开关：`{"enabled": false}`。即使子项设为 `true`，总开关关闭时也不执行文本增强。

## Verification

```bash
ctest --test-dir build --output-on-failure
```

GTK interaction tests require GTK3 and a display; they are skipped in environments without them. Settings persistence tests and fake-backend preview integration tests do not require a display, microphone, or ASR model.
