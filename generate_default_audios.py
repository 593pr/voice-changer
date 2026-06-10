"""Generate default audio effects for the Hot Audio module."""
import os
import json
import numpy as np

SAMPLE_RATE = 16000
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "default_audios")
os.makedirs(OUT_DIR, exist_ok=True)

def save_wav(filename, data):
    """Save float32 mono audio as 16-bit WAV."""
    import wave
    data = np.clip(data, -1.0, 1.0)
    samples = (data * 32767).astype(np.int16)
    path = os.path.join(OUT_DIR, filename)
    with wave.open(path, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(samples.tobytes())
    duration = len(data) / SAMPLE_RATE
    print(f"  Created: {filename} ({duration:.1f}s)")
    return round(duration, 1)

def envelope(t, attack=0.01, decay=0.3, level=0.8):
    """Simple AD envelope."""
    env = np.ones_like(t)
    total = len(t) / SAMPLE_RATE
    attack_samples = int(attack * SAMPLE_RATE)
    decay_start = int((total - decay) * SAMPLE_RATE)
    env[:attack_samples] = np.linspace(0, 1, attack_samples)
    env[decay_start:] = np.linspace(1, 0, len(t) - decay_start)
    return env * level

def gen_dingdong():
    """Two-tone notification ding-dong."""
    t = np.linspace(0, 1.5, int(1.5 * SAMPLE_RATE), endpoint=False)
    f1, f2 = 800, 1200
    ding = np.sin(2 * np.pi * f1 * t[:len(t)//2])
    dong = np.sin(2 * np.pi * f2 * t[len(t)//2:])
    audio = np.concatenate([ding, dong])
    audio *= envelope(np.linspace(0, 1.5, len(audio)), attack=0.005, decay=0.4)
    return save_wav("dingdong.wav", audio)

def gen_applause():
    """Noise burst simulating applause/cheering."""
    t = np.linspace(0, 3.0, int(3.0 * SAMPLE_RATE), endpoint=False)
    noise = np.random.randn(len(t)) * 0.6
    # Shape with faster attack, slower decay
    env = np.ones_like(t)
    env[:int(0.05*SAMPLE_RATE)] = np.linspace(0, 1, int(0.05*SAMPLE_RATE))
    env[int(2.2*SAMPLE_RATE):] = np.linspace(1, 0, len(t) - int(2.2*SAMPLE_RATE))
    # Add some low-frequency thump
    thump = np.sin(2 * np.pi * 150 * t) * np.exp(-t * 4)
    audio = noise * env + thump * 0.3
    audio *= 0.7
    return save_wav("applause.wav", audio)

def gen_countdown():
    """Countdown beeps: beep...beep...beep...BEEP!"""
    total = int(4.0 * SAMPLE_RATE)
    audio = np.zeros(total)
    beep_len = int(0.15 * SAMPLE_RATE)
    for i, freq in enumerate([800, 800, 800, 1200]):
        start = int(i * 0.9 * SAMPLE_RATE)
        t_beep = np.linspace(0, 0.15, beep_len, endpoint=False)
        beep = np.sin(2 * np.pi * freq * t_beep)
        beep *= np.exp(-t_beep * 8)
        end = min(start + beep_len, total)
        audio[start:end] += beep[:end-start]
    audio *= 0.8
    return save_wav("countdown.wav", audio)

def gen_swoosh():
    """Frequency sweep whoosh / transition."""
    t = np.linspace(0, 2.0, int(2.0 * SAMPLE_RATE), endpoint=False)
    # Rising frequency sweep + noise
    freq = 200 + 2000 * (t / 2.0) ** 1.5
    phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    tone = np.sin(phase) * 0.4
    noise = np.random.randn(len(t)) * 0.3
    env = np.ones_like(t)
    env[:int(0.1*SAMPLE_RATE)] = np.linspace(0, 1, int(0.1*SAMPLE_RATE))
    env[int(1.5*SAMPLE_RATE):] = np.linspace(1, 0, len(t) - int(1.5*SAMPLE_RATE))
    audio = (tone + noise * 0.5) * env
    return save_wav("swoosh.wav", audio)

def gen_victory():
    """Ascending triumphant notes (C-E-G-C)."""
    notes = [523, 659, 784, 1047]  # C5, E5, G5, C6
    note_len = int(0.35 * SAMPLE_RATE)
    gap = int(0.05 * SAMPLE_RATE)
    total = len(notes) * (note_len + gap)
    audio = np.zeros(total)
    for i, freq in enumerate(notes):
        start = i * (note_len + gap)
        t_note = np.linspace(0, 0.35, note_len, endpoint=False)
        note = np.sin(2 * np.pi * freq * t_note)
        # Add harmonics
        note += np.sin(2 * np.pi * freq * 2 * t_note) * 0.3
        note += np.sin(2 * np.pi * freq * 3 * t_note) * 0.1
        note *= np.exp(-t_note * 2)
        audio[start:start+note_len] = note
    audio *= 0.7
    return save_wav("victory.wav", audio)

def gen_fail():
    """Descending wah-wah sad trombone style."""
    t = np.linspace(0, 2.5, int(2.5 * SAMPLE_RATE), endpoint=False)
    freq = 600 - 400 * (t / 2.5) ** 0.5
    phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    tone = np.sin(phase) * 0.5
    # Add some buzzy harmonics
    tone += np.sin(2 * phase) * 0.2
    env = np.ones_like(t)
    env[-int(0.5*SAMPLE_RATE):] = np.linspace(1, 0, int(0.5*SAMPLE_RATE))
    audio = tone * env
    return save_wav("fail.wav", audio)

def gen_alarm():
    """Alternating alarm/siren."""
    t = np.linspace(0, 3.0, int(3.0 * SAMPLE_RATE), endpoint=False)
    # Alternating between two frequencies
    mod = np.sign(np.sin(2 * np.pi * 3 * t))  # 3Hz alternation
    freq = 800 + 600 * mod
    phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    audio = np.sin(phase) * 0.6
    # Add harmonic
    audio += np.sin(2 * phase) * 0.15
    # Tremolo
    audio *= 0.7 + 0.3 * np.sin(2 * np.pi * 6 * t)
    return save_wav("alarm.wav", audio)

def gen_laser():
    """Quick descending laser pew."""
    t = np.linspace(0, 0.5, int(0.5 * SAMPLE_RATE), endpoint=False)
    freq = 3000 * np.exp(-t * 8)
    phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    audio = np.sin(phase) * np.exp(-t * 6)
    audio *= 0.8
    return save_wav("laser.wav", audio)

if __name__ == "__main__":
    print("Generating default audio effects...\n")
    meta = {}

    effects = [
        ("叮咚提示", gen_dingdong, "提示音效"),
        ("掌声欢呼", gen_applause, "氛围音效"),
        ("紧张倒计时", gen_countdown, "氛围音效"),
        ("穿越音效", gen_swoosh, "氛围音效"),
        ("胜利音效", gen_victory, "趣味音效"),
        ("搞笑失败", gen_fail, "趣味音效"),
        ("警报声", gen_alarm, "氛围音效"),
        ("激光音", gen_laser, "趣味音效"),
    ]

    for name, gen_func, category in effects:
        filename = gen_func.__name__[4:] + ".wav"  # remove 'gen_' prefix
        duration = gen_func()
        meta[filename] = {"name": name, "duration": duration, "category": category}

    meta_path = os.path.join(OUT_DIR, "_default_meta.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)

    print(f"\nDone! Generated {len(meta)} audio files in {OUT_DIR}")
