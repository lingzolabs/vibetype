# Vibetype

[🇬🇧 English](README.en.md) | 🇨🇳 简体中文

Vibetype 是一个面向 Linux 的语音输入法项目，核心目标是：**本地、离线、快速、准确地把语音变成文字**。它使用 SenseVoice Small GGUF 模型在 CPU 上运行，通过 ALSA 采集麦克风音频，并通过 CLI / 输入法前端输出最终文本。

> 当前优先级：先重点打磨中文和英文识别效果，同时保留中英粤日韩混合识别能力。

## 特性亮点

- **本地离线 ASR**：模型下载完成后，语音识别在本机完成，音频不需要上传到云端。
- **无 GPU 依赖**：基于 `ggml` / `llama.cpp` 组件做 CPU 推理。
- **速度快，准确率好**：SenseVoiceSmall GGUF benchmark 参考数据约 **20× real-time** CPU 推理，Q8 runtime 普通话 **8.17% CER**。
- **多语言混合识别**：支持中文、英文、粤语、日语、韩语。
- **适合中英混说**：后端统一做标点规范化；含中文或日文时使用全角标点，纯英文、韩文使用半角标点。文本增强按需启用。
- **可选文本增强**：不依赖 LLM，默认关闭，可通过共用设置界面启用填充词清理、白名单去重、明确改口修复及术语纠正；URL/邮箱/路径/代码保护默认启用，不受增强总开关影响。
- **后端与前端解耦**：后端通过 Unix Socket + JSON-RPC 对外服务，使用 `xtils::IpcServer` 实现。
- **拆分包**：
  - `vibetype`：后端 + CLI + 共享 Python 代码 + systemd user service。
  - `vibetype-ibus`：IBus 前端插件包。
  - `vibetype-fcitx5`：Fcitx5 前端插件包。

## 前端状态

| 前端 | 状态 | 说明 |
| --- | --- | --- |
| CLI | 可用 | ALSA 录音、可选声卡、按键触发，复制结果后手动粘贴。 |
| IBus | 可用 | 只提交最终识别文本，partial 仅用于状态/预编辑展示。 |
| Fcitx5 | 可用 | 原生 C++ addon 直接连接后端，只提交最终识别文本。 |

## RTF 和准确率参考

默认目标模型是 **SenseVoiceSmall Q8 GGUF**。下面的数据来自上游和公开 benchmark，用来说明模型能力和大致性能，不代表每个麦克风、口音、桌面环境下都完全一致。Vibetype 当前重点是本地 CPU ASR，后续还会继续加入 VAD、识别效果优化和领域微调。

| 来源 / 设置 | 指标 | 结果 |
| --- | --- | --- |
| SenseVoice README | 延迟 | SenseVoice-Small 官方描述约 **70 ms 处理 10 s 音频**，约 **15× 快于 Whisper-Large**。 |
| SenseVoice llama.cpp / GGUF benchmark，普通话，CPU 8 线程，不含模型加载 | 速度 | SenseVoiceSmall 约 **20× real-time**，等价于 **RTF ≈ 0.05**。 |
| 同一 benchmark，184 条普通话音频，`normalize_zh` micro-CER | 准确率 | SenseVoiceSmall **7.81% CER** fp32 reference / **8.17% CER** Q8 runtime。 |
| 同一 benchmark，whisper.cpp 对比 | 准确率 | whisper.cpp base **31.33% CER**，small **22.12% CER**，large-v3-turbo **23.15% CER**。 |

说明：

- **CER/WER 越低越好**；**RTF 越低越快**。RTF 0.05 大约表示 1 秒计算可处理 20 秒音频。
- 上面 GGUF 普通话 benchmark 使用了 VAD 分段流程。Vibetype 当前后端还没有在 ASR 前接入 VAD，所以长音频、静音较多场景下的实际效果可能会不同；后续会补 native VAD。
- Vibetype 会优先优化 **中文和英文** 识别效果，后续计划做微调 / 领域适配，用来改善人名、术语、项目词、技术词汇、中英混说等场景。

参考：

- SenseVoice README：<https://github.com/FunAudioLLM/SenseVoice>
- GGUF CPU benchmark：<https://github.com/FunAudioLLM/SenseVoice/blob/main/runtime/llama.cpp/BENCHMARKS.md>

## 模型

默认模型路径：

```text
${XDG_CONFIG_HOME:-$HOME/.config}/vibetype/models/sensevoice-small-q8.gguf
```

如果模型不存在，后端会先启动 IPC socket，然后在后台下载模型，并通过 model status 通知前端当前状态。

模型与准确率参考：

- SenseVoice 项目：<https://github.com/FunAudioLLM/SenseVoice>
- SenseVoice Small GGUF：<https://huggingface.co/FunAudioLLM/SenseVoiceSmall-GGUF>
- 准确率对比参考：<https://www.funasr.com/en/blog/funasr-vs-whisper-benchmark.html>

## 构建

