"""Real-time voice changer backend with server-side audio + AI support."""
# Standard library
import json
import os
import shutil
import sys
import threading
import time
import wave

# ---- CUDA DLL path setup (must happen before ONNX Runtime import) ----
# PyTorch bundles CUDA 12.4 + cuDNN 9 DLLs that ONNX Runtime GPU needs.
# Add them to the DLL search path so CUDAExecutionProvider is available.
_TORCH_LIB = os.path.join(os.path.dirname(__file__), "..", "torch", "lib")
if os.path.isdir(_TORCH_LIB):
    os.add_dll_directory(_TORCH_LIB)
else:
    try:
        import torch as _torch
        _TL = os.path.join(os.path.dirname(_torch.__file__), "lib")
        if os.path.isdir(_TL):
            os.add_dll_directory(_TL)
    except ImportError:
        pass

# Third-party
import numpy as np
import socketio
import sounddevice as sd
import uvicorn
from fastapi import FastAPI, Form, UploadFile, File, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

# Local
from ai_engine import AIEngine
from effects import AudioEffects

# ---- Path helpers (PyInstaller compatible) ----
_BUNDLED = hasattr(sys, "_MEIPASS")
_APP_DIR = os.path.dirname(os.path.abspath(sys.executable if _BUNDLED else __file__))

def _bundle_path(*parts):
    """Path to a read-only file bundled inside the .exe (or source tree in dev)."""
    base = sys._MEIPASS if _BUNDLED else _APP_DIR
    return os.path.join(base, *parts)

def _data_path(*parts):
    """Path to read-write user data (always next to the .exe / script)."""
    return os.path.join(_APP_DIR, *parts)

# Global hotkey support (optional: server works without keyboard library)
try:
    import keyboard as _keyboard
    _HAS_GLOBAL_HOTKEYS = True
except ImportError:
    _keyboard = None  # type: ignore
    _HAS_GLOBAL_HOTKEYS = False

SAMPLE_RATE = 16000
# AUDIO_CHUNK = 1920 = OUTPUT_WINDOW (ai_engine internal window advance).
# Each chunk triggers exactly one AI window (60ms GPU time), leaving 60ms headroom
# in the 120ms callback period. w-okada uses 683ms chunks; 120ms is a good balance.
AUDIO_CHUNK = 1920  # 120ms @ 16kHz; must equal ai_engine.OUTPUT_WINDOW
CONFIG_FILE = _data_path("config.json")
HOTKEY_CONFIG_FILE = _data_path("hotkeys.json")
effects_engine = AudioEffects(SAMPLE_RATE)
ai_engine = AIEngine(model_dir=_data_path("models"))

# ---- State ----
state = {
    "modelSlotIndex": -1,
    "passThrough": False,
    "serverInputDeviceId": 0,
    "serverOutputDeviceId": 0,
    "pitch": 0.0,
    "formant": 0.0,
    "indexRatio": 0.5,
    "silentThreshold": 0.001,
    "extraConvertSize": 0,
    "crossFadeOverlapSize": 2048,
    "serverInputAudioGain": 1.0,
    "serverOutputAudioGain": 1.0,
    "tone": 0.0,
    "f0Detector": "harvest",
    "gpu": 0,
    "effectType": "pitch",
    "aiModelName": "",
    "activeEffects": [],
    "serverAudioActive": False,
    "monitorEnabled": False,
    "monitorOutputDeviceId": 0,
    "monitorVolume": 1.0,
}

# ---- Config Persistence ----

# Keys that should NOT be persisted (runtime-only)
_TRANSIENT_KEYS = {"serverAudioActive", "passThrough"}

def save_config():
    """Persist current state to config.json."""
    cfg = {}
    for k, v in state.items():
        if k in _TRANSIENT_KEYS:
            continue
        cfg[k] = v
    # Also save loaded voice model paths for auto-reload
    cfg["loaded_voice_models"] = {
        name: {"path": meta.onnx_path, "voice_type": meta.voice_type,
               "description": meta.description}
        for name, meta in ai_engine._voice_meta.items()
    }
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[config] Save failed: {e}")

def load_config():
    """Restore state from config.json. Returns list of voice models to reload."""
    if not os.path.exists(CONFIG_FILE):
        print("[config] No saved config found, using defaults.")
        return []
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    except Exception as e:
        print(f"[config] Load failed: {e}")
        return []

    # Restore scalar state
    restored = 0
    for k, v in cfg.items():
        if k in _TRANSIENT_KEYS or k == "loaded_voice_models":
            continue
        if k in state:
            state[k] = v
            restored += 1

    # Build voice model reload list
    voice_models = cfg.get("loaded_voice_models", {})
    print(f"[config] Restored {restored} settings, {len(voice_models)} voice models.")
    return [
        {"name": name, **meta}
        for name, meta in voice_models.items()
    ]

# ---- Hot Audio ----
HOT_AUDIO_DIR = _data_path("hot_audios")
HOT_AUDIO_META = os.path.join(HOT_AUDIO_DIR, "_metadata.json")
DEFAULT_AUDIO_DIR = _bundle_path("default_audios")
DEFAULT_AUDIO_META = os.path.join(DEFAULT_AUDIO_DIR, "_default_meta.json")
os.makedirs(HOT_AUDIO_DIR, exist_ok=True)
os.makedirs(DEFAULT_AUDIO_DIR, exist_ok=True)

# Playback state (filename, stop event, audio data fed into pipeline)
_hot_audio_state = {"filename": None, "stop_event": None, "data": None, "pos": 0}

