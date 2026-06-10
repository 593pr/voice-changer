"""Comprehensive API tests for YCvoice server."""
import sys, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# Patch audio devices to avoid hardware dependency
import sounddevice as sd
class FakeStream:
    def start(self): pass
    def stop(self): pass
    def close(self): pass
    @property
    def active(self): return True

_orig_in = sd.InputStream
_orig_out = sd.OutputStream
sd.InputStream = lambda *a, **kw: FakeStream()
sd.OutputStream = lambda *a, **kw: FakeStream()

# Patch keyboard
import types
kb = types.ModuleType("keyboard")
kb.add_hotkey = lambda *a, **kw: None
kb.unhook_all_hotkeys = lambda: None
sys.modules["keyboard"] = kb

import uvicorn, socketio
from fastapi.testclient import TestClient
from real_server import app, sio, save_config, load_config

socketio_app = socketio.ASGIApp(sio, other_asgi_app=app)
client = TestClient(socketio_app)
errors = []

def check(desc, ok):
    if not ok:
        errors.append(desc)
    print(f"  {'PASS' if ok else 'FAIL'}: {desc}")

# ========== 1. Basic Endpoints ==========
print("=== 1: Basic Endpoints ===")
r = client.get("/api/hello")
check("GET /api/hello returns 200", r.status_code == 200)

r = client.get("/info")
info = r.json()
check("GET /info status=OK", info["status"] == "OK")
check("modelSlots has 20 entries", len(info["modelSlots"]) == 20)
check("activeEffects is list", isinstance(info["activeEffects"], list))
check("monitorEnabled is bool", isinstance(info["monitorEnabled"], bool))
check("has serverInputDevices", len(info["serverInputDevices"]) > 0)
check("has serverOutputDevices", len(info["serverOutputDevices"]) > 0)
check("gpus is list", isinstance(info["gpus"], list))

r = client.get("/models")
check("GET /models returns 200", r.status_code == 200)

# ========== 2. Settings Update ==========
print("\n=== 2: Settings Update ===")
r = client.post("/update_settings", data={"key": "pitch", "val": "5"})
check("pitch=5", r.json()["pitch"] == 5)

r = client.post("/update_settings", data={"key": "indexRatio", "val": "0.75"})
check("indexRatio=0.75", r.json()["indexRatio"] == 0.75)

r = client.post("/update_settings", data={"key": "silentThreshold", "val": "0.005"})
check("silentThreshold=0.005", r.json()["silentThreshold"] == 0.005)

r = client.post("/update_settings", data={"key": "passThrough", "val": "true"})
check("passThrough=true", r.json()["passThrough"] == True)
r = client.post("/update_settings", data={"key": "passThrough", "val": "false"})
check("passThrough=false", r.json()["passThrough"] == False)

r = client.post("/update_settings", data={"key": "extraConvertSize", "val": "30.5"})
check("extraConvertSize=30.5 (float)", r.json().get("extraConvertSize") == 30.5)

r = client.post("/update_settings", data={"key": "crossFadeOverlapSize", "val": "4096"})
check("crossFadeOverlapSize=4096 (int)", r.json().get("crossFadeOverlapSize") == 4096)

r = client.post("/update_settings", data={"key": "aiModelName", "val": "test_model"})
check("aiModelName=test_model (string)", r.json().get("aiModelName") == "test_model")
r = client.post("/update_settings", data={"key": "aiModelName", "val": ""})

r = client.post("/update_settings", data={"key": "unknownBool", "val": "true"})
check("unknown bool key no crash", r.json()["status"] == "OK")

# ========== 3. Effects Chain ==========
print("\n=== 3: Effects Toggle ===")
r = client.post("/update_settings", data={"key": "toggleEffect", "val": "2"})
check("toggle slot 2 ON", 2 in r.json()["activeEffects"])

r = client.post("/update_settings", data={"key": "toggleEffect", "val": "5"})
info = r.json()
check("toggle slot 5 ON (chain of 2)", len(info["activeEffects"]) == 2)

r = client.post("/update_settings", data={"key": "toggleEffect", "val": "2"})
info = r.json()
check("toggle slot 2 OFF", 2 not in info["activeEffects"])

r = client.post("/update_settings", data={"key": "toggleEffect", "val": "5"})
info = r.json()
check("toggle slot 5 OFF (empty)", info["activeEffects"] == [])

r = client.post("/update_settings", data={"key": "toggleEffect", "val": "-1"})
check("toggleEffect -1 inval no crash", r.json()["status"] == "OK")

# ========== 4. Monitor ==========
print("\n=== 4: Monitor ===")
r = client.post("/update_settings", data={"key": "monitorEnabled", "val": "true"})
check("enable monitor", r.json()["monitorEnabled"] == True)

r = client.post("/update_settings", data={"key": "monitorVolume", "val": "0.5"})
check("monitorVolume=0.5", r.json()["monitorVolume"] == 0.5)

r = client.post("/update_settings", data={"key": "monitorOutputDeviceId", "val": "3"})
check("monitorDevice=3", r.json()["monitorOutputDeviceId"] == 3)

r = client.post("/update_settings", data={"key": "monitorEnabled", "val": "false"})
check("disable monitor", r.json()["monitorEnabled"] == False)

# ========== 5. Hot Audio ==========
print("\n=== 5: Hot Audio ===")
r = client.get("/hot_audios")
data = r.json()
check("GET /hot_audios", r.status_code == 200)
defaults = [i for i in data["items"] if i["is_default"]]
users = [i for i in data["items"] if not i["is_default"]]
check(f"  has default audios ({len(defaults)})", len(defaults) > 0)
check("  defaults sorted by name", all(defaults[i]["name"] <= defaults[i+1]["name"] for i in range(len(defaults)-1)))

r = client.post("/stop_hot_audio")
check("POST /stop_hot_audio", r.json()["status"] == "OK")

r = client.get("/hot_audio_playing")
check("GET /hot_audio_playing", r.json()["playing"] == False)

r = client.post("/rename_hot_audio", data={"filename": "nonexistent.wav", "new_name": "test"})
check("rename nonexistent fails", r.json()["status"] == "FAIL")

# ========== 6. Hotkeys ==========
print("\n=== 6: Hotkeys ===")
r = client.get("/hotkey_status")
data = r.json()
check("GET /hotkey_status", r.status_code == 200)
check("  has available flag", "available" in data)
check("  has bindings", "bindings" in data)

r = client.post("/update_hotkeys_body", json={
    "muteToggle": "ctrl+shift+m",
    "effectSwitch": {"0": "ctrl+1", "1": "ctrl+2"},
    "hotAudio": {"click.wav": "ctrl+shift+a"},
})
check("POST /update_hotkeys_body", r.json()["status"] == "OK")

# ========== 7. Config Persistence ==========
print("\n=== 7: Config Persistence ===")
save_config()
voice_models = load_config()
check("save_config + load_config", isinstance(voice_models, list))

# ========== 8. Stub Endpoints ==========
print("\n=== 8: Stub Endpoints ===")
for ep in ["/upload_file", "/concat_uploaded_file", "/merge_model",
           "/update_model_default", "/update_model_info", "/onnx"]:
    method = "GET" if ep == "/onnx" else "POST"
    r = (client.get(ep) if method == "GET" else client.post(ep))
    check(f"{method} {ep}", r.status_code == 200)

# ========== Summary ==========
print(f"\n{'='*50}")
if errors:
    print(f"FAILED {len(errors)} tests:")
    for e in errors:
        print(f"  - {e}")
else:
    print("ALL TESTS PASSED")
print(f"{'='*50}")
