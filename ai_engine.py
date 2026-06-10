"""AI voice conversion engine using ONNX Runtime.

Pipeline (full):  Audio -> HuBERT -> VoiceModel -> HiFi-GAN -> Audio
Pipeline (lite): Audio -> HuBERT -> MelProjection -> GriffinLim -> Audio

When HiFi-GAN ONNX model is not available, a built-in mel projection +
Griffin-Lim vocoder is used as fallback. Quality improves significantly
once a HiFi-GAN model is loaded.

F0 extraction: Harvest (pyworld) > torchcrepe > autocorrelation
Feature retrieval: faiss index lookup for training-data-guided conversion
"""

import os
import traceback
import numpy as np
import onnxruntime as ort
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional


SAMPLE_RATE = 16000
HUBERT_HOP = 320
MEL_HOP = 256
N_MELS = 80
# RVC ONNX model outputs audio at 40000 Hz internally (config sr=40000).
# upsample_rates = [10, 10, 2, 2], total upsample = 400.
# Per HuBERT frame: 400 output samples @ 40kHz = 160 samples @ 16kHz.
# Input: 320 samples per frame @ 16kHz. Ratio: 160/320 = 0.5.
RVC_INTERNAL_SR = 40000
# Processing window: 4096 samples @ 16kHz = 256ms.
# HuBERT output: T = L/320 - 1 = 12 frames (convolution padding reduces by 1).
# RVC output per window: 12 * 400 = 4800 samples @ 40kHz
#   -> resampled to 16kHz: 4800 * 16/40 = 1920 samples.
# Input hop = OUTPUT_WINDOW (1920 samples = 120ms).
# Input windows overlap 53% (2176 shared samples) to compensate for the
# model's 2.13:1 time compression, giving 1:1 I/O ratio.
PROCESS_WINDOW = 4096
OUTPUT_WINDOW = 1920   # expected output length after 40kHz->16kHz resampling
# F0 extraction window: 1024 samples = 64ms, enough for pitch detection
F0_WINDOW = 1024
# Cross-fade size: smooth window boundary by cross-fading this many samples
CROSSFADE_SIZE = 256   # 16ms @ 16kHz, long enough to mask discontinuity
# SOLA (Synchronized Overlap-Add): search window and cross-fade length.
# w-okada style: cross-correlate old and new output to find best alignment,
# then cross-fade at that position. Critical for RVC models whose output
# timing varies slightly between overlapping windows.
SOLA_SEARCH = 256      # 16ms search range for best alignment offset
SOLA_CROSSFADE = 512   # 32ms cross-fade after alignment


# ---- Linear Resampler (streaming-friendly, zero dependency) ----

class LinearResampler:
    """Streaming linear interpolation resampler.

    Unlike scipy.signal.resample (FFT-based), this resampler works
    sample-by-sample and can be used in a streaming fashion without
    introducing phase discontinuities at window boundaries.

    However, for simplicity and zero CPU cost, we use a non-streaming
    linear interpolation for the window-level resample (the window is
    short enough that the quality is acceptable). For true streaming,
    we keep a small tail buffer.
    """

    def __init__(self, ratio: float):
        """
        Args:
            ratio: output_sr / input_sr (e.g. 16000/40000 = 0.4)
        """
        self.ratio = ratio
        self._tail: np.ndarray | None = None

    def resample(self, x: np.ndarray) -> np.ndarray:
        """Resample 1D float32 array x using linear interpolation.

        Uses the tail from the previous call for continuity at boundaries.
        """
        x = np.asarray(x, dtype=np.float32).ravel()
        if len(x) == 0:
            return x

        n_out = max(1, int(len(x) * self.ratio + 0.5))

        # Time points in input and output domains
        # input time: 0, 1, 2, ..., len(x)-1
        # output time: 0, 1/ratio, 2/ratio, ..., (n_out-1)/ratio
        # We need x_out[i] = interp at t = i / ratio
        t_out = np.arange(n_out, dtype=np.float32) / self.ratio  # float

        # Find left indices
        idx = np.floor(t_out).astype(np.int32)
        idx = np.clip(idx, 0, len(x) - 1)
        idx_next = np.clip(idx + 1, 0, len(x) - 1)

        frac = t_out - idx.astype(np.float32)
        frac = np.clip(frac, 0.0, 1.0)

        x_left = x[idx]
        x_right = x[idx_next]
        y = x_left * (1.0 - frac) + x_right * frac

        return y.astype(np.float32)


@dataclass
class AIVoiceModel:
    name: str
    voice_type: str
    onnx_path: str
    description: str = ""
    loaded: bool = False


@dataclass
class ProcessingState:
    # Pre-allocated ring buffers to avoid list↔numpy O(n²) overhead.
    # Grow only when needed (shouldn't happen in steady state).
    _raw_in: np.ndarray = field(default_factory=lambda: np.zeros(PROCESS_WINDOW * 4, dtype=np.float32))
    _in_len: int = 0
    _raw_out: np.ndarray = field(default_factory=lambda: np.zeros(PROCESS_WINDOW * 4, dtype=np.float32))
    _out_len: int = 0
    prev_output: Optional[np.ndarray] = None
    # SOLA buffer: tail of most recent output for cross-correlation alignment
    sola_buffer: Optional[np.ndarray] = None
    mel_projection: Optional[np.ndarray] = None
    # Rolling RMS for auto-gain: smooths per-window gain to avoid volume jumps
    rolling_in_rms: float = 0.01
    rolling_out_rms: float = 0.01
    # Frame counter for deterministic RVC rnd generation
    frame_idx: int = 0
    _rnd_rng: Optional[np.random.RandomState] = None

    def _ensure_in_capacity(self, extra: int):
        if self._in_len + extra > len(self._raw_in):
            new_buf = np.zeros(self._in_len + extra + PROCESS_WINDOW, dtype=np.float32)
            new_buf[:self._in_len] = self._raw_in[:self._in_len]
            self._raw_in = new_buf

    def _ensure_out_capacity(self, extra: int):
        if self._out_len + extra > len(self._raw_out):
            new_buf = np.zeros(self._out_len + extra + PROCESS_WINDOW, dtype=np.float32)
            new_buf[:self._out_len] = self._raw_out[:self._out_len]
            self._raw_out = new_buf


