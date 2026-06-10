import React, { useState, useRef } from "react";
import { useAppContext } from "../providers/AppProvider";

function IconCpu() {
  return (
    <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
      <path strokeLinecap="round" strokeLinejoin="round"
        d="M9 3H7a2 2 0 00-2 2v2M9 3h6M9 3v0M15 3h2a2 2 0 012 2v2M21 9v6M21 15v2a2 2 0 01-2 2h-2M15 21H9M9 21H7a2 2 0 01-2-2v-2M3 15V9M3 9V7a2 2 0 012-2h2" />
    </svg>
  );
}

function IconBolt() {
  return (
    <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M13 10V3L4 14h7v7l9-11h-7z" />
    </svg>
  );
}

function IconMic() {
  return (
    <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
      <path strokeLinecap="round" strokeLinejoin="round"
        d="M19 11a7 7 0 01-7 7m0 0a7 7 0 01-7-7m7 7v4m0 0H8m4 0h4m-4-8a3 3 0 01-3-3V5a3 3 0 116 0v6a3 3 0 01-3 3z" />
    </svg>
  );
}

function IconPlus() {
  return (
    <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M12 4v16m8-8H4" />
    </svg>
  );
}

function IconTrash() {
  return (
    <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
      <path strokeLinecap="round" strokeLinejoin="round"
        d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
    </svg>
  );
}

function IndicatorDot({ on, danger }: { on: boolean; danger?: boolean }) {
  return (
    <span className={`led ${on ? (danger ? "led-danger" : "led-on") : "led-off"}`} />
  );
}

