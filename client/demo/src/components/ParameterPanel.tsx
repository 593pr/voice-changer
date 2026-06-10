import React, { useCallback, useMemo, useState } from "react";
import { useAppContext } from "../providers/AppProvider";
import { ParameterSlider } from "./ParameterSlider";
import type { ParameterDef } from "../types";

const KNOWN_PARAMS: Record<string, Omit<ParameterDef, "value">> = {
  pitch: { key: "pitch", label: "音高偏移", type: "slider", min: -24, max: 24, step: 1, unit: " 半音" },
  formant: { key: "formant", label: "共振峰", type: "slider", min: -5, max: 5, step: 0.01 },
  silentThreshold: { key: "silentThreshold", label: "噪音门阈值", type: "slider", min: 0, max: 0.05, step: 0.001 },
  extraConvertSize: { key: "extraConvertSize", label: "缓冲大小", type: "slider", min: 0, max: 60, step: 1, unit: "秒" },
  crossFadeOverlapSize: { key: "crossFadeOverlapSize", label: "交叉淡化", type: "slider", min: 256, max: 8192, step: 256, unit: " 采样" },
  serverInputAudioGain: { key: "serverInputAudioGain", label: "输入增益", type: "slider", min: 0.1, max: 5.0, step: 0.1 },
  serverOutputAudioGain: { key: "serverOutputAudioGain", label: "输出增益", type: "slider", min: 0.1, max: 5.0, step: 0.1 },
  indexRatio: { key: "indexRatio", label: "效果强度", type: "slider", min: 0, max: 1, step: 0.01 },
  tone: { key: "tone", label: "音调/速度", type: "slider", min: -12, max: 12, step: 1, unit: "" },
};

const PARAM_NOTES: Record<string, string> = {
  pitch: "改变声音的高低。正值让声音变尖变高（像花栗鼠），负值让声音变低沉（像猛男）。每 +12 提升一个八度。",
  formant: "改变声音的「共鸣腔」大小，不影响音高。正值听起来像嘴巴变大、更成熟，负值像嘴巴变小、更稚嫩。",
  silentThreshold: "噪音门：低于阈值的背景噪音（键盘声、风扇声）会被自动过滤。0=关闭，0.005=安静房间，0.02=嘈杂环境。值越大降噪越强，但不要超过人声最低音量以免吞字。",
  extraConvertSize: "额外缓冲时长。值越大延迟越高，但处理越稳定。网络波动或卡顿时可以加大此值。",
  crossFadeOverlapSize: "音频片段拼接时的过渡平滑度。值越大过渡越自然，但会增加计算量。卡顿时可适当降低。",
  serverInputAudioGain: "麦克风输入音量放大倍数。1.0 是原始音量，大于 1 放大，小于 1 减小。麦克风声音小时可以调大。",
  serverOutputAudioGain: "最终输出音量放大倍数。控制变声后输出的响度。调到游戏里队友觉得合适的音量即可。",
  indexRatio: "效果的整体强度。0 是原始声音（无效果），1 是最大效果。觉得变声太夸张可以适当降低。",
  tone: "整体音调微调，同时轻微影响语速。正值声音更明亮快速，负值更低沉缓慢。可以和音高偏移叠加使用。",
};

const RELEVANT_KEYS = Object.keys(KNOWN_PARAMS);