MODEL_REGISTRY = {
    "hubert_base": {
        "url": "https://huggingface.co/lj1995/VoiceConversionWebUI/resolve/main/onnx/hubert_base.onnx",
        "file": "hubert_base.onnx",
        "desc": "HuBERT base feature extractor (~360 MB)",
    },
    "hifigan_v1": {
        "url": "https://huggingface.co/csukuangfj/sherpa-onnx-hifigan/resolve/main/hifigan_v1.onnx",
        "file": "hifigan_v1.onnx",
        "desc": "HiFi-GAN V1 vocoder (~53 MB ONNX)",
    },
}


# ---- F0 Extraction ----

# Try importing optional F0 backends (w-okada style)
try:
    import pyworld as pw
    _HAS_PYWORLD = True
except ImportError:
    pw = None  # type: ignore
    _HAS_PYWORLD = False

try:
    import torchcrepe
    _HAS_CREPE = True
except ImportError:
    torchcrepe = None  # type: ignore
    _HAS_CREPE = False


def extract_f0_harvest(audio: np.ndarray, sr: int = 16000,
                       f0_min: float = 50.0, f0_max: float = 1100.0,
                       hop_length: int = HUBERT_HOP) -> np.ndarray:
    """F0 extraction using pyworld Harvest (w-okada's default method).

    Harvest is more robust than autocorrelation for speech, especially
    in noisy conditions and at voice boundaries.
    """
    if not _HAS_PYWORLD:
        return extract_f0(audio, sr, f0_min=f0_min, f0_max=f0_max)
    audio = audio.astype(np.float64).squeeze()
    if len(audio) < hop_length * 2:
        return np.array([0.0])
    _f0, t = pw.harvest(audio, sr, f0_floor=f0_min, f0_ceil=f0_max,
                        frame_period=hop_length / sr * 1000)
    f0 = _f0.astype(np.float32)
    f0[f0 <= 0] = 0.0
    return f0


def extract_f0_crepe(audio: np.ndarray, sr: int = 16000,
                     hop_length: int = HUBERT_HOP,
                     f0_min: float = 50.0, f0_max: float = 1100.0) -> np.ndarray:
    """F0 extraction using torchcrepe (deep learning, GPU-accelerated).

    CREPE is more accurate than Harvest but computationally heavier.
    Falls back to Harvest or autocorrelation if torchcrepe is not available.
    """
    if not _HAS_CREPE:
        return extract_f0_harvest(audio, sr, f0_min=f0_min, f0_max=f0_max)
    import torch
    audio_t = torch.from_numpy(audio.astype(np.float32)).unsqueeze(0)
    with torch.no_grad():
        f0 = torchcrepe.predict(
            audio_t, sr, hop_length=hop_length,
            fmin=f0_min, fmax=f0_max,
            batch_size=512, device="cpu",
            return_periodicity=False)
    f0 = f0.squeeze().cpu().numpy().astype(np.float32)
    return f0


