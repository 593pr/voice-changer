"""Mock server for YCvoice UI testing. Mimics w-okada/voice-changer backend API."""
import struct
import time
import socketio
from fastapi import FastAPI, Form
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import os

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
}

def make_info():
    return {
        "status": "OK",
        **state,
        "gpus": [
            {"id": 0, "name": "Mock GPU (RTX 4090)", "memory": 25769803776},
        ],
        "modelSlots": [
            {"slot": 0, "voiceChangerType": "RVC", "name": "Tsukuyomi-chan (RVC v2)", "description": "tsukuyomi"},
            {"slot": 1, "voiceChangerType": "Beatrice", "name": "Beatrice Female Speaker", "description": "female"},
            {"slot": 2, "voiceChangerType": "MMVCv15", "name": "Amitaro MMVC", "description": "amitaro"},
        ],
        "sampleModels": [
            {"name": "Tsukuyomi-chan", "id": "tsukuyomi", "type": "RVC"},
            {"name": "Amitaro", "id": "amitaro", "type": "RVC"},
            {"name": "KikotoMahiro", "id": "kikoto", "type": "RVC"},
        ],
        "serverInputDevices": [
            {"name": "Microphone (Realtek Audio)", "index": 0},
            {"name": "Yeti Stereo Microphone", "index": 1},
            {"name": "Voicemeeter Output", "index": 2},
        ],
        "serverOutputDevices": [
            {"name": "Speakers (Realtek Audio)", "index": 0},
            {"name": "Yeti Headphones", "index": 1},
            {"name": "Voicemeeter Input", "index": 2},
        ],
        "serverMonitorDevices": [],
        "python": "3.13.13",
    }

# ---- FastAPI ----
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/hello")
def hello():
    return {"result": "Index"}

@app.get("/info")
def get_info():
    return make_info()

@app.get("/performance")
def get_performance():
    return {"status": "OK", "data": [5, 30, 3]}

@app.post("/update_settings")
def update_settings(key: str = Form(...), val: str = Form(...)):
    print(f"[mock] update: {key} = {val}")
    if val in ("true", "false"):
        state[key] = val == "true"
    else:
        try:
            state[key] = int(val)
        except ValueError:
            try:
                state[key] = float(val)
            except ValueError:
                state[key] = val
    return make_info()

@app.post("/upload_file")
@app.post("/concat_uploaded_file")
@app.post("/load_model")
@app.post("/merge_model")
@app.post("/update_model_default")
@app.post("/update_model_info")
@app.post("/upload_model_assets")
@app.get("/onnx")
def stub():
    return {"status": "OK"}

# ---- Socket.IO ----
sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins="*")

class MockNamespace(socketio.AsyncNamespace):
    def on_connect(self, sid, environ):
        print(f"[mock] SIO connect: {sid}")

    async def on_request_message(self, sid, msg):
        timestamp = int(msg[0])
        data = msg[1]
        if isinstance(data, str):
            await self.emit("response", [timestamp, b"", [0, 0, 0]], to=sid)
        else:
            time.sleep(0.005)
            perf = [5.0, 25.0, 3.0]
            await self.emit("response", [timestamp, data, perf], to=sid)

    def on_disconnect(self, sid):
        print(f"[mock] SIO disconnect: {sid}")

sio.register_namespace(MockNamespace("/test"))

# Static frontend
dist_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "client", "demo", "dist")
if os.path.isdir(dist_path):
    app.mount("/", StaticFiles(directory=dist_path, html=True), name="static")
    print(f"[mock] Frontend: {dist_path}")
else:
    print(f"[mock] WARN: dist not found at {dist_path}")

socketio_app = socketio.ASGIApp(sio, other_asgi_app=app)

if __name__ == "__main__":
    print("=" * 50)
    print("YCvoice Mock Server  http://localhost:18888")
    print("=" * 50)
    uvicorn.run(socketio_app, host="0.0.0.0", port=18888, log_level="info")