```bash
cmake -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr
cmake --build build --target package -j$(nproc)
```

CMake 会自动获取相关依赖：

- `xtils`：来自 <https://github.com/lingzolabs/xtils>
- `llama.cpp` / `ggml`：来自 source release zip

如果想使用系统已安装的 `xtils`：

```bash
cmake -B build -DVIBETYPE_USE_SYSTEM_XTILS=ON
```

## 包拆分

CPack 会生成互斥的独立包：

```text
vibetype-*.tar.gz
vibetype-ibus-*.tar.gz
vibetype-fcitx5-*.tar.gz

vibetype_*.deb
vibetype-ibus_*.deb
vibetype-fcitx5_*.deb

vibetype-*.rpm
vibetype-ibus-*.rpm
vibetype-fcitx5-*.rpm
```

这三个包是互斥的。每个包都是整包，都会自带 backend 和运行时文件。

安装一个 tar 包变体：

```bash
sudo tar -C / -xzf build/vibetype-[0-9]*.tar.gz
systemctl --user daemon-reload
systemctl --user enable --now vibetype-backend.service
```

安装 IBus / Fcitx5 变体：

```bash
sudo tar -C / -xzf build/vibetype-ibus-*.tar.gz
ibus restart

sudo tar -C / -xzf build/vibetype-fcitx5-*.tar.gz
fcitx5 -rd
```

在 RPM 系发行版上，安装对应的 `.rpm` 变体即可。

## CLI 用法

查看可用 ALSA 声卡：

```bash
vibetype-cli --list-audio-devices
```

使用默认麦克风录音，按 Ctrl+C 结束：

```bash
vibetype-cli --audio-device default --input-method auto
```

选择指定声卡：

```bash
vibetype-cli --audio-device plughw:1,0 --input-method auto
```

按键触发模式：每次按下到松开，是一次独立识别，只输出当次结果，不会累加。

```bash
vibetype-cli --hold-key F12 --audio-device default --input-method auto
```

`auto` 会把识别结果写入剪贴板，请在目标应用手动粘贴；剪贴板工具不可用时输出到终端。不模拟逐字按键，也不自动发送 Ctrl+V。

## 文本处理

Vibetype 后端内置确定性文本处理流水线，不依赖 LLM，保证 CLI/IBus/Fcitx5 前端输出一致：

### partial（实时预览）
- 沿用后端原有的标点及空格规范化，不执行新增的口语清理和术语纠正规则
- URL/邮箱/文件路径/版本号/内联代码/技术标识符内部逐字符保持不变

### final（最终提交）

默认只执行前两步；后四项增强需显式启用总开关（`"enabled": true`）。

1. 受保护片段检测（URL、邮箱、文件路径、CLI 选项、版本号、反引号代码、含点技术标识符）
2. 标点规范化（不修改受保护片段）
3. 口语填充词清理：句首或标点边界的“嗯”/“呃”/“um”/“uh”
4. 配置白名单内的相邻重复去重，例如“今天今天”“然后然后”和“the the”；不对白名单外的叠词做猜测
5. 高置信日期/数字/版本模式改口：“周四，不对，周五” → “周五”
6. 专有名词别名纠正：最长匹配优先、Latin 词边界、CJK 连续匹配，受保护片段内不替换

### 图形设置

运行 `vibetype-settings` 或 `vibetype-cli --settings`。也可从 IBus 设置窗口、Fcitx5 的 Text Processing 配置按钮打开。支持总开关、子选项、效果预览和自定义术语词典；保存后需结束录音并手动重启后端。详见 [设置说明](docs/settings.md)。

### 配置分层
- 内置配置：`data/text-processing.json` + `data/computer_terms.json`
- 用户视需覆盖：`~/.config/vibetype/text-processing.json`（只覆盖显式字段）
- 第一版在后端启动时加载；修改后重启 `vibetype-backend` 用户服务
- 解析失败保守使用默认配置，不影响后端启动

## 平台协议

后端通过 Unix Socket 暴露 JSON-RPC 方法：

- `vibetype.hello`
- `vibetype.startSession`
- `vibetype.transcribeSegment`
- `vibetype.finishSession`
- `vibetype.cancelSession`
- `vibetype.modelStatus`
- `vibetype.previewText`（设置界面预览，不创建识别会话）

通知：

- `vibetype.partialResult`
- `vibetype.finalResult`
- `vibetype.error`
- `vibetype.modelStatusChanged`

## 文档

- CLI：[`docs/cli.md`](docs/cli.md)
- IBus：[`docs/ibus-frontend.md`](docs/ibus-frontend.md)
- 安装：[`docs/install.md`](docs/install.md)
- 规格：[`docs/vibetype-spec.md`](docs/vibetype-spec.md)
- Fcitx5：[`docs/fcitx5-frontend.md`](docs/fcitx5-frontend.md)
- 共用设置：[`docs/settings.md`](docs/settings.md)

## License

MIT License. See [LICENSE](LICENSE) for details.