def extract_f0(audio: np.ndarray, sr: int = 16000,
               f0_min: float = 50.0, f0_max: float = 1100.0,
               fft_size: int = 1024,
               method: str = "harvest") -> np.ndarray:
    """Unified F0 extraction with automatic backend selection.

    Args:
        method: "harvest" (pyworld, default), "crepe" (torchcrepe),
                or "autocorr" (built-in lightweight)
    """
    if method == "harvest" and _HAS_PYWORLD:
        return extract_f0_harvest(audio, sr, f0_min=f0_min, f0_max=f0_max,
                                  hop_length=HUBERT_HOP)
    if method == "crepe" and _HAS_CREPE:
        return extract_f0_crepe(audio, sr, hop_length=HUBERT_HOP,
                                f0_min=f0_min, f0_max=f0_max)
    if method == "harvest":
        return extract_f0_harvest(audio, sr, f0_min=f0_min, f0_max=f0_max,
                                  hop_length=HUBERT_HOP)

    # Built-in autocorrelation fallback (original implementation)
    audio = audio.astype(np.float32).squeeze()
    n_frames = max(1, (len(audio) - fft_size) // HUBERT_HOP + 1)
    f0 = np.zeros(n_frames, dtype=np.float32)

    min_lag = int(sr / f0_max)
    max_lag = int(sr / f0_min)
    if max_lag >= fft_size:
        max_lag = fft_size - 1

    window = np.hanning(fft_size).astype(np.float32)

    for i in range(n_frames):
        start = i * HUBERT_HOP
        segment = audio[start:start + fft_size]
        if len(segment) < fft_size // 2:
            continue

        rms = np.sqrt(np.dot(segment[:fft_size], segment[:fft_size]) / fft_size + 1e-12)
        if rms < 1e-6:
            continue

        seg = (segment[:fft_size] - np.mean(segment[:fft_size])) * window[:len(segment)]
        seg = seg / (np.sqrt(np.dot(seg, seg) / len(seg)) + 1e-8)

        corr = np.correlate(seg, seg, mode="full")
        corr = corr[len(corr) // 2:len(corr) // 2 + max_lag + 1]
        corr = corr / (corr[0] + 1e-8)

        search = corr[min_lag:max_lag]
        if len(search) < 2:
            continue
        peak_val = np.max(search)
        if peak_val < 0.3:
            continue
        peak = np.argmax(search) + min_lag
        f0[i] = sr / peak

    return f0


# ---- Mel Filterbank ----

def _mel_filterbank(n_mels: int = 80, n_fft: int = 512, sr: int = 16000):
    """Create mel filterbank matrix."""
    f_min, f_max = 0.0, sr / 2.0
    mel_min = 2595.0 * np.log10(1.0 + f_min / 700.0)
    mel_max = 2595.0 * np.log10(1.0 + f_max / 700.0)
    mel_points = np.linspace(mel_min, mel_max, n_mels + 2)
    hz_points = 700.0 * (10.0 ** (mel_points / 2595.0) - 1.0)
    bin_points = np.floor((n_fft + 1) * hz_points / sr).astype(int)
    filters = np.zeros((n_mels, n_fft // 2 + 1))
    for i in range(n_mels):
        for j in range(bin_points[i], bin_points[i + 1]):
            filters[i, j] = (j - bin_points[i]) / max(1, bin_points[i + 1] - bin_points[i])
        for j in range(bin_points[i + 1], bin_points[i + 2]):
            filters[i, j] = (bin_points[i + 2] - j) / max(1, bin_points[i + 2] - bin_points[i + 1])
    return filters


# ---- Griffin-Lim ----

def griffin_lim(mel_spec: np.ndarray, n_iter: int = 32,
                n_fft: int = 512, hop: int = 256,
                mel_filter: Optional[np.ndarray] = None) -> np.ndarray:
    """Griffin-Lim phase reconstruction from mel spectrogram.
    
    Args:
        mel_spec: (n_mels, n_frames) mel spectrogram
    Returns:
        waveform as float32
    """
    if mel_filter is None:
        mel_filter = _mel_filterbank(N_MELS, n_fft, SAMPLE_RATE)
    
    mel_spec = np.maximum(mel_spec, 1e-8)
    n_frames = mel_spec.shape[1]
    
    # Pseudo-inverse of mel filterbank
    mel_inv = np.linalg.pinv(mel_filter)  # (n_fft//2+1, n_mels)
    mag_spec = mel_spec.T @ mel_inv.T  # (n_frames, n_fft//2+1)
    mag_spec = np.maximum(mag_spec, 0.0)
    
    # Griffin-Lim iteration
    angles = np.exp(2j * np.pi * np.random.rand(n_frames, n_fft // 2 + 1))
    for _ in range(n_iter):
        # ISTFT
        spec = mag_spec * angles
        full_spec = np.zeros((n_frames, n_fft), dtype=complex)
        full_spec[:, :n_fft // 2 + 1] = spec
        full_spec[:, n_fft // 2 + 1:] = np.conj(spec[:, 1:-1][:, ::-1])
        
        waveform = np.zeros((n_frames - 1) * hop + n_fft)
        window = np.hanning(n_fft)
        for i in range(n_frames):
            waveform[i * hop:i * hop + n_fft] += np.fft.ifft(full_spec[i]).real * window
        
        # STFT
        frames = np.zeros((n_frames, n_fft))
        for i in range(n_frames):
            segment = waveform[i * hop:i * hop + n_fft]
            frames[i] = segment * window
        
        stft = np.fft.rfft(frames)
        angles = np.exp(1j * np.angle(stft))
    
    return waveform.astype(np.float32)


# ---- Feature Index (w-okada style: training-data-guided conversion) ----

class FeatureIndex:
    """faiss-based feature index for retrieving similar training features.

    w-okada's key innovation: instead of using raw HuBERT features directly,
    blend them with the top-k nearest neighbors from the training dataset's
    feature index. This steers the output toward the target speaker's timbre.
    """

    def __init__(self):
        self._index = None
        self._feats: Optional[np.ndarray] = None  # stored training features (N, D)
        self._nprobe: int = 1

    def load(self, index_path: str, nprobe: int = 1) -> bool:
        try:
            import faiss
        except ImportError:
            print("[index] faiss not installed. Install: pip install faiss-cpu")
            return False

        if not os.path.exists(index_path):
            print(f"[index] File not found: {index_path}")
            return False

        try:
            self._index = faiss.read_index(index_path)
            self._nprobe = nprobe
            # IVF indices need nprobe set
            if hasattr(self._index, 'nprobe'):
                self._index.nprobe = nprobe
            ndim = self._index.d
            ntotal = self._index.ntotal
            print(f"[index] Loaded: {index_path} ({ntotal} vectors, dim={ndim}, nprobe={nprobe})")
            return True
        except Exception as e:
            print(f"[index] Failed to load: {e}")
            self._index = None
            return False

    def search(self, features: np.ndarray, topk: int = 8) -> Optional[np.ndarray]:
        """Search index for top-k nearest neighbors.

        Args:
            features: (T, D) HuBERT features
            topk: number of neighbors to retrieve

        Returns:
            (T, D) blended features, or None if index not loaded
        """
        if self._index is None:
            return None

        # features: (T, D)
        if features.ndim == 2:
            feats = features.astype(np.float32)
        else:
            feats = features.reshape(-1, features.shape[-1]).astype(np.float32)

        T = feats.shape[0]
        scores, idx = self._index.search(feats, topk)  # (T, topk)

        # Reconstruct the nearest neighbor features
        retrieved = np.zeros_like(feats)
        for i in range(T):
            nn_feats = []
            for k in range(topk):
                if idx[i, k] >= 0:
                    nn_feats.append(self._index.reconstruct(int(idx[i, k])))
            if nn_feats:
                # Weighted average: closer neighbors get higher weight
                w = np.exp(-0.5 * scores[i, :len(nn_feats)])
                w = w / (w.sum() + 1e-8)
                retrieved[i] = sum(w[j] * nn_feats[j] for j in range(len(nn_feats)))

        return retrieved.astype(np.float32)

    def blend(self, features: np.ndarray, ratio: float, topk: int = 8) -> np.ndarray:
        """Blend HuBERT features with index-retrieved features.

        Args:
            features: (1, T, D) or (T, D) HuBERT features
            ratio: 0.0 = pure model output, 1.0 = pure index features
            topk: number of neighbors

        Returns:
            Blended features, same shape as input
        """
        if ratio <= 0.01:
            return features

        retrieved = self.search(features, topk=topk)
        if retrieved is None:
            return features

        if features.ndim == 3 and features.shape[0] == 1:
            retrieved = retrieved.reshape(features.shape)

        return features * (1.0 - ratio) + retrieved * ratio

    @property
    def is_loaded(self) -> bool:
        return self._index is not None


# ---- AI Engine ----

class AIEngine:
    """AI voice conversion engine.

    Two modes:
    - Full: HuBERT + VoiceModel + HiFi-GAN (best quality)
    - Lite: HuBERT + MelProjection + Griffin-Lim (works without extra downloads)
    """

    def __init__(self, model_dir: str = "models", f0_method: str = "harvest"):
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(exist_ok=True)

        self._hubert: Optional[ort.InferenceSession] = None
        self._hifigan: Optional[ort.InferenceSession] = None
        self._voice_sessions: dict[str, ort.InferenceSession] = {}
        self._voice_cpu_sessions: dict[str, ort.InferenceSession] = {}
        self._voice_meta: dict[str, AIVoiceModel] = {}
        self.active_model: Optional[str] = None
        self._state = ProcessingState()
        self._providers = self._get_providers()
        self._mel_filter: Optional[np.ndarray] = None
        self._proj_matrix: Optional[np.ndarray] = None
        self.f0_method = f0_method  # "harvest", "crepe", "autocorr"
        self.index_ratio = 0.0      # 0.0 = pure model output, 1.0 = pure index retrieval
        self._feature_index: Optional[FeatureIndex] = None

        print(f"[ai_engine] Providers: {self._providers}, F0: {self.f0_method}")

    def _get_providers(self) -> list[str]:
        available = ort.get_available_providers()
        # CUDA (GPU) first for real-time performance (~10x speedup over CPU).
        # TensorRT is also available but slower to initialize; skip by default.
        # CPU is the ultimate fallback.
        preferred = ["CUDAExecutionProvider", "CPUExecutionProvider"]
        providers = [p for p in preferred if p in available]
        # Log which GPU provider we're using
        gpu_providers = [p for p in providers if p != "CPUExecutionProvider"]
        if gpu_providers:
            print(f"[ai_engine] GPU providers: {gpu_providers}")
        return providers

    def _get_mel_filter(self) -> np.ndarray:
        if self._mel_filter is None:
            self._mel_filter = _mel_filterbank(N_MELS, 512, SAMPLE_RATE)
        return self._mel_filter

    def model_status(self) -> dict:
        return {
            "hubert_loaded": self._hubert is not None,
            "hifigan_loaded": self._hifigan is not None,
            "voice_models": {n: m.loaded for n, m in self._voice_meta.items()},
            "active_model": self.active_model,
            "mode": "full" if self._hifigan else "lite",
            "providers": self._providers,
        }

    def list_local_models(self) -> list[str]:
        base = {v["file"] for v in MODEL_REGISTRY.values()}
        return [str(f) for f in self.model_dir.glob("*.onnx") if f.name not in base]

    # ---- Downloads ----

    def download_models(self) -> bool:
        import urllib.request
        all_ok = True
        for key, info in MODEL_REGISTRY.items():
            dest = self.model_dir / info["file"]
            if dest.exists():
                print(f"[ai_engine] {info['file']} exists, skip.")
                continue
            print(f"[ai_engine] Downloading {info['desc']}...")
            try:
                urllib.request.urlretrieve(info["url"], str(dest))
                print(f"[ai_engine] Done: {info['file']}")
            except Exception as e:
                print(f"[ai_engine] Failed: {e}")
                all_ok = False
        return all_ok

    # ---- Loading ----

    def load_base_models(self) -> bool:
        ok = self._load_hubert()
        ok_hifi = self._load_hifigan()
        # Warm up: run one dummy inference to avoid JIT delay on first real chunk
        if self._hubert is not None:
            try:
                dummy = np.zeros(PROCESS_WINDOW, dtype=np.float32)
                self._hubert.run(None, {self._hubert.get_inputs()[0].name: dummy.reshape(1, -1)})
                print("[ai_engine] HuBERT warmup done")
            except Exception:
                pass
        if self._hifigan is not None:
            try:
                dummy_feat = np.zeros((1, 10, 80), dtype=np.float32)
                self._hifigan.run(None, {self._hifigan.get_inputs()[0].name: dummy_feat})
                print("[ai_engine] HiFi-GAN warmup done")
            except Exception:
                pass
        return ok  # hifigan is optional

    def _load_hubert(self) -> bool:
        hp = self.model_dir / "hubert_base.onnx"
        if not hp.exists():
            print(f"[ai_engine] HuBERT not found at {hp}")
            return False
        try:
            self._hubert = ort.InferenceSession(str(hp), providers=self._providers,
                                                sess_options=self._make_session_opts())
            print(f"[ai_engine] Loaded HuBERT: {hp}")
            self._log_io("HuBERT", self._hubert)
            return True
        except Exception as e:
            print(f"[ai_engine] HuBERT error: {e}")
            return False

    def _load_hifigan(self) -> bool:
        hg = self.model_dir / "hifigan_v1.onnx"
        if not hg.exists():
            print(f"[ai_engine] HiFi-GAN not found (lite mode)")
            return False
        try:
            self._hifigan = ort.InferenceSession(str(hg), providers=self._providers,
                                                  sess_options=self._make_session_opts())
            print(f"[ai_engine] Loaded HiFi-GAN: {hg}")
            return True
        except Exception as e:
            print(f"[ai_engine] HiFi-GAN error: {e}")
            return False

    def load_voice_model(self, onnx_path: str, *, name: Optional[str] = None,
                         voice_type: str = "RVC", description: str = "",
                         set_active: bool = True) -> bool:
        path = Path(onnx_path)
        if not path.exists():
            print(f"[ai_engine] Not found: {onnx_path}")
            return False
        model_name = name or path.stem
        try:
            # GPU-optimized session (CUDA + graph optimizations enabled)
            opts = self._make_session_opts()
            session = ort.InferenceSession(str(path), providers=self._providers,
                                           sess_options=opts)
        except Exception as e:
            print(f"[ai_engine] GPU session failed ({e}), falling back to CPU...")
            # Fallback to CPU only
            try:
                cpu_opts = ort.SessionOptions()
                cpu_opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
                cpu_opts.intra_op_num_threads = 4
                cpu_opts.inter_op_num_threads = 2
                session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"],
                                               sess_options=cpu_opts)
            except Exception as e2:
                print(f"[ai_engine] CPU fallback also failed: {e2}")
                return False
        self._voice_sessions[model_name] = session
        self._voice_meta[model_name] = AIVoiceModel(
            name=model_name, voice_type=voice_type, onnx_path=str(path),
            description=description, loaded=True)
        # Warmup: trigger GPU shader compilation to avoid first-inference jank
        try:
            D = 12
            feed = {}
            for inp in session.get_inputs():
                s = [D if (isinstance(d, str) or d is None) else d for d in inp.shape]
                feed[inp.name] = (
                    np.ones(s, dtype=np.int64) if inp.name in ("pitch", "ds")
                    else np.array([D], dtype=np.int64) if inp.name == "phone_lengths"
                    else np.random.randn(*s).astype(np.float32)
                )
            if feed:
                session.run(None, feed)
                print(f"[ai_engine] Voice model warmup done: '{model_name}'")
        except Exception:
            pass
        print(f"[ai_engine] Voice model: '{model_name}' ({voice_type})")
        if set_active:
            self.active_model = model_name
        return True

    def unload_voice_model(self, name: str):
        self._voice_sessions.pop(name, None)
        self._voice_meta.pop(name, None)
        if self.active_model == name:
            self.active_model = next(iter(self._voice_sessions), None)
        self.reset()

    def set_active(self, name: str) -> bool:
        if name in self._voice_sessions:
            self.active_model = name
            self.reset()
            return True
        return False

    def load_index(self, index_path: str, nprobe: int = 1) -> bool:
        """Load a faiss feature index for the active voice model."""
        self._feature_index = FeatureIndex()
        ok = self._feature_index.load(index_path, nprobe=nprobe)
        if ok:
            print(f"[ai_engine] Feature index loaded for '{self.active_model}'")
        return ok

    def unload_index(self):
        self._feature_index = None

    # ---- Conversion ----

    def convert_float(self, audio_f: np.ndarray, pitch_shift: float = 0.0) -> np.ndarray:
        """Process audio through AI pipeline. float32 [-1,1] in, float32 [-1,1] out.

        Identical to convert() but avoids redundant int16↔float conversions
        for the server-side audio path.
        """
        audio_f = audio_f.astype(np.float32)
        if audio_f.ndim > 1:
            audio_f = audio_f.squeeze()

        n_input = len(audio_f)

        if self._hubert is None:
            return audio_f[:n_input]

        # ---- Accumulate input ----
        self._state._ensure_in_capacity(n_input)
        self._state._raw_in[self._state._in_len:self._state._in_len + n_input] = audio_f
        self._state._in_len += n_input

        if self._state._rnd_rng is None:
            self._state._rnd_rng = np.random.RandomState(42)

        # ---- Process all complete windows ----
        while self._state._in_len >= PROCESS_WINDOW:
            window = self._state._raw_in[:PROCESS_WINDOW].copy()
            self._state._in_len -= OUTPUT_WINDOW
            self._state._raw_in[:self._state._in_len] = \
                self._state._raw_in[OUTPUT_WINDOW:OUTPUT_WINDOW + self._state._in_len]

            try:
                processed = self._process_window(window, pitch_shift)
            except Exception:
                print(f"[ai_engine] window error")
                traceback.print_exc()
                processed = np.zeros(OUTPUT_WINDOW, dtype=np.float32)

            # SOLA overlap-add
            if self._state.prev_output is not None:
                processed = self._sola_align(self._state.prev_output, processed)
            self._state.prev_output = processed.copy()

            m = len(processed)
            self._state._ensure_out_capacity(m)
            self._state._raw_out[self._state._out_len:self._state._out_len + m] = processed
            self._state._out_len += m

        # ---- Deliver exactly n_input samples ----
        if self._state._out_len >= n_input:
            result = self._state._raw_out[:n_input].copy()
            self._state._out_len -= n_input
            self._state._raw_out[:self._state._out_len] = \
                self._state._raw_out[n_input:n_input + self._state._out_len]
        elif self._state._out_len > 0:
            have = self._state._out_len
            fade = np.linspace(1.0, 0.0, have, dtype=np.float32)
            result = np.zeros(n_input, dtype=np.float32)
            result[:have] = self._state._raw_out[:have] * fade
            self._state._out_len = 0
        else:
            result = np.zeros(n_input, dtype=np.float32)

        return np.clip(result, -1.0, 1.0)

    def convert(self, audio: np.ndarray, pitch_shift: float = 0.0) -> np.ndarray:
        """Process audio chunk through the AI pipeline (GPU-accelerated).

        Streaming pipeline:
        1. Accumulate input until PROCESS_WINDOW (4096) samples
        2. HuBERT (12 frames) -> RVC ONNX (4800 samples @ 40kHz)
        3. Resample to 16kHz (~1920 samples per window)
        4. Input hop = OUTPUT_WINDOW (1920), 53% overlap
        5. Cross-fade overlap-add for smooth window transitions
        6. Deliver exactly n_input samples per call
        """
        if audio.dtype == np.int16:
            audio_f = audio.astype(np.float32) / 32768.0
        else:
            audio_f = audio.astype(np.float32)
        if audio_f.ndim > 1:
            audio_f = audio_f.squeeze()

        n_input = len(audio_f)

        if self._hubert is None:
            return self._passthrough(audio, n_input)

        # ---- Accumulate input (pre-allocated numpy buffer, zero list overhead) ----
        self._state._ensure_in_capacity(n_input)
        self._state._raw_in[self._state._in_len:self._state._in_len + n_input] = audio_f
        self._state._in_len += n_input

        # Initialize deterministic RNG if needed
        if self._state._rnd_rng is None:
            self._state._rnd_rng = np.random.RandomState(42)

        # ---- Process all complete windows ----
        while self._state._in_len >= PROCESS_WINDOW:
            window = self._state._raw_in[:PROCESS_WINDOW].copy()
            # Advance: shift buffer left by OUTPUT_WINDOW
            self._state._in_len -= OUTPUT_WINDOW
            self._state._raw_in[:self._state._in_len] = \
                self._state._raw_in[OUTPUT_WINDOW:OUTPUT_WINDOW + self._state._in_len]

            try:
                processed = self._process_window(window, pitch_shift)
            except Exception:
                print(f"[ai_engine] window error")
                traceback.print_exc()
                processed = np.zeros(OUTPUT_WINDOW, dtype=np.float32)

            # SOLA overlap-add (w-okada style): cross-correlate old and new output
            # to find the best alignment, then cross-fade at that position.
            # This eliminates clicks when RVC model output timing shifts between windows.
            if self._state.prev_output is not None:
                processed = self._sola_align(self._state.prev_output, processed)
            self._state.prev_output = processed.copy()

            # ---- Append to output buffer ----
            m = len(processed)
            self._state._ensure_out_capacity(m)
            self._state._raw_out[self._state._out_len:self._state._out_len + m] = processed
            self._state._out_len += m

        # ---- Deliver exactly n_input samples ----
        if self._state._out_len >= n_input:
            result = self._state._raw_out[:n_input].copy()
            self._state._out_len -= n_input
            self._state._raw_out[:self._state._out_len] = \
                self._state._raw_out[n_input:n_input + self._state._out_len]
        elif self._state._out_len > 0:
            # Fade out partial output to avoid clicks
            have = self._state._out_len
            fade = np.linspace(1.0, 0.0, have, dtype=np.float32)
            result = np.zeros(n_input, dtype=np.float32)
            result[:have] = self._state._raw_out[:have] * fade
            self._state._out_len = 0
        else:
            result = np.zeros(n_input, dtype=np.float32)

        result = np.clip(result, -1.0, 1.0)
        return (result * 32767).astype(np.int16)

    def _sola_align(self, prev: np.ndarray, new: np.ndarray) -> np.ndarray:
        """SOLA: cross-correlate to find best alignment, then cross-fade.

        RVC model output timing can shift slightly between overlapping windows.
        Simple cross-fade at a fixed boundary creates clicks when waveforms
        don't match. SOLA finds where the waveforms are most similar before
        blending, producing smooth transitions even when the model's output
        timing drifts.

        Args:
            prev: tail of previous window output (at least SOLA_CROSSFADE samples)
            new:  new window output
        Returns:
            new output with head cross-faded against prev tail at best alignment
        """
        cross = min(SOLA_CROSSFADE, len(new), len(prev))
        search = min(SOLA_SEARCH, len(new) - cross)
        if cross < 64:
            return new

        template = prev[-cross:]  # tail of previous output
        search_region = new[:cross + search]  # head of new + extra for search

        if len(search_region) <= cross:
            # Fallback: simple cross-fade at boundary
            fade_in = np.linspace(0.0, 1.0, cross, dtype=np.float32)
            fade_out = np.linspace(1.0, 0.0, cross, dtype=np.float32)
            new[:cross] = template * fade_out + new[:cross] * fade_in
            return new

        # Cross-correlation to find best alignment offset
        corr = np.correlate(search_region, template, mode='valid')
        best = int(np.argmax(corr))

        # Cross-fade at best alignment
        fade_in = np.linspace(0.0, 1.0, cross, dtype=np.float32)
        fade_out = np.linspace(1.0, 0.0, cross, dtype=np.float32)

        result = new.copy()
        start = best
        end = start + cross
        if end <= len(result):
            result[start:end] = prev[-cross:] * fade_out + new[start:end] * fade_in

        return result

    def _process_window(self, audio: np.ndarray, pitch_shift: float) -> np.ndarray:
        """HuBERT -> RVC VoiceModel -> Linear resample 40kHz->16kHz for one window.

        RVC ONNX model outputs audio at 40000 Hz (400 samples per HuBERT frame,
        where HuBERT runs at 50fps from 16kHz input). We resample to 16000 Hz
        using linear interpolation (streaming-safe, no phase jumps).

        Returns audio waveform as float32.
        """
        # Reflect-pad the window to reduce edge artifacts in HuBERT features.
        # w-okada uses 1s of padding; 1024 samples (64ms) each side is a good
        # balance between quality and speed for real-time use.
        PAD = 1024
        padded = np.pad(audio, (PAD, PAD), mode='reflect')
        pad_frames = PAD // HUBERT_HOP  # ~3 frames per side

        features = self._run_hubert(padded)
        # Trim padded frames: keep only the center frames corresponding to the
        # original unpadded audio. HuBERT's conv receptive field now has real
        # audio context instead of zero-padding at the edges.
        if features.ndim == 3:
            features = features[:, pad_frames:features.shape[1] - pad_frames, :]
        else:
            features = features[pad_frames:features.shape[0] - pad_frames, :]

        # F0 extraction on original audio (no padding needed for pitch detection)
        f0 = extract_f0(audio, SAMPLE_RATE, fft_size=F0_WINDOW, method=self.f0_method)
        nf = features.shape[1] if features.ndim >= 2 else 1
        if len(f0) < nf:
            f0 = np.pad(f0, (0, nf - len(f0)), mode="edge")
        else:
            f0 = f0[:nf]
        if abs(pitch_shift) > 0.01:
            f0 = f0 * (2.0 ** (pitch_shift / 12.0))

        # Feature index blending (w-okada style: steer output toward training data)
        if self._feature_index is not None and self._feature_index.is_loaded and self.index_ratio > 0.01:
            features = self._feature_index.blend(features, self.index_ratio)

        # Voice model (if loaded)
        voice_model_output = None
        if self.active_model and self.active_model in self._voice_sessions:
            voice_model_output = self._run_voice_model(
                self._voice_sessions[self.active_model], features, f0,
                model_name=self.active_model)

        if voice_model_output is not None:
            # RVC model outputs audio waveform at 20kHz directly
            waveform = voice_model_output
        elif self._hifigan is not None and self.active_model:
            waveform = self._run_hifigan(features)
        else:
            waveform = self._hifigan_lite(features, f0, audio)

        # Ensure 1D float32
        waveform = waveform.astype(np.float32).squeeze()

        # RVC outputs at 40kHz, resample to 16kHz for correct pitch/speed.
        # scipy.signal.resample (FFT-based) works well here because the
        # window is short enough and FFT naturally smooths discontinuities.
        from scipy import signal as scipy_signal
        expected_len = int(len(waveform) * SAMPLE_RATE / RVC_INTERNAL_SR)
        waveform = scipy_signal.resample(waveform, expected_len)

        # Auto-gain: RVC output is typically quieter than input.
        # Use rolling average RMS for smooth, consistent volume across windows.
        in_rms = np.sqrt(np.mean(audio.astype(np.float32) ** 2) + 1e-8)
        out_rms = np.sqrt(np.mean(waveform ** 2) + 1e-8)
        alpha = 0.3
        if out_rms > 1e-6 and in_rms > 1e-6:
            self._state.rolling_in_rms = (1 - alpha) * self._state.rolling_in_rms + alpha * in_rms
            self._state.rolling_out_rms = (1 - alpha) * self._state.rolling_out_rms + alpha * out_rms
            if self._state.rolling_out_rms > 1e-6:
                gain = np.clip(self._state.rolling_in_rms / self._state.rolling_out_rms, 0.3, 5.0)
                waveform = waveform * gain

        return waveform.astype(np.float32)

    def _hifigan_lite(self, features: np.ndarray, f0: np.ndarray,
                       audio: np.ndarray) -> np.ndarray:
        """Lite vocoder: project HuBERT features -> mel -> Griffin-Lim."""
        # features: (1, T_f, 768) or (T_f, 768)
        if features.ndim == 3 and features.shape[0] == 1:
            feats = features.squeeze(0)  # (T_f, 768)
        elif features.ndim == 2:
            feats = features
        else:
            feats = features.reshape(-1, features.shape[-1])

        T_feat = feats.shape[0]

        # Project from 768-dim HuBERT to 80-dim mel using cached/dynamic projection
        if self._proj_matrix is None or self._proj_matrix.shape[0] != T_feat:
            # Simple: use PCA-like projection with random init that preserves energy
            rng = np.random.RandomState(42)
            proj = rng.randn(768, N_MELS).astype(np.float32) * 0.02
            # Scale to reasonable mel magnitudes
            mel = feats @ proj
            scale = 1.0 / (np.std(mel) + 1e-6)
            proj = proj * np.sqrt(scale) * 2.0
            self._proj_matrix = proj

        mel = feats @ self._proj_matrix  # (T_f, 80)
        mel = np.tanh(mel) * 10.0  # bring to log-mel range

        # Apply F0-based energy shaping
        f0_expanded = f0[:T_feat] if len(f0) >= T_feat else np.pad(f0, (0, T_feat - len(f0)))
        energy = np.clip(f0_expanded / 200.0, 0.5, 2.0)
        mel = mel * energy[:, np.newaxis]

        # Convert to power mel
        mel = np.exp(np.clip(mel, -10, 3))
        mel = np.maximum(mel, 1e-8)

        # Griffin-Lim
        mel_t = mel.T.astype(np.float64)  # (80, T_f)
        waveform = griffin_lim(mel_t, n_iter=8, mel_filter=self._get_mel_filter())

        # Match length
        target_len = PROCESS_WINDOW
        if len(waveform) < target_len:
            waveform = np.pad(waveform, (0, target_len - len(waveform)))
        elif len(waveform) > target_len:
            waveform = waveform[:target_len]

        return waveform.astype(np.float32)

    # ---- ONNX Inference Steps ----

    def _run_hubert(self, audio: np.ndarray) -> np.ndarray:
        if self._hubert is None:
            raise RuntimeError("HuBERT not loaded")
        audio_in = audio.astype(np.float32).reshape(1, -1)
        input_name = self._hubert.get_inputs()[0].name
        try:
            outs = self._hubert.run(None, {input_name: audio_in})
        except Exception as e:
            # GPU may fail for some ops; fall back to CPU session
            if not hasattr(self, '_hubert_cpu'):
                print(f"[ai_engine] HuBERT GPU failed, creating CPU fallback...")
                hp = str(self.model_dir / "hubert_base.onnx")
                self._hubert_cpu = ort.InferenceSession(
                    hp, providers=["CPUExecutionProvider"],
                    sess_options=self._make_session_opts())
            outs = self._hubert_cpu.run(None, {input_name: audio_in})
        return outs[0]  # (1, T, 768)

    def _run_voice_model(self, session, features, f0, model_name=None):
        """Run voice model ONNX inference.

        Supports two ONNX model formats:
        1. Simple:  hubert_features + f0 -> audio_features
        2. RVC full: phone + phone_lengths + pitch + pitchf + ds + rnd -> audio

        Falls back to CPU if GPU fails (e.g. unsupported op on CUDA).
        """
        # features: (1, T, 768) or (T, 768)
        if features.ndim == 2:
            features = features.reshape(1, *features.shape)
        if f0.ndim == 1:
            f0 = f0.reshape(1, -1)

        input_names = [inp.name for inp in session.get_inputs()]

        # Detect RVC ONNX format (has 'phone' and 'rnd' inputs)
        if "phone" in input_names and "rnd" in input_names:
            T = features.shape[1]
            # phone: (1, T, 768) HuBERT features
            phone = features.astype(np.float32)
            # phone_lengths: (1,) int64
            phone_lengths = np.array([T], dtype=np.int64)
            # pitch: (1, T) int64, map F0 to pitch range [5, 255]
            f0_arr = f0.squeeze()
            pitch = np.clip(f0_arr, 5, 255).astype(np.int64).reshape(1, T)
            # pitchf: (1, T) float32, continuous F0
            pitchf = f0_arr.astype(np.float32).reshape(1, T)
            # ds: (1,) int64 speaker id
            ds = np.array([0], dtype=np.int64)
            # rnd: (1, 192, T) deterministic noise based on frame index.
            # Using frame-index-based rnd ensures overlapping windows get
            # identical noise values for the same frames, producing continuous output.
            rnd = np.zeros((1, 192, T), dtype=np.float32)
            for i in range(T):
                fi = self._state.frame_idx + i
                # Deterministic per-frame noise: seed = base_seed * 10000 + frame_idx
                self._state._rnd_rng.seed(42 * 10000 + fi)
                rnd[0, :, i] = self._state._rnd_rng.randn(192).astype(np.float32)
            # Advance frame counter by the number of NEW frames.
            # Input hop = OUTPUT_WINDOW (1920), so new frames per step = 1920/320 = 6.
            new_frames = OUTPUT_WINDOW // HUBERT_HOP
            self._state.frame_idx += new_frames

            feed = {
                "phone": phone,
                "phone_lengths": phone_lengths,
                "pitch": pitch,
                "pitchf": pitchf,
                "ds": ds,
                "rnd": rnd,
            }
            _first = not hasattr(self, '_voice_dbg_printed')
            if _first:
                print(f"[ai_engine] RVC feed shapes (T={T}): "
                      + ", ".join(f"{k}={v.shape}|{v.dtype}" for k, v in feed.items()))
                # Print expected inputs from session
                for inp in session.get_inputs():
                    print(f"  model expects: {inp.name} shape={inp.shape} type={inp.type}")
                self._voice_dbg_printed = True
            try:
                outs = session.run(None, feed)
            except Exception as e:
                session = self._fallback_cpu_session(session, model_name, e)
                outs = session.run(None, feed)
            result = outs[0]  # (1, 1, audio_len) or (1, audio_len)
            if result.ndim >= 2 and result.shape[0] == 1:
                result = result.squeeze(0)
            if result.ndim == 2:
                result = result.squeeze(0)
            return result

        # Simple format fallback
        feed = {}
        for inp in session.get_inputs():
            nl = inp.name.lower()
            if "f0" in nl or "pitch" in nl:
                v = f0.reshape(1, -1, 1) if f0.ndim == 1 else f0
                feed[inp.name] = v.astype(np.float32)
            else:
                v = features.reshape(1, *features.shape) if features.ndim == 2 else features
                feed[inp.name] = v.astype(np.float32)
        try:
            outs = session.run(None, feed)
        except Exception as e:
            session = self._fallback_cpu_session(session, model_name, e)
            outs = session.run(None, feed)
        result = outs[0]
        if result.ndim >= 3 and result.shape[0] == 1:
            result = result.squeeze(0)
        return result

    def _run_hifigan(self, features: np.ndarray) -> np.ndarray:
        if self._hifigan is None:
            raise RuntimeError("HiFi-GAN not loaded")
        feat_in = features.astype(np.float32)
        if feat_in.ndim == 2:
            feat_in = feat_in.reshape(1, *feat_in.shape)
        expected = self._hifigan.get_inputs()[0].shape
        if expected and len(expected) >= 3:
            if expected[1] and feat_in.shape[2] == expected[1] and feat_in.shape[1] != expected[1]:
                feat_in = np.transpose(feat_in, (0, 2, 1))
        input_name = self._hifigan.get_inputs()[0].name
        outs = self._hifigan.run(None, {input_name: feat_in})
        waveform = outs[0]
        while waveform.ndim >= 2 and waveform.shape[0] == 1:
            waveform = waveform.squeeze(0)
        return waveform.astype(np.float32)

    @staticmethod
    def _safe_err(err: Exception) -> str:
        """Encoding-safe error string. ONNX errors may contain GBK bytes."""
        parts = [type(err).__name__]
        for a in err.args:
            if isinstance(a, bytes):
                try:
                    parts.append(a.decode("utf-8"))
                except UnicodeDecodeError:
                    try:
                        parts.append(a.decode("gbk"))
                    except Exception:
                        parts.append(str(a)[:200])
            else:
                try:
                    parts.append(str(a))
                except Exception:
                    parts.append(repr(a))
        return " ".join(parts)[:500]

    def _fallback_cpu_session(self, session, model_name, error):
        """If GPU fails, switch this model to CPU and return the CPU session."""
        if model_name and model_name in self._voice_cpu_sessions:
            return self._voice_cpu_sessions[model_name]
        # If already on CPU, don't retry — re-raise so caller can handle
        sess_providers = session.get_providers()
        if "CPUExecutionProvider" in sess_providers and "CUDAExecutionProvider" not in sess_providers:
            raise error
        if not model_name:
            raise error
        print(f"[ai_engine] GPU failed for '{model_name}', switching to CPU")
        print(f"  reason: {self._safe_err(error)}")
        path = self._voice_meta[model_name].onnx_path
        cpu_opts = ort.SessionOptions()
        cpu_opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        cpu_opts.intra_op_num_threads = 4
        cpu_sess = ort.InferenceSession(path, providers=["CPUExecutionProvider"],
                                         sess_options=cpu_opts)
        self._voice_cpu_sessions[model_name] = cpu_sess
        return cpu_sess

    # ---- State ----

    def warmup(self, rounds: int = 3):
        """Pre-run the full pipeline to compile GPU kernels and fill internal buffers.

        Without this, the first real audio window triggers CUDA kernel compilation
        (~1400ms), which blocks the processing thread and starves the output ring.
        After warmup, window processing drops to ~115ms.
        """
        if self._hubert is None or self.active_model is None:
            return
        dummy = np.random.randint(-16000, 16000, PROCESS_WINDOW, dtype=np.int16)
        self._state = ProcessingState()
        for _ in range(rounds):
            try:
                self._process_window(dummy.astype(np.float32) / 32768.0, 0.0)
            except Exception:
                pass
        self.reset()
        # Prime: feed enough audio to fill the internal output buffer with real data.
        # After PROCESS_WINDOW samples accumulate, the first window runs and fills
        # the output buffer with 1920 samples. We then feed a few more chunks so
        # subsequent convert() calls don't return zeros.
        for _ in range(20):
            self.convert(np.random.randint(-8000, 8000, 320, dtype=np.int16), 0.0)

    def reset(self):
        self._state = ProcessingState()

    # ---- Helpers ----

    def _make_session_opts(self) -> ort.SessionOptions:
        opts = ort.SessionOptions()
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        opts.intra_op_num_threads = 2
        opts.inter_op_num_threads = 2
        opts.enable_profiling = False
        # Suppress non-critical warnings (memcpy nodes, scatter_nd)
        opts.log_severity_level = 3  # ERROR only
        if "CUDAExecutionProvider" in self._providers:
            opts.add_session_config_entry("cudnn_conv_algo_search", "DEFAULT")
        return opts

    def _log_io(self, label, session):
        ins = [(i.name, i.shape) for i in session.get_inputs()]
        outs = [(o.name, o.shape) for o in session.get_outputs()]
        print(f"  {label} in: {ins}  out: {outs}")

    def _passthrough(self, audio, n):
        if audio.dtype == np.int16:
            return audio[:n]
        return (np.clip(audio[:n], -1.0, 1.0) * 32767).astype(np.int16)

    def get_model_slot_info(self, slot_offset: int = 10) -> list[dict]:
        slots = []
        for i, (name, meta) in enumerate(self._voice_meta.items()):
            slots.append({
                "slot": slot_offset + i,
                "voiceChangerType": meta.voice_type,
                "name": meta.name,
                "description": meta.description or f"{meta.voice_type} model",
            })
        return slots


def download_models(model_dir: str = "models") -> bool:
    engine = AIEngine(model_dir=model_dir)
    return engine.download_models()


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "download":
        ok = download_models()
        print(f"\nBase models: {'OK' if ok else 'FAILED'}")
    else:
        engine = AIEngine()
        print(f"\nStatus: {engine.model_status()}")
        print(f"Local models: {engine.list_local_models()}")
        print("\nUsage:")
        print("  python ai_engine.py download   # download base ONNX models")
        print("  python ai_engine.py            # show status")