export function AIPanel() {
  const { state, updateSetting } = useAppContext();
  const { serverInfo, activeSlot } = state;
  const aiStatus = serverInfo?.aiStatus;
  const aiModels = serverInfo?.aiModels ?? [];

  const [onnxPath, setOnnxPath] = useState("");
  const [modelName, setModelName] = useState("");
  const [loadMsg, setLoadMsg] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [showForm, setShowForm] = useState(false);

  const handleActivate = async (slot: number) => {
    await updateSetting("modelSlotIndex", slot);
  };

  const handleLoadBase = async () => {
    setLoading(true);
    setLoadMsg(null);
    try {
      const res = await fetch("/load_base_models", { method: "POST" });
      const data = await res.json();
      setLoadMsg(data.status === "OK" ? "基础模型加载成功" : "加载失败，请检查 models/ 目录");
    } catch {
      setLoadMsg("请求失败，服务器可能未启动");
    }
    setLoading(false);
  };

  const handleLoadModel = async () => {
    if (!onnxPath.trim()) { setLoadMsg("请填写 ONNX 路径"); return; }
    setLoading(true);
    setLoadMsg(null);
    try {
      const form = new FormData();
      form.append("onnx_path", onnxPath.trim());
      form.append("model_name", modelName.trim() || onnxPath.split(/[\\/]/).pop()?.replace(".onnx", "") || "model");
      form.append("voice_type", "RVC");
      const res = await fetch("/load_model", { method: "POST", body: form });
      const data = await res.json();
      if (data.status === "OK") {
        setLoadMsg("模型加载成功！");
        setOnnxPath("");
        setModelName("");
        setShowForm(false);
      } else {
        setLoadMsg("加载失败，请确认路径正确");
      }
    } catch {
      setLoadMsg("请求失败");
    }
    setLoading(false);
  };

  const handleUnload = async (name: string) => {
    try {
      const form = new FormData();
      form.append("model_name", name);
      await fetch("/unload_model", { method: "POST", body: form });
    } catch { /* ignore */ }
  };

  const hubertOk = aiStatus?.hubert_loaded ?? false;
  const hifiganOk = aiStatus?.hifigan_loaded ?? false;
  const providers = aiStatus?.providers ?? [];
  const mode = aiStatus?.mode ?? "—";

  return (
    <div className="w-full max-w-4xl space-y-3">
      <div className="flex items-center justify-between px-1">
        <div className="flex items-center gap-2.5">
          <span className="text-accent"><IconMic /></span>
          <h2 className="text-[13px] font-display font-bold text-muted uppercase tracking-[0.15em]">
            AI Engine
          </h2>
        </div>
        <div className={[
          "flex items-center gap-1.5 text-[11px] font-body font-bold tracking-wider px-3 py-0.5 rounded-lg border",
          hubertOk
            ? "text-accent border-accent/30 bg-accent/10"
            : "text-muted border-border bg-surface-700/30",
        ].join(" ")}>
          <IndicatorDot on={hubertOk} />
          {hubertOk ? `READY · ${mode}` : "UNLOADED"}
        </div>
      </div>

      <div className="panel-rack rounded-3xl p-4 space-y-4">
        <div className="flex items-start gap-6 flex-wrap">
          <div className="flex-1 min-w-[180px] space-y-2">
            <p className="text-[11px] font-body font-bold text-text-dim tracking-wider mb-2">Base Models</p>
            <div className="flex items-center gap-2 text-[12px] font-body font-semibold">
              <IndicatorDot on={hubertOk} />
              <span className={hubertOk ? "text-text-soft" : "text-muted"}>HuBERT</span>
              <span className="text-text-dim text-[10px]">特征提取</span>
            </div>
            <div className="flex items-center gap-2 text-[12px] font-body font-semibold">
              <IndicatorDot on={hifiganOk} />
              <span className={hifiganOk ? "text-text-soft" : "text-muted"}>HiFi-GAN</span>
              {!hifiganOk && <span className="text-text-dim text-[10px]">→ Griffin-Lim</span>}
              {hifiganOk && <span className="text-text-dim text-[10px]">声码器</span>}
            </div>
          </div>

          <div className="flex-1 min-w-[160px] space-y-2">
            <p className="text-[11px] font-body font-bold text-text-dim tracking-wider mb-2">Runtime</p>
            <div className="flex items-center gap-2 text-[12px] font-body font-semibold text-muted">
              <IconCpu />
              <span>{providers.length > 0 ? providers.join(" · ") : "—"}</span>
            </div>
            <div className="flex items-center gap-2 text-[12px] font-body font-semibold text-muted">
              <IconBolt />
              <span>MODE: {mode}</span>
            </div>
          </div>

          <div className="flex items-end">
            <button
              onClick={handleLoadBase}
              disabled={loading}
              className={[
                "px-4 py-1.5 rounded-xl text-[11px] font-body font-bold tracking-wider transition-all border",
                hubertOk
                  ? "border-border bg-surface-700/30 text-muted hover:border-accent/30 hover:text-accent"
                  : "border-accent/30 bg-accent/15 text-accent hover:bg-accent/25",
                loading ? "opacity-50 cursor-not-allowed" : "",
              ].join(" ")}
            >
              {hubertOk ? "Reload Base" : "Load Base"}
            </button>
          </div>
        </div>

        {loadMsg && (
          <p className={[
            "text-[12px] font-body font-semibold px-3 py-2 rounded-xl border",
            loadMsg.includes("成功") ? "border-meter-green/30 bg-meter-green/10 text-meter-green" : "border-danger/30 bg-danger/10 text-danger",
          ].join(" ")}>
            {loadMsg}
          </p>
        )}
      </div>

      {/* Voice model slots */}
      <div className="panel-rack rounded-3xl p-4">
        <div className="flex items-center justify-between mb-3">
          <p className="text-[11px] font-body font-bold text-text-dim tracking-wider">Voice Models</p>
          <button
            onClick={() => setShowForm((v) => !v)}
            className="flex items-center gap-1.5 text-[12px] font-body font-bold text-accent hover:text-accent-glow transition-colors border border-transparent hover:border-accent/30 px-2.5 py-1 rounded-xl tracking-wider"
          >
            <IconPlus />
            Load ONNX
          </button>
        </div>

        {showForm && (
          <div className="mb-4 p-3 rounded-2xl border border-accent/20 bg-accent/5 space-y-2">
            <input
              type="text"
              placeholder="ONNX 文件路径，例：models/my_voice.onnx"
              value={onnxPath}
              onChange={(e) => setOnnxPath(e.target.value)}
              className="w-full bg-surface-900/80 border border-border rounded-xl px-3 py-2 text-[12px] font-body font-semibold text-text-soft placeholder:text-text-dim/50 outline-none focus:border-accent/40"
            />
            <input
              type="text"
              placeholder="模型名称（可选，默认使用文件名）"
              value={modelName}
              onChange={(e) => setModelName(e.target.value)}
              className="w-full bg-surface-900/80 border border-border rounded-xl px-3 py-2 text-[12px] font-body font-semibold text-text-soft placeholder:text-text-dim/50 outline-none focus:border-accent/40"
            />
            <div className="flex gap-2 pt-1">
              <button
                onClick={handleLoadModel}
                disabled={loading || !onnxPath.trim()}
                className="px-4 py-1.5 rounded-xl border border-accent/30 bg-accent/15 text-accent text-[11px] font-body font-bold tracking-wider hover:bg-accent/25 transition-all disabled:opacity-30 disabled:cursor-not-allowed"
              >
                {loading ? "LOADING..." : "LOAD"}
              </button>
              <button
                onClick={() => { setShowForm(false); setLoadMsg(null); }}
                className="px-4 py-1.5 rounded-xl border border-border bg-surface-700/30 text-muted text-[11px] font-body font-bold tracking-wider hover:text-text-soft transition-colors"
              >
                CANCEL
              </button>
            </div>
          </div>
        )}

        {aiModels.length === 0 ? (
          <div className="text-center py-10 text-muted/40">
            <div className="jack-ring w-14 h-14 mx-auto mb-3 opacity-25">
              <div className="center-pin" />
            </div>
            <p className="text-[12px] font-body font-bold text-muted tracking-wider">No Voice Models</p>
            <p className="text-[11px] mt-1 font-body font-medium text-text-dim">点击「LOAD ONNX」添加 RVC 音色</p>
          </div>
        ) : (
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2">
            {aiModels.map((m) => {
              const isActive = activeSlot === m.slot;
              return (
                <div
                  key={m.slot}
                  className={[
                    "relative flex flex-col gap-1.5 p-3 rounded-2xl border cursor-pointer transition-all group",
                    isActive
                      ? "border-accent/40 bg-accent/5 shadow-amber-sm"
                      : "border-border bg-surface-700/20 hover:border-border-light hover:bg-surface-700/40",
                  ].join(" ")}
                  onClick={() => handleActivate(m.slot)}
                >
                  <div className="flex items-start justify-between gap-1">
                    <span className={[
                      "text-[10px] font-body font-bold tracking-wider px-2 py-0.5 rounded-lg border",
                      isActive ? "border-accent/30 bg-accent/15 text-accent" : "border-purple-500/20 bg-purple-500/10 text-purple-300",
                    ].join(" ")}>
                      {m.voiceChangerType}
                    </span>
                    <button
                      onClick={(e) => { e.stopPropagation(); handleUnload(m.name); }}
                      className="opacity-0 group-hover:opacity-60 hover:!opacity-100 text-muted hover:text-danger transition-all p-0.5"
                      title="卸载模型"
                    >
                      <IconTrash />
                    </button>
                  </div>
                  <p className={["text-[12px] font-body font-bold truncate tracking-wider", isActive ? "text-accent" : "text-text-soft"].join(" ")}>
                    {m.name}
                  </p>
                  {m.description && (
                    <p className="text-[10px] text-muted truncate font-medium">{m.description}</p>
                  )}
                  {isActive && (
                    <div className="absolute bottom-2 right-2 flex items-center gap-1">
                      <span className="led led-on" />
                      <span className="text-[10px] font-body font-bold text-accent tracking-wider">Active</span>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
