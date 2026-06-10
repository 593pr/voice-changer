"""Real-time audio effects processor."""
import numpy as np
from scipy import signal
from dataclasses import dataclass, field

@dataclass
class AudioState:
    """Mutable effect state for real-time processing."""
    # Delay lines for reverb/echo
    delay_buf: np.ndarray = field(default_factory=lambda: np.zeros(48000, dtype=np.float32))
    delay_pos: int = 0
    # Comb filters for reverb
    comb_bufs: list = field(default_factory=list)
    comb_pos: list = field(default_factory=list)
    # Allpass buffers
    ap_bufs: list = field(default_factory=list)

class AudioEffects:
    def __init__(self, sample_rate: int = 16000):
        self.sr = sample_rate
        self.state = AudioState()

    def reset(self):
        self.state = AudioState()
        self._init_reverb()

    def _init_reverb(self):
        """Initialize Schroeder reverb delay lines."""
        # Comb filter delays (prime numbers for decorrelation)
        comb_delays = [int(self.sr * d) for d in [0.0297, 0.0371, 0.0411, 0.0437]]
        self.state.comb_bufs = [np.zeros(d, dtype=np.float32) for d in comb_delays]
        self.state.comb_pos = [0] * len(comb_delays)
        # Allpass delays
        ap_delays = [int(self.sr * d) for d in [0.005, 0.0017]]
        self.state.ap_bufs = [np.zeros(d, dtype=np.float32) for d in ap_delays]

    def pitch_shift(self, audio: np.ndarray, semitones: float) -> np.ndarray:
        """Pitch shift by N semitones using resampling + time stretching."""
        if abs(semitones) < 0.01:
            return audio.copy()

        factor = 2.0 ** (semitones / 12.0)  # e.g., +12 = 2x frequency

        # Resample to change pitch (stretch/shrink)
        n = len(audio)
        new_n = max(1, int(n / factor))
        indices = np.linspace(0, n - 1, new_n)
        stretched = np.interp(indices, np.arange(n), audio.astype(np.float32))

        # Bring back to original length via resampling
        indices2 = np.linspace(0, len(stretched) - 1, n)
        result = np.interp(indices2, np.arange(len(stretched)), stretched)

        return result.astype(np.float32)

    def reverb(self, audio: np.ndarray, mix: float = 0.3) -> np.ndarray:
        """Schroeder reverb: 4 comb filters + 2 allpass filters."""
        if mix <= 0.01:
            return audio.copy()

        audio_f = audio.astype(np.float32) / 32768.0
        n = len(audio_f)

        # Comb filters
        comb_out = np.zeros(n, dtype=np.float32)
        for i, buf in enumerate(self.state.comb_bufs):
            for j in range(n):
                pos = self.state.comb_pos[i]
                delayed = buf[pos]
                buf[pos] = audio_f[j] + 0.84 * delayed
                comb_out[j] += delayed
                self.state.comb_pos[i] = (pos + 1) % len(buf)

        comb_out *= 0.25  # attenuate

        # Allpass filters
        ap_out = comb_out.copy()
        for buf in self.state.ap_bufs:
            for j in range(n):
                delayed = buf[0]
                buf[:-1] = buf[1:]
                buf[-1] = ap_out[j] + 0.5 * delayed
                ap_out[j] = delayed - 0.5 * ap_out[j]

        # Mix
        result = (1.0 - mix) * audio_f + mix * ap_out
        result = np.clip(result, -1.0, 1.0)
        return (result * 32767).astype(np.int16)

    def echo(self, audio: np.ndarray, delay_ms: float = 150, feedback: float = 0.4, mix: float = 0.4) -> np.ndarray:
        """Simple delay-based echo."""
        if mix <= 0.01:
            return audio.copy()

        delay_samples = int(self.sr * delay_ms / 1000)
        delay_samples = max(1, min(delay_samples, len(self.state.delay_buf)))

        audio_f = audio.astype(np.float32) / 32768.0
        n = len(audio_f)
        result = np.zeros(n, dtype=np.float32)

        for j in range(n):
            pos = self.state.delay_pos
            delayed = self.state.delay_buf[pos]
            self.state.delay_buf[pos] = audio_f[j] + feedback * delayed
            result[j] = audio_f[j] + mix * delayed
            self.state.delay_pos = (self.state.delay_pos + 1) % delay_samples

        result = np.clip(result, -1.0, 1.0)
        return (result * 32767).astype(np.int16)

    def robot(self, audio: np.ndarray, freq: float = 80) -> np.ndarray:
        """Ring modulation for robot voice effect."""
        audio_f = audio.astype(np.float32) / 32768.0
        n = len(audio_f)
        t = np.arange(n) / self.sr
        carrier = np.sin(2 * np.pi * freq * t)
        result = audio_f * carrier
        result = np.clip(result * 1.5, -1.0, 1.0)
        return (result * 32767).astype(np.int16)

    def chorus(self, audio: np.ndarray, depth_ms: float = 5.0, rate: float = 0.5, mix: float = 0.5) -> np.ndarray:
        """Simple chorus effect with modulated delay."""
        audio_f = audio.astype(np.float32) / 32768.0
        n = len(audio_f)
        depth = int(self.sr * depth_ms / 1000)
        result = np.zeros(n, dtype=np.float32)

        for j in range(n):
            mod = int(depth * (0.5 + 0.5 * np.sin(2 * np.pi * rate * j / self.sr)))
            delay_pos = (self.state.delay_pos - mod) % len(self.state.delay_buf)
            delayed = self.state.delay_buf[delay_pos]
            self.state.delay_buf[self.state.delay_pos] = audio_f[j]
            result[j] = audio_f[j] + mix * delayed
            self.state.delay_pos = (self.state.delay_pos + 1) % len(self.state.delay_buf)

        result = np.clip(result, -1.0, 1.0)
        return (result * 32767).astype(np.int16)

    def eq_lowpass(self, audio: np.ndarray, cutoff: float = 4000) -> np.ndarray:
        """Simple low-pass filter."""
        if cutoff >= self.sr / 2 - 100:
            return audio.copy()
        audio_f = audio.astype(np.float32)
        nyq = self.sr / 2
        b, a = signal.butter(4, cutoff / nyq, btype="low")
        filtered = signal.lfilter(b, a, audio_f)
        return filtered.astype(np.int16)


    def flanger(self, audio: np.ndarray, depth_ms: float = 3.0, rate: float = 0.3, mix: float = 0.6) -> np.ndarray:
        """Flanger: very short modulated delay for jet-plane whoosh effect."""
        audio_f = audio.astype(np.float32) / 32768.0
        n = len(audio_f)
        min_delay = int(self.sr * 0.001)  # 1ms
        max_delay = int(self.sr * depth_ms / 1000)
        result = np.zeros(n, dtype=np.float32)
        for j in range(n):
            mod = int(min_delay + (max_delay - min_delay) * (0.5 + 0.5 * np.sin(2 * np.pi * rate * j / self.sr)))
            delay_pos = (self.state.delay_pos - mod) % len(self.state.delay_buf)
            delayed = self.state.delay_buf[delay_pos]
            self.state.delay_buf[self.state.delay_pos] = audio_f[j]
            result[j] = audio_f[j] + mix * delayed
            self.state.delay_pos = (self.state.delay_pos + 1) % len(self.state.delay_buf)
        result = np.clip(result, -1.0, 1.0)
        return (result * 32767).astype(np.int16)

    def tremolo(self, audio: np.ndarray, rate: float = 5.0, depth: float = 0.7) -> np.ndarray:
        """Amplitude modulation for pulsating tremolo effect."""
        audio_f = audio.astype(np.float32) / 32768.0
        n = len(audio_f)
        t = np.arange(n) / self.sr
        mod = 1.0 - depth * (0.5 + 0.5 * np.sin(2 * np.pi * rate * t))
        result = audio_f * mod
        result = np.clip(result, -1.0, 1.0)
        return (result * 32767).astype(np.int16)

    def distortion(self, audio: np.ndarray, drive: float = 3.0) -> np.ndarray:
        """Soft-clipping distortion with adjustable drive."""
        audio_f = audio.astype(np.float32) / 32768.0
        drive = max(0.1, drive)
        result = np.tanh(audio_f * drive)
        # Blend with some dry signal
        result = np.clip(result * 1.2, -1.0, 1.0)
        return (result * 32767).astype(np.int16)

    def bitcrusher(self, audio: np.ndarray, bits: int = 6, downsample: int = 4) -> np.ndarray:
        """Reduce bit depth and sample rate for crunchy 8-bit sound."""
        audio_f = audio.astype(np.float32) / 32768.0
        # Bit reduction
        levels = 2 ** max(1, bits)
        crushed = np.round(audio_f * levels) / levels
        # Sample rate reduction (sample-and-hold)
        result = np.zeros_like(crushed)
        for j in range(0, len(crushed), max(1, downsample)):
            end = min(j + downsample, len(crushed))
            result[j:end] = crushed[j]
        result = np.clip(result * 1.5, -1.0, 1.0)
        return (result * 32767).astype(np.int16)

    def wah_wah(self, audio: np.ndarray, rate: float = 1.0, q: float = 3.0) -> np.ndarray:
        """Auto-wah: sweeping bandpass filter driven by a low-frequency oscillator."""
        audio_f = audio.astype(np.float32) / 32768.0
        n = len(audio_f)
        nyq = self.sr / 2
        t = np.arange(n) / self.sr
        center_freq = 300 + 2700 * (0.5 + 0.5 * np.sin(2 * np.pi * rate * t))
        result = np.zeros(n, dtype=np.float32)
        chunk = 256
        for start in range(0, n, chunk):
            end = min(start + chunk, n)
            fc = np.mean(center_freq[start:end])
            low = max(40, fc * 0.6) / nyq
            high = min(nyq - 10, fc * 2.5) / nyq
            if low >= high or low <= 0 or high >= 1:
                result[start:end] = audio_f[start:end]
                continue
            try:
                b, a = signal.butter(2, [low, high], btype='band')
                chunk_data = audio_f[start:end]
                if len(chunk_data) > max(len(a), len(b)) * 2:
                    result[start:end] = signal.lfilter(b, a, chunk_data)
                else:
                    result[start:end] = chunk_data
            except Exception:
                result[start:end] = audio_f[start:end]
        result = np.clip(result * 1.3, -1.0, 1.0)
        return (result * 32767).astype(np.int16)

    # ---- New effects: dramatic voice transformations ----

    def alien(self, audio: np.ndarray, mix: float = 0.8) -> np.ndarray:
        """Alien voice: ring mod + pitch shift + formant shift via spectral warping."""
        audio_f = audio.astype(np.float32) / 32768.0
        n = len(audio_f)
        # Ring modulation at high frequency
        t = np.arange(n) / self.sr
        carrier = np.sin(2 * np.pi * 120 * t) + 0.5 * np.sin(2 * np.pi * 300 * t)
        result = audio_f * carrier
        # Pitch shift up by resampling
        factor = 1.6
        new_n = max(1, int(n / factor))
        indices = np.linspace(0, n - 1, new_n)
        stretched = np.interp(indices, np.arange(n), result)
        indices2 = np.linspace(0, len(stretched) - 1, n)
        result = np.interp(indices2, np.arange(len(stretched)), stretched)
        # Blend
        result = (1.0 - mix) * audio_f + mix * result
        result = np.clip(result * 1.5, -1.0, 1.0)
        return (result * 32767).astype(np.int16)

    def phone(self, audio: np.ndarray) -> np.ndarray:
        """Telephone / lofi voice: aggressive bandpass + mild distortion."""
        audio_f = audio.astype(np.float32) / 32768.0
        nyq = self.sr / 2
        # Sharp bandpass 300-3400 Hz (telephone band)
        try:
            b, a = signal.butter(4, [300 / nyq, 3400 / nyq], btype='band')
            result = signal.lfilter(b, a, audio_f)
        except Exception:
            result = audio_f.copy()
        # Add mild clipping for lofi crunch
        result = np.tanh(result * 2.5)
        result = np.clip(result * 1.4, -1.0, 1.0)
        return (result * 32767).astype(np.int16)

    def demon(self, audio: np.ndarray, drive: float = 5.0) -> np.ndarray:
        """Demon voice: extreme pitch down + heavy distortion + sub-bass boost."""
        audio_f = audio.astype(np.float32) / 32768.0
        n = len(audio_f)
        # Pitch down by 7 semitones
        factor = 2.0 ** (-7.0 / 12.0)
        new_n = max(1, int(n / factor))
        indices = np.linspace(0, n - 1, new_n)
        stretched = np.interp(indices, np.arange(n), audio_f)
        indices2 = np.linspace(0, len(stretched) - 1, n)
        result = np.interp(indices2, np.arange(len(stretched)), stretched)
        # Heavy distortion
        result = np.tanh(result * drive)
        # Boost lows
        try:
            b, a = signal.butter(2, 500 / (self.sr / 2), btype='low')
            lows = signal.lfilter(b, a, result)
            result = result * 0.3 + lows * 1.2
        except Exception:
            pass
        result = np.clip(result * 1.5, -1.0, 1.0)
        return (result * 32767).astype(np.int16)

    def chipmunk(self, audio: np.ndarray) -> np.ndarray:
        """Chipmunk voice: extreme pitch up + speed increase."""
        audio_f = audio.astype(np.float32) / 32768.0
        n = len(audio_f)
        # Pitch up by 12 semitones (one octave)
        factor = 2.0
        new_n = max(1, int(n / factor))
        indices = np.linspace(0, n - 1, new_n)
        stretched = np.interp(indices, np.arange(n), audio_f)
        indices2 = np.linspace(0, len(stretched) - 1, n)
        result = np.interp(indices2, np.arange(len(stretched)), stretched)
        # Add slight ring mod for "chipmunk" character
        t = np.arange(n) / self.sr
        result = result * (1.0 + 0.15 * np.sin(2 * np.pi * 40 * t))
        result = np.clip(result * 1.3, -1.0, 1.0)
        return (result * 32767).astype(np.int16)

    def underwater(self, audio: np.ndarray) -> np.ndarray:
        """Underwater / muffled voice: heavy lowpass + slow tremolo + reverb-like blur."""
        audio_f = audio.astype(np.float32) / 32768.0
        n = len(audio_f)
        nyq = self.sr / 2
        # Heavy lowpass
        try:
            b, a = signal.butter(4, 800 / nyq, btype='low')
            result = signal.lfilter(b, a, audio_f)
        except Exception:
            result = audio_f.copy()
        # Slow tremolo for "underwater" pulse
        t = np.arange(n) / self.sr
        mod = 1.0 - 0.3 * (0.5 + 0.5 * np.sin(2 * np.pi * 1.5 * t))
        result = result * mod
        # Add slight reverb tail via simple comb
        delay_samples = int(self.sr * 0.04)
        delayed = np.zeros(n, dtype=np.float32)
        for j in range(n):
            pos = self.state.delay_pos
            d = self.state.delay_buf[pos]
            self.state.delay_buf[pos] = result[j] + 0.5 * d
            delayed[j] = d
            self.state.delay_pos = (self.state.delay_pos + 1) % max(1, min(delay_samples, len(self.state.delay_buf)))
        result = result * 0.7 + delayed * 0.3
        result = np.clip(result * 1.2, -1.0, 1.0)
        return (result * 32767).astype(np.int16)

    def vibrato(self, audio: np.ndarray, rate: float = 5.0, depth_ms: float = 4.0, mix: float = 0.7) -> np.ndarray:
        """Pitch modulation via sinusoidal delay for vibrato/trill effect."""
        audio_f = audio.astype(np.float32) / 32768.0
        n = len(audio_f)
        depth = int(self.sr * depth_ms / 1000)
        result = np.zeros(n, dtype=np.float32)
        for j in range(n):
            mod = int(depth * np.sin(2 * np.pi * rate * j / self.sr))
            delay_pos = (self.state.delay_pos + mod) % len(self.state.delay_buf)
            delayed = self.state.delay_buf[delay_pos]
            self.state.delay_buf[self.state.delay_pos] = audio_f[j]
            result[j] = (1.0 - mix) * audio_f[j] + mix * delayed
            self.state.delay_pos = (self.state.delay_pos + 1) % len(self.state.delay_buf)
        result = np.clip(result, -1.0, 1.0)
        return (result * 32767).astype(np.int16)

    def phaser(self, audio: np.ndarray, rate: float = 0.4, depth: float = 0.7, mix: float = 0.6) -> np.ndarray:
        """Phaser: sweeping notch filters via all-pass chain for psychedelic whoosh."""
        audio_f = audio.astype(np.float32) / 32768.0
        n = len(audio_f)
        num_stages = 4
        ap_bufs = [np.zeros(6, dtype=np.float32) for _ in range(num_stages)]
        result = np.zeros(n, dtype=np.float32)
        for j in range(n):
            t = j / self.sr
            lfo = 0.5 + 0.5 * np.sin(2 * np.pi * rate * t)
            g = 0.3 + lfo * 0.7  # modulation depth [0.3, 1.0]
            sample = audio_f[j]
            # All-pass chain
            for stage in range(num_stages):
                buf = ap_bufs[stage]
                delayed = buf[0]
                buf[:-1] = buf[1:]
                buf[-1] = sample + g * delayed
                sample = delayed - g * buf[-1]
            result[j] = (1.0 - mix) * audio_f[j] + mix * sample
        result = np.clip(result * 1.2, -1.0, 1.0)
        return (result * 32767).astype(np.int16)

    def compressor(self, audio: np.ndarray, threshold: float = 0.3, ratio: float = 4.0, makeup: float = 1.5) -> np.ndarray:
        """Dynamic range compressor: reduces loud peaks, boosts quiet parts."""
        audio_f = audio.astype(np.float32) / 32768.0
        n = len(audio_f)
        result = np.zeros(n, dtype=np.float32)
        for j in range(n):
            x = audio_f[j]
            abs_x = abs(x) + 1e-10
            if abs_x > threshold:
                gain = threshold + (abs_x - threshold) / ratio
                x = np.sign(x) * gain
            result[j] = x * makeup
        result = np.clip(result, -1.0, 1.0)
        return (result * 32767).astype(np.int16)

    def autotune(self, audio: np.ndarray, semitones: float = 0.0, snap: float = 1.0) -> np.ndarray:
        """Auto-tune: quantize pitch to nearest semitone with adjustable snap strength."""
        audio_f = audio.astype(np.float32) / 32768.0
        n = len(audio_f)
        if snap < 0.01:
            return audio.copy()
        # Simple F0-based pitch snapping
        f0 = np.zeros(n, dtype=np.float32)
        window = 1024
        hop = 256
        n_frames = max(1, (n - window) // hop + 1)
        f0_frames = np.zeros(n_frames, dtype=np.float32)
        for i in range(n_frames):
            start = i * hop
            segment = audio_f[start:start + window]
            if len(segment) < window // 2:
                break
            rms = np.sqrt(np.mean(segment ** 2) + 1e-12)
            if rms < 1e-4:
                continue
            seg = segment * np.hanning(len(segment))
            min_lag = int(self.sr / 1000)
            max_lag = int(self.sr / 50)
            corr = np.correlate(seg, seg, mode="full")
            corr = corr[len(corr) // 2:len(corr) // 2 + max_lag + 1]
            corr = corr / (corr[0] + 1e-8)
            if max_lag >= min_lag:
                search = corr[min_lag:max_lag + 1]
                peak = np.argmax(search) + min_lag
                f0_frames[i] = self.sr / max(1, peak)
        # Expand F0 to sample level
        for i in range(n_frames):
            start = i * hop
            end = min(start + hop, n)
            f0[start:end] = f0_frames[i]
        # Snap to nearest semitone
        valid = f0 > 10
        if valid.any():
            midi = 69 + 12 * np.log2(np.where(valid, f0, 440) / 440.0)
            snapped_midi = np.round(midi)
            snapped_f0 = 440.0 * (2.0 ** ((snapped_midi - 69) / 12.0))
            snapped_f0 = np.where(valid, snapped_f0, 0)
            # Mix between original and snapped
            target_f0 = f0 * (1.0 - snap) + snapped_f0 * snap
            ratio = np.ones(n, dtype=np.float32)
            safe = (f0 > 10) & (target_f0 > 10)
            ratio[safe] = f0[safe] / target_f0[safe]
            ratio = np.clip(ratio, 0.5, 2.0)
            new_n = max(1, int(n / np.mean(ratio[safe]) if safe.any() else n))
            # Apply by pitch shifting each segment
            indices = np.linspace(0, n - 1, new_n)
            stretched = np.interp(indices, np.arange(n), audio_f)
            indices2 = np.linspace(0, len(stretched) - 1, n)
            result = np.interp(indices2, np.arange(len(stretched)), stretched)
        else:
            result = audio_f
        result = np.clip(result, -1.0, 1.0)
        return (result * 32767).astype(np.int16)

    def ringmod(self, audio: np.ndarray, freq: float = 400, mix: float = 0.7) -> np.ndarray:
        """Ring modulation: multiplies signal by a carrier for metallic/bell tones."""
        audio_f = audio.astype(np.float32) / 32768.0
        n = len(audio_f)
        t = np.arange(n) / self.sr
        carrier = np.sin(2 * np.pi * freq * t)
        modulated = audio_f * carrier
        result = (1.0 - mix) * audio_f + mix * modulated
        result = np.clip(result * 1.3, -1.0, 1.0)
        return (result * 32767).astype(np.int16)

    def noise_gate(self, audio: np.ndarray, threshold: float = 0.001,
                   attack_ms: float = 2.0, release_ms: float = 60.0) -> np.ndarray:
        """Noise gate: smooth attenuation of signal below threshold.

        attack_ms: how fast the gate opens (ms) — very short to catch transients
        release_ms: how fast the gate closes (ms) — longer to avoid chopping speech tails
        """
        if threshold <= 0:
            return audio

        audio_f = audio.astype(np.float32) / 32768.0
        result_f = self.noise_gate_float(audio_f, threshold, attack_ms, release_ms)
        return (result_f * 32767).astype(np.int16)

    def noise_gate_float(self, audio_f: np.ndarray, threshold: float = 0.001,
                         attack_ms: float = 2.0, release_ms: float = 60.0) -> np.ndarray:
        """Noise gate for float32 [-1,1] audio. Returns float32 [-1,1]."""
        if threshold <= 0:
            return audio_f

        n = len(audio_f)
        env = np.zeros(n, dtype=np.float32)
        attack_coeff = np.exp(-1.0 / max(attack_ms / 1000.0 * self.sr, 1))
        release_coeff = np.exp(-1.0 / max(release_ms / 1000.0 * self.sr, 1))

        env[0] = abs(audio_f[0])
        for i in range(1, n):
            coeff = attack_coeff if abs(audio_f[i]) > env[i - 1] else release_coeff
            env[i] = coeff * env[i - 1] + (1.0 - coeff) * abs(audio_f[i])

        knee = threshold * 0.6
        low = max(threshold - knee, 0.0)
        high = threshold + knee
        gain = np.clip((env - low) / max(high - low, 1e-10), 0.0, 1.0)

        return audio_f * gain

    # Map slot index to effect type (must match DSP_EFFECTS in real_server.py)
    _SLOT_EFFECTS = ["pitch", "robot", "reverb", "echo", "chorus",
                     "flanger", "tremolo", "distortion", "bitcrusher", "wah",
                     "alien", "phone", "demon", "chipmunk", "underwater",
                     "vibrato", "phaser", "compressor", "autotune", "ringmod"]

    def _apply_one(self, audio: np.ndarray, effect_type: str, settings: dict) -> np.ndarray:
        """Apply a single effect to audio. Returns processed audio."""
        if effect_type == "pitch":
            pitch = float(settings.get("pitch", 0))
            if abs(pitch) > 0.01:
                return self.pitch_shift(audio, pitch)
        elif effect_type == "robot":
            formant = float(settings.get("formant", -3))
            return self.robot(audio, 60 + abs(formant) * 15)
        elif effect_type == "reverb":
            mix = max(0, min(1, float(settings.get("indexRatio", 0.3))))
            return self.reverb(audio, mix)
        elif effect_type == "echo":
            return self.echo(audio, 150, 0.35, 0.4)
        elif effect_type == "chorus":
            return self.chorus(audio, 5.0, 0.5, 0.5)
        elif effect_type == "flanger":
            return self.flanger(audio, 3.0, 0.3, 0.6)
        elif effect_type == "tremolo":
            rate = float(settings.get("tone", 5))
            return self.tremolo(audio, max(1, abs(rate)), 0.7)
        elif effect_type == "distortion":
            drive = float(settings.get("indexRatio", 3))
            return self.distortion(audio, max(0.5, drive * 10))
        elif effect_type == "bitcrusher":
            return self.bitcrusher(audio, 6, 4)
        elif effect_type == "wah":
            rate = float(settings.get("tone", 1))
            return self.wah_wah(audio, max(0.2, abs(rate)), 3.0)
        elif effect_type == "alien":
            return self.alien(audio, 0.8)
        elif effect_type == "phone":
            return self.phone(audio)
        elif effect_type == "demon":
            drive = float(settings.get("indexRatio", 5))
            return self.demon(audio, max(1, drive * 10))
        elif effect_type == "chipmunk":
            return self.chipmunk(audio)
        elif effect_type == "underwater":
            return self.underwater(audio)
        elif effect_type == "vibrato":
            rate = float(settings.get("tone", 5))
            return self.vibrato(audio, max(1, abs(rate)), 4.0, 0.7)
        elif effect_type == "phaser":
            rate = float(settings.get("tone", 0.4))
            return self.phaser(audio, max(0.1, abs(rate)), 0.7, 0.6)
        elif effect_type == "compressor":
            drive = float(settings.get("indexRatio", 0.3))
            return self.compressor(audio, max(0.05, drive), 4.0, 1.5)
        elif effect_type == "autotune":
            snap = float(settings.get("indexRatio", 0.8))
            return self.autotune(audio, 0.0, max(0, min(1, snap)))
        elif effect_type == "ringmod":
            freq = 200 + float(settings.get("tone", 5)) * 80
            return self.ringmod(audio, max(50, abs(freq)), 0.7)
        return audio.copy()

    def apply_chain(self, audio: np.ndarray, settings: dict) -> np.ndarray:
        """Apply a chain of effects based on current settings."""
        result = audio.astype(np.int16).copy()

        # Noise gate — clean up background noise before effects
        threshold = float(settings.get("silentThreshold", 0))
        if threshold > 0:
            result = self.noise_gate(result, threshold)

        active_effects = settings.get("activeEffects", [])
        if active_effects:
            # Multi-effect chain: apply each active effect in order
            for slot in active_effects:
                if 0 <= slot < len(self._SLOT_EFFECTS):
                    effect_type = self._SLOT_EFFECTS[slot]
                    result = self._apply_one(result, effect_type, settings)
        else:
            # Fallback to single effectType for backward compatibility
            effect_type = settings.get("effectType", "pitch")
            result = self._apply_one(result, effect_type, settings)

        return result.astype(np.int16)

    def _apply_one_float(self, audio_f: np.ndarray, effect_type: str, settings: dict) -> np.ndarray:
        """Apply a single effect to float32 [-1,1] audio. Returns float32 [-1,1].

        Converts to int16 internally for compatibility with existing effect implementations.
        The overhead is negligible compared to AI processing.
        """
        audio = (np.clip(audio_f, -1.0, 1.0) * 32767).astype(np.int16)
        result = self._apply_one(audio, effect_type, settings)
        return result.astype(np.float32) * (1.0 / 32768.0)

    def apply_chain_float(self, audio_f: np.ndarray, settings: dict) -> np.ndarray:
        """Apply a chain of effects to float32 [-1,1] audio."""
        result = audio_f.astype(np.float32).copy()

        threshold = float(settings.get("silentThreshold", 0))
        if threshold > 0:
            result = self.noise_gate_float(result, threshold)

        active_effects = settings.get("activeEffects", [])
        if active_effects:
            for slot in active_effects:
                if 0 <= slot < len(self._SLOT_EFFECTS):
                    effect_type = self._SLOT_EFFECTS[slot]
                    result = self._apply_one_float(result, effect_type, settings)
        else:
            effect_type = settings.get("effectType", "pitch")
            result = self._apply_one_float(result, effect_type, settings)

        return result.astype(np.float32)