def _resample_mono(data: np.ndarray, src_sr: int, dst_sr: int) -> np.ndarray:
    """Resample to mono target rate — matches audio pipeline format."""
    if data.ndim == 2:
        data = data.mean(axis=1)
    if src_sr == dst_sr:
        return data.astype(np.float32)
    n_out = int(len(data) * dst_sr / src_sr)
    indices = np.linspace(0, len(data) - 1, n_out)
    return np.interp(indices, np.arange(len(data)), data).astype(np.float32)


def _load_hot_meta() -> dict:
    if not os.path.exists(HOT_AUDIO_META):
        return {}
    try:
        with open(HOT_AUDIO_META, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_hot_meta(meta: dict):
    with open(HOT_AUDIO_META, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)


def _audio_duration(filepath: str) -> float:
    ext = os.path.splitext(filepath)[1].lower()
    if ext == ".wav":
        try:
            with wave.open(filepath, "r") as wf:
                frames = wf.getnframes()
                rate = wf.getframerate()
                if rate > 0:
                    return frames / rate
        except Exception:
            pass
    try:
        import soundfile as sf
        info = sf.info(filepath)
        return info.duration
    except Exception:
        pass
    return 0


def _play_hot_audio_file(filepath: str, out_device: int):
    """Play hot audio into the audio pipeline ring buffer.
    Data flows to both the output stream (game hears it) and the monitor stream (user hears it).
    Falls back to sd.play() if the server audio stream is not active."""
    try:
        import soundfile as sf
        data, sr = sf.read(filepath, dtype="float32")
    except Exception as e:
        print(f"[hot_audio] Failed to read audio: {e}")
        _hot_audio_state["filename"] = None
        _hot_audio_state["stop_event"] = None
        return

    stop_event = threading.Event()
    _hot_audio_state["stop_event"] = stop_event

    try:
        if not state["serverAudioActive"]:
            # Fallback: no voice changer stream running, play directly
            if data.ndim == 1:
                data = data.reshape(-1, 1)
            mon_on = state.get("monitorEnabled", False)
            mon_dev = int(state.get("monitorOutputDeviceId", 0)) if mon_on else None
            if mon_on and mon_dev != out_device:
                _start_monitor()
            if mon_on:
                # Feed monitor in chunks so long audio doesn't overflow the ring buffer
                resampled = _resample_mono(data, sr, SAMPLE_RATE)
                chunk = AUDIO_CHUNK
                def _feed_monitor_loop():
                    for i in range(0, len(resampled), chunk):
                        if stop_event.is_set():
                            break
                        _feed_monitor(resampled[i:i + chunk])
                        time.sleep(chunk / SAMPLE_RATE)
                threading.Thread(target=_feed_monitor_loop, daemon=True).start()
            sd.play(data, samplerate=sr, device=out_device)
            while sd.get_stream() and sd.get_stream().active:
                if stop_event.is_set():
                    sd.stop()
                    break
                time.sleep(0.05)
            if mon_on:
                _stop_monitor()
            return

        # Active stream: feed into pipeline → reaches both output and monitor
        resampled = _resample_mono(data, sr, SAMPLE_RATE)
        _hot_audio_state["data"] = resampled
        _hot_audio_state["pos"] = 0

        while _hot_audio_state["pos"] < len(resampled):
            if stop_event.is_set():
                break
            time.sleep(0.02)
    except Exception as e:
        print(f"[hot_audio] Playback error: {e}")
    finally:
        _hot_audio_state["filename"] = None
        _hot_audio_state["stop_event"] = None
        _hot_audio_state["data"] = None
        _hot_audio_state["pos"] = 0


# ---- Slot -> Effect mapping ----
DSP_EFFECTS = ["pitch", "robot", "reverb", "echo", "chorus",
               "flanger", "tremolo", "distortion", "bitcrusher", "wah",
               "alien", "phone", "demon", "chipmunk", "underwater",
               "vibrato", "phaser", "compressor", "autotune", "ringmod"]

def get_effect_for_slot(slot: int) -> str:
    """Map model slot index to effect type or AI model name."""
    if 0 <= slot < len(DSP_EFFECTS):
        return DSP_EFFECTS[slot]
    ai_slots = ai_engine.get_model_slot_info(slot_offset=20)
    for s in ai_slots:
        if s["slot"] == slot:
            return f"ai:{s['name']}"
    return "pitch"

# ---- Server-side Audio Stream (split input/output for device compatibility) ----
# Architecture:
#   input_callback (real-time) → raw ring → processing thread → output ring → output_callback (real-time)
# This keeps heavy AI/DSP work out of the audio callback thread, avoiding xruns.

_AUDIO_RING_SIZE = SAMPLE_RATE * 2      # 2 sec output ring buffer
_RAW_RING_SIZE = SAMPLE_RATE * 4         # 4 sec raw input ring buffer
_audio_ring = np.zeros(_AUDIO_RING_SIZE, dtype=np.float32)
_audio_wp = 0
_audio_rp = 0
_audio_lock = threading.Lock()
_raw_ring = np.zeros(_RAW_RING_SIZE, dtype=np.int16)
_raw_wp = 0
_raw_rp = 0
_raw_lock = threading.Lock()
_server_input = None
_server_output = None
_proc_thread: threading.Thread | None = None
_proc_stop = threading.Event()

# ---- Lock-free-ish ring buffer slice helpers ----
# Single producer, single consumer per buffer means wp/rp can be read/written
# by different threads without data races (each pointer has only one writer).
# We still use locks for memory visibility across threads, but slice copies
# hold the lock for ~1 operation instead of 320.

def _ring_write(buf: np.ndarray, data: np.ndarray, wp: int):
    """Write data to ring buffer at wp using slice copy (fast)."""
    n = len(data)
    size = len(buf)
    end = wp + n
    if end <= size:
        buf[wp:end] = data
    else:
        split = size - wp
        buf[wp:] = data[:split]
        buf[:end - size] = data[split:]

def _ring_read(buf: np.ndarray, n: int, rp: int) -> np.ndarray:
    """Read n samples from ring buffer at rp using slice copy. Returns (data, new_rp)."""
    size = len(buf)
    end = rp + n
    if end <= size:
        data = buf[rp:end].copy()
    else:
        split = size - rp
        data = np.concatenate([buf[rp:], buf[:end - size]])
    return data, end % size

def _input_callback(indata, frames, _time, status):
    """Real-time: copy raw mic audio into input ring buffer. No processing here."""
    global _raw_wp
    if status:
        return
    if _hot_audio_state["data"] is not None:
        return
    audio = (indata[:, 0] * 32767).astype(np.int16)
    with _raw_lock:
        _ring_write(_raw_ring, audio, _raw_wp)
        _raw_wp = (_raw_wp + frames) % _RAW_RING_SIZE

def _processing_loop():
    """Background thread: pull raw audio, run AI/DSP, push to output ring."""
    global _raw_rp, _audio_wp
    while not _proc_stop.is_set():
        # Check for enough raw input
        with _raw_lock:
            available = (_raw_wp - _raw_rp) % _RAW_RING_SIZE
        if available < AUDIO_CHUNK:
            _proc_stop.wait(0.001)  # 1ms sleep when idle
            continue

        # Read raw chunk (slice copy, minimal lock time)
        with _raw_lock:
            raw_chunk, _raw_rp = _ring_read(_raw_ring, AUDIO_CHUNK, _raw_rp)

        # Process (AI or DSP or passThrough)
        if state.get("passThrough", False):
            processed = raw_chunk.astype(np.float32) * (1.0 / 32767.0)
        else:
            processed = _process_audio(raw_chunk)

        # Write to output ring (slice copy, minimal lock time)
        with _audio_lock:
            _ring_write(_audio_ring, processed, _audio_wp)
            _audio_wp = (_audio_wp + AUDIO_CHUNK) % _AUDIO_RING_SIZE

        if state.get("monitorEnabled", False):
            _feed_monitor(processed)

_hot_was_active = False

def _output_callback(outdata, frames, _time, status):
    """Real-time: pull from output ring (or hot audio) and write to device."""
    global _audio_rp, _hot_was_active

    if status:
        outdata.fill(0)
        return

    hot_data = _hot_audio_state["data"]
    if hot_data is not None:
        _hot_was_active = True
        hot_pos = _hot_audio_state["pos"]
        remaining = len(hot_data) - hot_pos
        n = min(frames, remaining)
        outdata[:n, 0] = hot_data[hot_pos:hot_pos + n]
        if n < frames:
            outdata[n:, 0] = 0
        _hot_audio_state["pos"] = hot_pos + n
        if state.get("monitorEnabled", False) and n > 0:
            _feed_monitor(outdata[:n, 0])
        return

    if _hot_was_active:
        _hot_was_active = False
        with _audio_lock:
            _audio_rp = _audio_wp

    with _audio_lock:
        available = (_audio_wp - _audio_rp) % _AUDIO_RING_SIZE
        if available >= frames:
            chunk, _audio_rp = _ring_read(_audio_ring, frames, _audio_rp)
            outdata[:, 0] = chunk
        else:
            outdata.fill(0)

def start_server_audio():
    global _server_input, _server_output, _proc_thread
    global _audio_wp, _audio_rp, _raw_wp, _raw_rp
    if state["serverAudioActive"]:
        return
    try:
        in_dev = int(state.get("serverInputDeviceId", 0))
        out_dev = int(state.get("serverOutputDeviceId", 0))

        # Validate output device supports mono (channels=1)
        try:
            dev_info = sd.query_devices(out_dev)
            max_ch = dev_info.get("max_output_channels", 0)
            if max_ch < 1:
                print(f"[audio] Device {out_dev} has {max_ch} output channels, finding alternative...")
                for d in sd.query_devices():
                    if d.get("max_output_channels", 0) >= 2:
                        out_dev = d["index"]
                        state["serverOutputDeviceId"] = out_dev
                        print(f"[audio] Auto-selected output device {out_dev}: {d['name']}")
                        break
        except Exception:
            pass

        # ---- Pre-warm AI engine (compile GPU kernels, fill internal buffers) ----
        if state.get("effectType") == "ai" and state.get("aiModelName"):
            print("[audio] Pre-warming AI engine (GPU kernel compilation)...")
            t0 = time.perf_counter()
            ai_engine.warmup(rounds=2)
            dt = (time.perf_counter() - t0) * 1000
            print(f"[audio] AI engine warmup done ({dt:.0f}ms)")

        # Reset all buffers
        _audio_wp = 0
        _audio_rp = 0
        _audio_ring.fill(0)
        _raw_wp = 0
        _raw_rp = 0
        _raw_ring.fill(0)

        # Start processing thread BEFORE audio streams (so buffers don't overflow)
        _proc_stop.clear()
        _proc_thread = threading.Thread(target=_processing_loop, daemon=True, name="audio-proc")
        _proc_thread.start()

        # Start input first, let processing thread fill the output ring
        _server_input = sd.InputStream(
            samplerate=SAMPLE_RATE, device=in_dev, channels=1,
            callback=_input_callback, blocksize=AUDIO_CHUNK)
        _server_input.start()

        # Pre-buffer: wait for output ring to fill before starting output stream.
        # With chunk=1920 (120ms) and AI warmup, first 2 chunks may be zeros
        # (engine accumulation). Wait for 4 chunks = 480ms of audio.
        pre_buffer_target = AUDIO_CHUNK * 4  # 7680 samples = 480ms
        print(f"[audio] Pre-buffering (target: {pre_buffer_target/SAMPLE_RATE*1000:.0f}ms)...")
        for _ in range(500):  # 5 second timeout
            with _audio_lock:
                filled = (_audio_wp - _audio_rp) % _AUDIO_RING_SIZE
            if filled >= pre_buffer_target:
                print(f"[audio] Pre-buffered {filled} samples ({filled/SAMPLE_RATE*1000:.0f}ms)")
                break
            time.sleep(0.01)
        else:
            with _audio_lock:
                filled = (_audio_wp - _audio_rp) % _AUDIO_RING_SIZE
            print(f"[audio] Pre-buffer timeout ({filled/SAMPLE_RATE*1000:.0f}ms), starting anyway")

        _server_output = sd.OutputStream(
            samplerate=SAMPLE_RATE, device=out_dev, channels=1,
            callback=_output_callback, blocksize=AUDIO_CHUNK)
        _server_output.start()
        state["serverAudioActive"] = True
        print(f"[audio] Server audio started: mic={in_dev}, out={out_dev}, chunk={AUDIO_CHUNK}")
        if state.get("monitorEnabled", False):
            _start_monitor()
    except Exception as e:
        print(f"[audio] Failed: {e}")
        import traceback
        traceback.print_exc()
        state["serverAudioActive"] = False
        _stop_monitor()

def stop_server_audio():
    global _server_input, _server_output, _proc_thread
    _stop_monitor()
    _proc_stop.set()
    if _proc_thread and _proc_thread.is_alive():
        _proc_thread.join(timeout=1.0)
    _proc_thread = None
    for s in (_server_input, _server_output):
        if s:
            try:
                s.stop()
                s.close()
            except Exception:
                pass
    _server_input = None
    _server_output = None
    state["serverAudioActive"] = False
    print("[audio] Server audio stopped")

def _process_audio(audio: np.ndarray) -> np.ndarray:
    """Route audio to DSP effects or AI engine. Returns float32 in [-1, 1]."""
    audio_f = audio.astype(np.float32) * (1.0 / 32768.0)

    if state.get("effectType") == "ai" and state.get("aiModelName"):
        # Noise gate for AI path (on float audio before AI processing)
        threshold = float(state.get("silentThreshold", 0))
        if threshold > 0:
            audio_f = effects_engine.noise_gate_float(audio_f, threshold)
        # AI engine: float in, float out
        processed = ai_engine.convert_float(audio_f, pitch_shift=float(state.get("pitch", 0)))
    else:
        # DSP path: float in, float out
        processed = effects_engine.apply_chain_float(audio_f, state)

    gain = float(state.get("serverOutputAudioGain", 1.0))
    if gain != 1.0:
        processed = np.clip(processed * gain, -1.0, 1.0)
    return processed.astype(np.float32)

# ---- Sidetone Monitor ----
_MONITOR_BUF_SIZE = SAMPLE_RATE  # 1 second ring buffer
_monitor_buf = np.zeros(_MONITOR_BUF_SIZE, dtype=np.float32)
_monitor_wp = 0
_monitor_rp = 0
_monitor_lock = threading.Lock()
_monitor_stream = None

def _monitor_callback(outdata, frames, _time, status):
    global _monitor_rp
    if status:
        outdata.fill(0)
        return
    vol = float(state.get("monitorVolume", 1.0))
    with _monitor_lock:
        available = (_monitor_wp - _monitor_rp) % _MONITOR_BUF_SIZE
        if available >= frames:
            chunk, _monitor_rp = _ring_read(_monitor_buf, frames, _monitor_rp)
            chunk = chunk * vol
            for ch in range(outdata.shape[1]):
                outdata[:, ch] = chunk
        else:
            outdata.fill(0)

def _start_monitor():
    global _monitor_stream, _monitor_wp, _monitor_rp
    dev = int(state.get("monitorOutputDeviceId", 0))
    _monitor_wp = 0
    _monitor_rp = 0
    _monitor_buf.fill(0)
    try:
        _monitor_stream = sd.OutputStream(
            samplerate=SAMPLE_RATE, device=dev, channels=2,
            callback=_monitor_callback, blocksize=AUDIO_CHUNK)
        _monitor_stream.start()
        print(f"[monitor] Started on device {dev}")
    except Exception as e:
        print(f"[monitor] Failed to start: {e}")
        _monitor_stream = None

def _stop_monitor():
    global _monitor_stream
    if _monitor_stream:
        try:
            _monitor_stream.stop()
            _monitor_stream.close()
        except Exception:
            pass
        _monitor_stream = None
        print("[monitor] Stopped")

def _feed_monitor(audio: np.ndarray):
    """Write processed audio to monitor ring buffer (called from audio callback)."""
    global _monitor_wp
    if _monitor_stream is None or not _monitor_stream.active:
        return
    n = len(audio)
    with _monitor_lock:
        _ring_write(_monitor_buf, audio, _monitor_wp)
        _monitor_wp = (_monitor_wp + n) % _MONITOR_BUF_SIZE

# ---- Device Enumeration ----
def get_audio_devices():
    try:
        devices = sd.query_devices()
        inputs, outputs = [], []
        for i, d in enumerate(devices):
            info = {"name": d["name"], "index": i}
            if d["max_input_channels"] > 0:
                inputs.append(info)
            if d["max_output_channels"] > 0:
                outputs.append(info)
        return inputs, outputs
    except Exception:
        return ([{"name": "Default Mic", "index": 0}],
                [{"name": "Default Speakers", "index": 0}])

def make_info() -> dict:
    inputs, outputs = get_audio_devices()
    info = {
        "status": "OK",
        "modelSlotIndex": state["modelSlotIndex"],
        "passThrough": state["passThrough"],
        "serverInputDeviceId": state["serverInputDeviceId"],
        "serverOutputDeviceId": state["serverOutputDeviceId"],
        "pitch": state["pitch"],
        "formant": state["formant"],
        "indexRatio": state["indexRatio"],
        "tone": state["tone"],
        "silentThreshold": state["silentThreshold"],
        "extraConvertSize": state["extraConvertSize"],
        "crossFadeOverlapSize": state["crossFadeOverlapSize"],
        "serverInputAudioGain": state["serverInputAudioGain"],
        "serverOutputAudioGain": state["serverOutputAudioGain"],
        "effectType": state["effectType"],
        "activeEffects": state.get("activeEffects", []),
        "aiModelName": state.get("aiModelName", ""),
        "serverAudioActive": state["serverAudioActive"],
        "monitorEnabled": state.get("monitorEnabled", False),
        "monitorOutputDeviceId": state.get("monitorOutputDeviceId", 0),
        "monitorVolume": state.get("monitorVolume", 1.0),
        "gpus": [{"id": 0, "name": "CPU Audio Engine", "memory": 0}],
        "modelSlots": [
            {"slot": 0, "voiceChangerType": "PitchShift", "name": "音高偏移", "description": "升高或降低音调"},
            {"slot": 1, "voiceChangerType": "Robot", "name": "机器人音", "description": "金属机械音色"},
            {"slot": 2, "voiceChangerType": "Reverb", "name": "大厅混响", "description": "空间感混响效果"},
            {"slot": 3, "voiceChangerType": "Echo", "name": "延迟回声", "description": "反馈式延迟回声"},
            {"slot": 4, "voiceChangerType": "Chorus", "name": "合唱效果", "description": "叠加加厚音色"},
            {"slot": 5, "voiceChangerType": "Flanger", "name": "镶边效果", "description": "喷气机扫频音效"},
            {"slot": 6, "voiceChangerType": "Tremolo", "name": "颤音效果", "description": "音量脉冲调制"},
            {"slot": 7, "voiceChangerType": "Distortion", "name": "失真过载", "description": "温暖电子管过载"},
            {"slot": 8, "voiceChangerType": "Bitcrusher", "name": "像素降质", "description": "复古 8-bit 音色"},
            {"slot": 9, "voiceChangerType": "WahWah", "name": "自动哇音", "description": "扫频滤波效果"},
            {"slot": 10, "voiceChangerType": "Alien", "name": "外星人音", "description": "高频环形调制异星音色"},
            {"slot": 11, "voiceChangerType": "Phone", "name": "电话音", "description": "窄带电话低保真音色"},
            {"slot": 12, "voiceChangerType": "Demon", "name": "恶魔音", "description": "深沉失真低频咆哮"},
            {"slot": 13, "voiceChangerType": "Chipmunk", "name": "花栗鼠音", "description": "极速升高八度俏皮音"},
            {"slot": 14, "voiceChangerType": "Underwater", "name": "水下音", "description": "闷响低频水下朦胧感"},
            {"slot": 15, "voiceChangerType": "Vibrato", "name": "抖音颤音", "description": "音高正弦波调制颤音"},
            {"slot": 16, "voiceChangerType": "Phaser", "name": "移相器", "description": "全通滤波链迷幻扫频"},
            {"slot": 17, "voiceChangerType": "Compressor", "name": "压缩器", "description": "动态范围压缩平滑音量"},
            {"slot": 18, "voiceChangerType": "Autotune", "name": "自动调音", "description": "音高量化到最近半音"},
            {"slot": 19, "voiceChangerType": "RingMod", "name": "环形调制", "description": "载波乘积极金金属音"},
        ],
        "sampleModels": [],
        "serverInputDevices": inputs,
        "serverOutputDevices": outputs,
        "python": "3.13",
        "aiModels": ai_engine.get_model_slot_info(slot_offset=20),
        "aiStatus": ai_engine.model_status(),
    }
    return info

# ---- FastAPI ----
app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

@app.get("/api/hello")
def hello():
    return {"result": "YCvoice Real Server"}

@app.get("/info")
def get_info():
    return make_info()

@app.get("/performance")
def get_performance():
    return {"status": "OK", "data": [1, 2, 1]}

@app.get("/models")
def list_models():
    """List available voice models and engine status."""
    return {
        "status": "OK",
        "local_models": ai_engine.list_local_models(),
        "model_status": ai_engine.model_status(),
    }

@app.post("/update_settings")
def update_settings(key: str = Form(...), val: str = Form(...)):
    print(f"[server] {key} = {val}")
    if key == "toggleEffect":
        slot = int(val) if val.lstrip("-").isdigit() else -1
        if slot < 0:
            return make_info()
        active = state.setdefault("activeEffects", [])
        if slot in active:
            active.remove(slot)
            print(f"[server] Effect removed: slot {slot}")
        else:
            active.append(slot)
            print(f"[server] Effect added: slot {slot}")
        # Update effectType/modelSlotIndex for backward compat (last active effect)
        if active:
            state["modelSlotIndex"] = active[-1]
            effect = get_effect_for_slot(active[-1])
            if effect.startswith("ai:"):
                state["effectType"] = "ai"
                state["aiModelName"] = effect[3:]
            else:
                state["effectType"] = effect
                state["aiModelName"] = ""
        else:
            state["modelSlotIndex"] = -1
            state["effectType"] = "pitch"
            state["aiModelName"] = ""
    elif key == "modelSlotIndex":
        idx = int(val) if val.lstrip("-").isdigit() else -1
        state["modelSlotIndex"] = idx
        effect = get_effect_for_slot(idx)
        if effect.startswith("ai:"):
            model_name = effect[3:]
            state["effectType"] = "ai"
            state["aiModelName"] = model_name
            ai_engine.set_active(model_name)
            print(f"[server] AI model activated: {model_name}")
        else:
            state["effectType"] = effect
            state["aiModelName"] = ""
    elif key == "serverAudioMode":
        if val in ("true", "True", "1"):
            start_server_audio()
        else:
            stop_server_audio()
    elif key == "passThrough":
        state["passThrough"] = val in ("true", "True", "1")
    elif key == "monitorEnabled":
        enabled = val in ("true", "True", "1")
        state["monitorEnabled"] = enabled
        if enabled:
            if state["serverAudioActive"]:
                _start_monitor()
        else:
            _stop_monitor()
    elif key == "monitorOutputDeviceId":
        state["monitorOutputDeviceId"] = int(val)
        if state.get("monitorEnabled") and state["serverAudioActive"]:
            _stop_monitor()
            _start_monitor()
    elif val in ("true", "false", "True", "False"):
        state[key] = val in ("true", "True")
    else:
        try:
            state[key] = int(val)
        except ValueError:
            try:
                state[key] = float(val)
            except ValueError:
                state[key] = val
    # Propagate to AI engine
    if key == "f0Detector":
        ai_engine.f0_method = val
        print(f"[server] F0 method set to: {val}")
    elif key == "indexRatio":
        ai_engine.index_ratio = float(val)
        print(f"[server] Index ratio set to: {val}")
    save_config()
    return make_info()

# ---- AI Model Management Endpoints ----

@app.post("/load_model")
def load_model(onnx_path: str = Form(...), model_name: str = Form(...),
               voice_type: str = Form("RVC"), description: str = Form("")):
    """Load an ONNX voice conversion model."""
    ok = ai_engine.load_voice_model(
        onnx_path, name=model_name, voice_type=voice_type,
        description=description)
    if ok:
        save_config()
    return {
        "status": "OK" if ok else "FAIL",
        "model_status": ai_engine.model_status(),
        "aiModels": ai_engine.get_model_slot_info(slot_offset=20),
    }

@app.post("/unload_model")
def unload_model(model_name: str = Form(...)):
    """Unload a specific voice model."""
    ai_engine.unload_voice_model(model_name)
    save_config()
    return {
        "status": "OK",
        "model_status": ai_engine.model_status(),
        "aiModels": ai_engine.get_model_slot_info(slot_offset=20),
    }

@app.post("/load_base_models")
def load_base_models_endpoint():
    """Load HuBERT + HiFi-GAN base models."""
    ok = ai_engine.load_base_models()
    return {"status": "OK" if ok else "FAIL", "model_status": ai_engine.model_status()}

@app.post("/download_base_models")
def download_base_models_endpoint():
    """Download base ONNX models (HuBERT + HiFi-GAN)."""
    ok = ai_engine.download_models()
    return {"status": "OK" if ok else "FAIL"}

@app.post("/load_index")
def load_index_endpoint(index_path: str = Form(...), nprobe: int = Form(1)):
    """Load a faiss feature index for the active voice model."""
    ok = ai_engine.load_index(index_path, nprobe=nprobe)
    return {"status": "OK" if ok else "FAIL"}

@app.post("/unload_index")
def unload_index_endpoint():
    """Unload the current feature index."""
    ai_engine.unload_index()
    return {"status": "OK"}

# Stub endpoints
@app.post("/upload_file")
@app.post("/concat_uploaded_file")
@app.post("/merge_model")
@app.post("/update_model_default")
@app.post("/update_model_info")
@app.post("/upload_model_assets")
@app.get("/onnx")
def stub():
    return {"status": "OK"}

# ---- Hot Audio Endpoints ----

@app.post("/upload_hot_audio")
async def upload_hot_audio(file: UploadFile = File(...), name: str = Form(...)):
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in (".wav", ".mp3", ".ogg", ".flac", ".m4a", ".aac", ".wma"):
        return {"status": "FAIL", "error": f"Unsupported format: {ext}"}

    safe_name = f"{int(time.time())}_{file.filename}"
    filepath = os.path.join(HOT_AUDIO_DIR, safe_name)

    with open(filepath, "wb") as f:
        shutil.copyfileobj(file.file, f)

    meta = _load_hot_meta()
    duration = _audio_duration(filepath)
    meta[safe_name] = {
        "name": name.strip(),
        "original_filename": file.filename,
        "duration": round(duration, 1),
        "added_at": time.time(),
    }
    _save_hot_meta(meta)

    return {"status": "OK", "item": {
        "filename": safe_name, "name": name.strip(),
        "duration": round(duration, 1),
    }}


@app.get("/hot_audios")
def get_hot_audios():
    items = []
    # Default audios (read-only, shipped with app)
    try:
        with open(DEFAULT_AUDIO_META, "r", encoding="utf-8") as f:
            default_meta = json.load(f)
    except Exception:
        default_meta = {}
    for fname, info in default_meta.items():
        fpath = os.path.join(DEFAULT_AUDIO_DIR, fname)
        if os.path.exists(fpath):
            items.append({
                "filename": fname,
                "name": info.get("name", fname),
                "duration": info.get("duration", 0),
                "category": info.get("category", ""),
                "added_at": 0,
                "is_default": True,
            })
    # User-uploaded audios
    meta = _load_hot_meta()
    for fname, info in meta.items():
        fpath = os.path.join(HOT_AUDIO_DIR, fname)
        if os.path.exists(fpath):
            items.append({
                "filename": fname,
                "name": info.get("name", fname),
                "duration": info.get("duration", 0),
                "category": "",
                "added_at": info.get("added_at", 0),
                "is_default": False,
            })
    # Sort: defaults first (by name), then user (by added_at desc)
    defaults = [x for x in items if x["is_default"]]
    users = [x for x in items if not x["is_default"]]
    defaults.sort(key=lambda x: x["name"])
    users.sort(key=lambda x: x["added_at"], reverse=True)
    return {"status": "OK", "items": defaults + users}


def _find_audio_file(filename: str) -> str | None:
    """Look up an audio file in both default and user directories."""
    for base in (DEFAULT_AUDIO_DIR, HOT_AUDIO_DIR):
        fpath = os.path.join(base, filename)
        if os.path.exists(fpath):
            return fpath
    return None


@app.delete("/hot_audio")
def delete_hot_audio(filename: str = Form(...)):
    # Reject deleting default audios
    if os.path.exists(os.path.join(DEFAULT_AUDIO_DIR, filename)):
        return {"status": "FAIL", "error": "Cannot delete default audio"}
    fpath = os.path.join(HOT_AUDIO_DIR, filename)
    if os.path.exists(fpath):
        os.remove(fpath)
    meta = _load_hot_meta()
    if filename in meta:
        del meta[filename]
        _save_hot_meta(meta)
    return {"status": "OK"}


@app.post("/rename_hot_audio")
def rename_hot_audio(filename: str = Form(...), new_name: str = Form(...)):
    if os.path.exists(os.path.join(DEFAULT_AUDIO_DIR, filename)):
        return {"status": "FAIL", "error": "Cannot rename default audio"}
    meta = _load_hot_meta()
    if filename not in meta:
        return {"status": "FAIL", "error": "Audio not found"}
    meta[filename]["name"] = new_name.strip()
    _save_hot_meta(meta)
    return {"status": "OK"}


def _start_hot_audio_playback(filename: str) -> bool:
    """Shared helper: find file and start playback in background thread.
    Returns True if playback started, False if file not found."""
    fpath = _find_audio_file(filename)
    if not fpath:
        return False

    if _hot_audio_state["stop_event"] is not None:
        _hot_audio_state["stop_event"].set()
        time.sleep(0.05)

    out_dev = int(state.get("serverOutputDeviceId", 0))
    _hot_audio_state["filename"] = filename
    # Flush raw input ring so stale mic data doesn't play after hot audio ends
    global _raw_rp, _raw_wp
    with _raw_lock:
        _raw_rp = _raw_wp
    threading.Thread(target=_play_hot_audio_file, args=(fpath, out_dev), daemon=True).start()
    return True


@app.post("/play_hot_audio")
def play_hot_audio(filename: str = Form(...)):
    ok = _start_hot_audio_playback(filename)
    if ok:
        return {"status": "OK", "filename": filename}
    return {"status": "FAIL", "error": "File not found"}


@app.post("/stop_hot_audio")
def stop_hot_audio():
    if _hot_audio_state["stop_event"] is not None:
        _hot_audio_state["stop_event"].set()
    return {"status": "OK"}


@app.get("/hot_audio_playing")
def hot_audio_playing():
    return {"filename": _hot_audio_state.get("filename"), "playing": _hot_audio_state["filename"] is not None}


# ---- Global Hotkeys (system-level, works even when app is in background) ----

def _load_hotkey_config() -> dict:
    if not os.path.exists(HOTKEY_CONFIG_FILE):
        return {"muteToggle": None, "effectSwitch": {}, "hotAudio": {}}
    try:
        with open(HOTKEY_CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"muteToggle": None, "effectSwitch": {}, "hotAudio": {}}


def _save_hotkey_config(cfg: dict):
    with open(HOTKEY_CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def _unregister_all_hotkeys():
    """Remove all previously registered global hotkeys."""
    if not _HAS_GLOBAL_HOTKEYS:
        return
    try:
        _keyboard.unhook_all_hotkeys()  # type: ignore
    except Exception:
        pass


def _register_global_hotkeys():
    """Register global hotkeys from saved config. Called on startup and after config changes."""
    if not _HAS_GLOBAL_HOTKEYS:
        print("[hotkey] keyboard library not installed. Global hotkeys disabled.")
        return

    cfg = _load_hotkey_config()

    # --- Mute toggle ---
    mute_key = cfg.get("muteToggle")
    if mute_key:
        try:
            _keyboard.add_hotkey(mute_key, _on_hotkey_mute_toggle)  # type: ignore
            print(f"[hotkey] Mute toggle -> {mute_key}")
        except Exception as e:
            print(f"[hotkey] Failed to register mute toggle '{mute_key}': {e}")

    # --- Effect switch ---
    effect_switch = cfg.get("effectSwitch", {})
    for slot_str, key_str in effect_switch.items():
        slot = int(slot_str)
        try:
            _keyboard.add_hotkey(key_str, lambda s=slot: _on_hotkey_effect_switch(s))  # type: ignore
            print(f"[hotkey] Effect slot {slot} -> {key_str}")
        except Exception as e:
            print(f"[hotkey] Failed to register effect switch '{key_str}' for slot {slot}: {e}")

    # --- Hot audio ---
    hot_audio = cfg.get("hotAudio", {})
    for filename, key_str in hot_audio.items():
        try:
            _keyboard.add_hotkey(key_str, lambda fn=filename: _on_hotkey_play_audio(fn))  # type: ignore
            print(f"[hotkey] Audio '{filename}' -> {key_str}")
        except Exception as e:
            print(f"[hotkey] Failed to register hot audio '{key_str}' for {filename}: {e}")


def _on_hotkey_mute_toggle():
    """Global hotkey: toggle voice changer on/off."""
    state["passThrough"] = not state.get("passThrough", False)
    status = "OFF (passThrough)" if state["passThrough"] else "ON"
    print(f"[hotkey] Mute toggle -> {status}")


def _on_hotkey_effect_switch(slot: int):
    """Global hotkey: switch to a specific DSP/AI effect slot."""
    effect = get_effect_for_slot(slot)
    state["modelSlotIndex"] = slot
    if effect.startswith("ai:"):
        model_name = effect[3:]
        state["effectType"] = "ai"
        state["aiModelName"] = model_name
        ai_engine.set_active(model_name)
        print(f"[hotkey] Effect switch -> slot {slot} (AI: {model_name})")
    else:
        state["effectType"] = effect
        state["aiModelName"] = ""
        print(f"[hotkey] Effect switch -> slot {slot} ({effect})")


def _on_hotkey_play_audio(filename: str):
    """Global hotkey: play a hot audio file."""
    if _start_hot_audio_playback(filename):
        print(f"[hotkey] Play audio -> {filename}")
    else:
        print(f"[hotkey] Audio file not found: {filename}")


@app.post("/update_hotkeys_body")
async def update_hotkeys_body(body: dict = Body(...)):
    """Receive full hotkey bindings from frontend, persist and re-register."""
    _save_hotkey_config(body)
    _unregister_all_hotkeys()
    _register_global_hotkeys()
    return {"status": "OK", "global": _HAS_GLOBAL_HOTKEYS}


@app.get("/hotkey_status")
def hotkey_status():
    return {"available": _HAS_GLOBAL_HOTKEYS, "bindings": _load_hotkey_config()}


# ---- Socket.IO ----
sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins="*")

class AudioNamespace(socketio.AsyncNamespace):
    def on_connect(self, sid, _environ):
        print(f"[sio] connect: {sid}")

    async def on_request_message(self, sid, msg):
        timestamp = int(msg[0])
        data = msg[1]
        if isinstance(data, str) or state.get("passThrough", False):
            await self.emit("response",
                            [timestamp, data if isinstance(data, bytes) else b"", [0, 0, 0]],
                            to=sid)
            return
        try:
            audio = np.frombuffer(data, dtype=np.int16).copy()
            t0 = time.perf_counter()
            processed = _process_audio(audio)
            t1 = time.perf_counter()
            perf = [0.0, (t1 - t0) * 1000, 0.0]
            # _process_audio returns float32 [-1, 1]; convert back to int16 for client
            out_bytes = np.clip(processed * 32767, -32768, 32767).astype(np.int16).tobytes()
            await self.emit("response",
                            [timestamp, out_bytes, perf], to=sid)
        except Exception as e:
            print(f"[sio] error: {e}")
            await self.emit("response", [timestamp, data, [0, 0, 0]], to=sid)

    def on_disconnect(self, sid):
        print(f"[sio] disconnect: {sid}")

sio.register_namespace(AudioNamespace("/test"))

dist_path = _bundle_path("client", "demo", "dist")
if os.path.isdir(dist_path):
    app.mount("/", StaticFiles(directory=dist_path, html=True), name="static")

socketio_app = socketio.ASGIApp(sio, other_asgi_app=app)

if __name__ == "__main__":
    # ---- Restore saved config ----
    print("[server] Loading saved config...")
    voice_models = load_config()

    # ---- Auto-load AI engine ----
    print("[server] Loading AI engine...")
    ai_engine.load_base_models()

    # Sync config to AI engine
    ai_engine.f0_method = state.get("f0Detector", "harvest")
    ai_engine.index_ratio = float(state.get("indexRatio", 0.0))

    # ---- Auto-reload saved voice models ----
    if voice_models:
        print(f"[server] Reloading {len(voice_models)} voice model(s)...")
        for vm in voice_models:
            path = vm["path"]
            if os.path.exists(path):
                ai_engine.load_voice_model(
                    path, name=vm["name"], voice_type=vm.get("voice_type", "RVC"),
                    description=vm.get("description", ""), set_active=False)
            else:
                print(f"[server] Warning: model file not found: {path}")

        # Restore active model
        if state.get("aiModelName"):
            ai_engine.set_active(state["aiModelName"])
            print(f"[server] Active model restored: {state['aiModelName']}")

    gpu_info = "CUDA" if "CUDA" in str(ai_engine._providers) else "CPU"
    inputs, outputs = get_audio_devices()
    print("=" * 55)
    print("  YCvoice - Voice Changer + AI Engine")
    print("  http://localhost:18888")
    print(f"  GPU: {gpu_info} | F0: {ai_engine.f0_method} | Index: {ai_engine.index_ratio}")
    print(f"  Devices: {len(inputs)} in / {len(outputs)} out")
    print(f"  Input device: {state['serverInputDeviceId']} | Output device: {state['serverOutputDeviceId']}")
    print(f"  20 DSP Effects | AI: {ai_engine.model_status()}")
    print(f"  Global Hotkeys: {'ENABLED' if _HAS_GLOBAL_HOTKEYS else 'DISABLED'}")
    print("=" * 55)

    # ---- Register global hotkeys ----
    if _HAS_GLOBAL_HOTKEYS:
        _register_global_hotkeys()
    uvicorn.run(socketio_app, host="0.0.0.0", port=18888, log_level="warning")