export function ParameterPanel() {
  const { state, updateSetting, dispatch } = useAppContext();
  const { serverInfo, sidebarOpen, activeSlot } = state;
  const [helpOpen, setHelpOpen] = useState(false);

  const sliders = useMemo(() => {
    if (!serverInfo) return [] as (ParameterDef & { value: number })[];
    return RELEVANT_KEYS
      .filter((key) => key in serverInfo)
      .map((key) => ({
        ...KNOWN_PARAMS[key],
        value: Number(serverInfo[key]) ?? (KNOWN_PARAMS[key].min ?? 0),
      }))
      .filter((p) => p.type === "slider") as (ParameterDef & { value: number })[];
  }, [serverInfo]);

  const handleChange = useCallback(
    (key: string, val: number) => { updateSetting(key, val); },
    [updateSetting]
  );

  const activeModel = serverInfo?.modelSlots?.find((s) => s.slot === activeSlot);

  return (
    <>
      {sidebarOpen && (
        <div className="fixed inset-0 bg-black/50 z-20 lg:hidden" onClick={() => dispatch({ type: "TOGGLE_SIDEBAR" })} />
      )}
      <aside className={[
        "fixed lg:relative z-30 h-full lg:h-auto w-72",
        "bg-surface-800/80 backdrop-blur-xl border-r border-border",
        "transition-transform duration-300 ease-out flex flex-col overflow-hidden",
        sidebarOpen ? "translate-x-0" : "-translate-x-full lg:-translate-x-[272px] lg:w-0 lg:border-r-0",
      ].join(" ")}>
        {/* Panel header */}
        <div className="p-4 border-b border-border shrink-0">
          <div className="flex items-center gap-2 mb-1">
            <span className="w-2 h-2 rounded-full bg-meter-green" />
            <h3 className="text-[13px] font-display font-bold text-muted uppercase tracking-[0.15em]">
              Channel Strip
            </h3>
          </div>
          {activeModel ? (
            <p className="text-[13px] text-accent mt-1 font-body font-semibold truncate tracking-wider">{activeModel.name}</p>
          ) : (
            <p className="text-[12px] text-text-dim mt-1 font-body font-medium">No channel selected</p>
          )}
        </div>

        {/* Sliders */}
        <div className="flex-1 overflow-y-auto p-4 space-y-5">
          {sliders.length === 0 ? (
            <div className="flex flex-col items-center gap-3 py-12 text-center">
              <div className="jack-ring w-12 h-12 opacity-20">
                <div className="center-pin" />
              </div>
              <p className="text-[12px] text-muted font-body font-semibold">Select an effect</p>
              <p className="text-[11px] text-text-dim font-body">选择一个效果以调节参数</p>
            </div>
          ) : (
            sliders.map((param) => (
              <ParameterSlider key={param.key} label={param.label} value={param.value}
                min={param.min!} max={param.max!} step={param.step} unit={param.unit}
                onChange={(val) => handleChange(param.key, val)} />
            ))
          )}
        </div>

        {/* Help section */}
        <div className="border-t border-border shrink-0">
          <button
            onClick={() => setHelpOpen(!helpOpen)}
            className="w-full px-4 py-2.5 flex items-center justify-between text-[12px] font-body font-semibold text-muted hover:text-accent transition-colors tracking-wider"
          >
            <span>Parameter Help</span>
            <svg
              className={`w-3.5 h-3.5 transition-transform duration-200 ${helpOpen ? "rotate-180" : ""}`}
              fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}
            >
              <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
            </svg>
          </button>
          {helpOpen && (
            <div className="px-4 pb-3 space-y-3 max-h-56 overflow-y-auto text-[12px] leading-relaxed">
              {sliders.map((param) => (
                <div key={param.key} className="border-b border-border/50 pb-2 last:border-0">
                  <span className="text-amber-500/80 font-body font-bold text-[11px] tracking-wider">{param.label}</span>
                  <p className="text-text-soft mt-0.5 font-medium">
                    {PARAM_NOTES[param.key] ?? "暂无说明"}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </aside>

      {/* Toggle button */}
      <button onClick={() => dispatch({ type: "TOGGLE_SIDEBAR" })}
        className="fixed lg:absolute z-40 bottom-6 left-6 lg:top-20 w-10 h-10 rounded-2xl
          bg-surface-700 border border-border flex items-center justify-center
          hover:bg-surface-600 hover:border-accent/30 transition-all shadow-lg group"
        style={{ left: sidebarOpen ? "272px" : "1.5rem" }}
        title={sidebarOpen ? "收起面板" : "展开面板"}>
        <svg className={`w-5 h-5 text-muted group-hover:text-accent transition-all duration-300 ${sidebarOpen ? "rotate-180" : ""}`}
          fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M9 5l7 7-7 7" />
        </svg>
      </button>
    </>
  );
}
