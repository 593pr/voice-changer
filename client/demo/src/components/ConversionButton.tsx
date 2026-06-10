import React from "react";
import { useAudioStream } from "../hooks/useAudioStream";

export function ConversionButton() {
  const { isStreaming, latency, serverActive, toggle } = useAudioStream();

  return (
    <div className="flex flex-col items-center gap-4">
      {/* Large industrial push-button */}
      <button
        onClick={toggle}
        className={[
          "relative w-36 h-36 rounded-full flex flex-col items-center justify-center gap-1.5",
          "transition-all duration-300 focus:outline-none select-none",
          "btn-industrial",
          isStreaming
            ? "!border-danger/50 !shadow-[0_3px_0_#3a1510,0_6px_12px_rgba(0,0,0,0.5),inset_0_1px_0_rgba(255,255,255,0.03),0_0_24px_rgba(196,75,60,0.25)]"
            : "!border-amber-500/30 !shadow-[0_3px_0_#1a1000,0_6px_12px_rgba(0,0,0,0.5),inset_0_1px_0_rgba(255,255,255,0.03),0_0_24px_rgba(212,153,46,0.2)]",
        ].join(" ")}
        title={isStreaming ? "停止变声" : "开始变声"}
      >
        <span className={[
          "absolute inset-0 rounded-full border-2 opacity-30",
          isStreaming ? "border-danger animate-pulse" : "border-accent animate-led-breathe",
        ].join(" ")} style={{ animationDuration: "2s" }} />
        <span className="absolute inset-[6px] rounded-full border border-white/5" />

        {isStreaming ? (
          <svg className="w-14 h-14 text-danger relative z-10" fill="currentColor" viewBox="0 0 24 24">
            <rect x="6" y="4" width="4" height="16" rx="1.5" />
            <rect x="14" y="4" width="4" height="16" rx="1.5" />
          </svg>
        ) : (
          <svg className="w-14 h-14 text-accent relative z-10 ml-1" fill="currentColor" viewBox="0 0 24 24">
            <path d="M7 4.5v15l13-7.5L7 4.5z" />
          </svg>
        )}

        <span className={[
          "text-[14px] font-display font-bold tracking-[0.15em] relative z-10",
          isStreaming ? "text-danger" : "text-accent",
        ].join(" ")}>
          {isStreaming ? "STOP" : "START"}
        </span>
      </button>

      {isStreaming && (
        <div className="flex flex-col items-center gap-2">
          <div className="flex items-center gap-2 px-4 py-1.5 rounded-xl border border-border/50 bg-surface-700/30">
            <span className="led led-on" />
            <span className="text-[13px] font-mono font-bold text-text-soft tabular-nums">
              LATENCY: {latency.toFixed(1)}ms
            </span>
          </div>
          <span className={[
            "text-[12px] px-3 py-1 rounded-lg border font-body font-semibold tracking-wider",
            serverActive
              ? "border-accent/30 bg-accent/10 text-accent"
              : "border-border bg-surface-700/30 text-muted",
          ].join(" ")}>
            {serverActive ? "Server Active" : "Browser Mode"}
          </span>
        </div>
      )}
    </div>
  );
}
