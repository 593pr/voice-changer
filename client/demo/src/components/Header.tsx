import React from "react";
import { useAppContext } from "../providers/AppProvider";
import type { PageId } from "../types";

function WaveformLogo() {
  return (
    <div className="flex items-end gap-[1.5px] h-6">
      {[0.4, 0.9, 0.5, 1, 0.6, 0.85, 0.35, 0.7].map((h, i) => (
        <span
          key={i}
          className="w-[3px] bg-accent rounded-sm"
          style={{
            height: `${h * 100}%`,
            animation: `waveformAnim 0.8s ease-in-out infinite`,
            animationDelay: `${i * 0.12}s`,
          }}
        />
      ))}
    </div>
  );
}

export function Header({ onOpenHotkeySettings }: { onOpenHotkeySettings?: () => void }) {
  const { state, setPage } = useAppContext();
  const { connected, serverInfo, currentPage } = state;
  const gpuName = serverInfo?.gpus?.[0]?.name ?? null;
  const aiStatus = serverInfo?.aiStatus;
  const aiReady = aiStatus?.hubert_loaded;
  const aiMode = aiStatus?.mode ?? "";
  const voiceCount = aiStatus?.voice_models
    ? Object.values(aiStatus.voice_models).filter(Boolean).length
    : 0;

  const tabs: { id: PageId; label: string }[] = [
    { id: "voice", label: "实时变声" },
    { id: "hotaudio", label: "热门音频" },
  ];

  return (
    <header className="h-14 px-5 flex items-center justify-between border-b border-border bg-surface-800/70 backdrop-blur-xl shrink-0 relative">
      {/* Left section */}
      <div className="flex items-center gap-4">
        {/* Logo */}
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-surface-700 border border-border flex items-center justify-center shadow-inner-panel">
            <WaveformLogo />
          </div>
          <div className="flex flex-col">
            <h1 className="text-base font-display font-bold tracking-[0.12em] uppercase text-amber-500/90 leading-none">
              YCvoice
            </h1>
            <span className="text-[9px] font-body font-semibold text-muted tracking-[0.08em] uppercase leading-none mt-0.5">
              Audio Processor
            </span>
          </div>
        </div>

        {/* Page Tabs */}
        <div className="flex items-center ml-6 bg-surface-700/60 rounded-xl border border-border p-0.5 gap-0.5">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setPage(tab.id)}
              className={[
                "px-4 py-1.5 text-[12px] rounded-lg font-body font-semibold tracking-wider transition-all duration-200",
                currentPage === tab.id
                  ? "bg-accent/15 text-accent border border-accent/30 shadow-amber-sm"
                  : "text-muted hover:text-white/70 border border-transparent",
              ].join(" ")}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* AI Status */}
        {currentPage === "voice" && aiStatus && (
          <div className={[
            "flex items-center gap-1.5 px-3 py-1 rounded-lg border text-[11px] font-body font-semibold tracking-wider",
            aiReady
              ? "border-accent/30 bg-accent/10 text-accent"
              : "border-border bg-surface-700/30 text-muted",
          ].join(" ")}>
            <span className={`led ${aiReady ? "led-on" : "led-off"}`} />
            AI: {aiReady ? `${aiMode}` : "OFF"}
            {voiceCount > 0 && ` · ${voiceCount}`}
          </div>
        )}
      </div>

      {/* Right section */}
      <div className="flex items-center gap-3 text-[12px] text-muted">
        {onOpenHotkeySettings && (
          <button
            onClick={onOpenHotkeySettings}
            className="px-3 py-1.5 rounded-lg border border-border bg-surface-700/30 hover:bg-surface-700 hover:border-accent/30 text-[11px] font-body font-semibold text-muted hover:text-accent transition-all flex items-center gap-1.5 tracking-wider"
            title="快捷键设置"
          >
            <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M15 7l-4 4-4-4m0 6l4 4 4-4" />
            </svg>
            Hotkeys
          </button>
        )}

        {gpuName && (
          <span className="px-3 py-1 rounded-lg border border-border bg-surface-700/30 font-mono font-semibold text-[11px] text-muted tracking-wider">
            {gpuName}
          </span>
        )}

        <div className="flex items-center gap-1.5 px-3 py-1 rounded-lg border border-border/50 bg-surface-700/20">
          <span className={`led ${connected ? "led-on" : "led-danger"}`} />
          <span className="text-[11px] font-body font-semibold tracking-wider">
            {connected ? "Online" : "Offline"}
          </span>
        </div>
      </div>
    </header>
  );
}
