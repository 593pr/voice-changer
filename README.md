# 🎤 实时AI变声器 — Real-time AI Voice Changer

基于 [RVC](https://github.com/RVC-Project/Retrieval-based-Voice-Conversion) 模型的实时变声应用，支持多种音效、热键切换、浏览器控制面板。

## ✨ 功能特性

- **AI 变声** — 基于 RVC ONNX 模型，低延迟实时变声
- **Web 控制面板** — React 前端，可视化调节音调(pitch)、共振峰(formant)、索引比例等参数
- **热键系统** — 自定义快捷键切换音效、一键静音、播放热音频
- **热音频(Hot Audio)** — 一键播放预设音效文件（鼓掌、警报、倒计时等）
- **多模型槽位** — 支持加载多个语音模型，快速切换
- **监听功能** — 实时监听变声效果
- **降噪阈值** — 可配置静音检测阈值

## 📁 项目结构

```
├── ai_engine.py           # AI变声引擎（RVC推理核心）
├── real_server.py         # 生产服务器（WebSocket + HTTP API，单端口）
├── mock_server.py         # 开发用Mock服务器（无需模型）
├── effects.py             # 音效处理（混响、回声、变调等）
├── rvc_infer/             # RVC ONNX 推理模块
├── rvc_onnx_export.py     # RVC模型导出为ONNX格式
├── pth_to_onnx.py         # PyTorch → ONNX 转换工具
├── convert_rvc_onnx.py    # RVC ONNX 模型转换
├── generate_default_audios.py  # 生成默认音效文件
├── client/demo/           # Web前端（React + TypeScript + Tailwind CSS）
├── default_audios/        # 内置音效文件
├── models/                # AI模型文件（需自行下载，不上传Git）
├── config.example.json    # 配置文件模板
└── hotkeys.example.json   # 热键配置模板
```

## 🚀 快速开始

### 环境要求

- Python 3.8+
- Node.js 16+（前端）
- Windows / Linux / macOS

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 准备模型

将 RVC ONNX 模型文件放入 `models/` 目录，然后在 `config.json` 中配置模型路径：

```json
{
  "loaded_voice_models": {
    "模型名称": {
      "path": "models/你的模型.onnx",
      "voice_type": "RVC",
      "description": ""
    }
  }
}
```

### 3. 启动服务

```bash
# 生产模式（需要模型）
python real_server.py

# 开发/测试模式（无需模型，使用mock音效）
python mock_server.py
```

双击 `启动服务端.bat` 也可以直接启动。

### 4. 打开控制面板

启动服务后浏览器会自动打开控制面板，或手动访问 `http://localhost:8765`。

### 5. 构建前端（可选）

```bash
cd client/demo
npm install
npm run build
```

## 🎮 使用方法

1. **选择模型** — 在控制面板中选择已加载的AI语音模型
2. **调节参数** — 调整音调、共振峰、索引比例等参数
3. **配置音频设备** — 选择输入/输出设备
4. **使用热键** — 配置快捷键快速切换效果或播放音效
5. **监听效果** — 开启监听功能实时听到变声效果

## ⚙️ 配置说明

复制模板文件并修改：

```bash
cp config.example.json config.json
cp hotkeys.example.json hotkeys.json
```

| 配置项 | 说明 |
|--------|------|
| `pitch` | 音调偏移（-24 ~ +24） |
| `formant` | 共振峰偏移 |
| `indexRatio` | 特征索引混合比例（0 ~ 1） |
| `silentThreshold` | 静音检测阈值 |
| `gpu` | GPU设备ID（-1为CPU，0为第一块GPU） |
| `f0Detector` | 基频检测算法（harvest / dio / crepe） |

## 🛠️ 依赖

核心 Python 包见 `requirements.txt`，主要包括：

- `onnxruntime` — ONNX 模型推理
- `numpy` — 音频数据处理
- `sounddevice` — 音频设备管理
- `aiohttp` — Web 服务器
- `websockets` — WebSocket 通信

## 📝 License

MIT
