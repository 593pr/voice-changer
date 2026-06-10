import React from "react";
import { useAppContext } from "../providers/AppProvider";

export function PerformanceBar() {
  const { state } = useAppContext();
  const { serverInfo, audioStream } = state;
  if (!serverInfo) return null;

  const gpu = serverInfo.gpus?.[0];
  const activeModel = serverInfo.modelSlots?.find((s) => s.slot === serverInfo.modelSlotIndex);
  const hasModel = (serverInfo.modelSlots?.length ?? 0) > 0;
  const processMs = audioStream.perf.length >= 2 ? audioStream.perf[1] : 0;

  const vuLevel = Math.min(100, Math.max(0, (processMs / 40) * 100));

  return (
    <div className="flex items-center justify-between px-4 py-2 bg-surface-800/60 border-t border-border text-[12px] font-body font-semibold text-muted">
      <div className="flex items-center gap-5">
        {gpu && (
          <span className="flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-meter-green" />
            {gpu.name}
          </span>
        )}
        {activeModel && (
          <span className="flex items-center gap-1.5">
            <span className="led led-on" />
            {activeModel.name}
          </span>
        )}
      </div>

      <div className="flex items-center gap-4">
        {audioStream.perf.length >= 2 && (
          <span className="tabular-nums text-amber-500/80 font-mono font-bold text-[12px]">
            PROC: {processMs.toFixed(0)}ms
          </span>
        )}

        <div className="flex items-center gap-2">
          <div className="flex gap-[1px]">
            {Array.from({ length: 8 }).map((_, i) => {
              const segPct = ((i + 1) / 8) * 100;
              const on = vuLevel >= segPct;
              let color = "bg-meter-green";
              if (i >= 6) color = "bg-meter-red";
              else if (i >= 5) color = "bg-meter-yellow";
              return (
                <span
                  key={i}
                  className={[
                    "w-2 h-3.5 rounded-sm transition-colors duration-300",
                    on ? color : "bg-surface-500/30",
                  ].join(" ")}
                />
              );
            })}
          </div>

          <span className={[
            "px-2.5 py-0.5 rounded-lg text-[11px] font-body font-bold tracking-wider border",
            hasModel
              ? "border-accent/30 bg-accent/10 text-accent"
              : "border-border bg-surface-700/30 text-muted",
          ].join(" ")}>
            {hasModel ? "READY" : "NO LOAD"}
          </span>
        </div>
      </div>
    </div>
  );
}
