import React, { useCallback, useMemo } from "react";
import { useAppContext } from "../providers/AppProvider";
import type { AudioDevice } from "../types";

function effectiveDeviceId(savedId: unknown, devices: AudioDevice[]): string {
  if (devices.length === 0) return "";
  const id = typeof savedId === "number" ? savedId : -1;
  const exists = devices.some(d => d.index === id);
  return exists ? String(id) : "";
}

export function MonitorPanel() {
  const { state, updateSetting } = useAppContext();
  const { serverInfo } = state;
  const outputDevices: AudioDevice[] = serverInfo?.serverOutputDevices ?? [];
  const enabled = !!(serverInfo as any)?.monitorEnabled;
  const volume = (serverInfo as any)?.monitorVolume ?? 1.0;

  const deviceValue = useMemo(
    () => effectiveDeviceId((serverInfo as any)?.monitorOutputDeviceId, outputDevices),
    [(serverInfo as any)?.monitorOutputDeviceId, outputDevices]
  );

  const handleToggle = useCallback(() => {
    updateSetting("monitorEnabled", !enabled);
  }, [updateSetting, enabled]);

  const handleDeviceChange = useCallback(
    (e: React.ChangeEvent<HTMLSelectElement>) => {
      const val = e.target.value;
      if (val !== "") updateSetting("monitorOutputDeviceId", parseInt(val));
    },
    [updateSetting]
  );

  const handleVolumeChange = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      updateSetting("monitorVolume", parseFloat(e.target.value));
    },
    [updateSetting]
  );

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2 px-1">
        <span className={`w-2 h-2 rounded-full ${enabled ? "bg-meter-green" : "bg-surface-500"}`} />
        <h2 className="text-[13px] font-display font-bold text-muted uppercase tracking-[0.15em]">
          Sidetone Monitor
        </h2>
      </div>
      <div className="panel-rack rounded-3xl p-4 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <span className="text-[13px] font-body font-bold text-text-soft tracking-wider">Monitor</span>
            <p className="text-[11px] text-muted mt-0.5 font-body font-medium">通过耳机实时听到变声后的效果</p>
          </div>
          <button
            onClick={handleToggle}
            className={`toggle-mechanical ${enabled ? "on" : ""}`}
            role="switch"
            aria-checked={enabled}
          >
            <span className="knob" />
          </button>
        </div>

        {enabled && (
          <>
            <div className="space-y-1.5">
              <label className="text-[12px] font-body font-semibold text-text-soft tracking-wider">
                Output Device
              </label>
              <select value={deviceValue} onChange={handleDeviceChange}
                className="w-full h-10 px-3 rounded-xl bg-surface-900/80 border border-border text-[13px] font-body font-semibold
                  focus:outline-none focus:border-accent/40 focus:ring-1 focus:ring-accent/20
                  appearance-none cursor-pointer transition-colors text-text-soft hover:text-white">
                {outputDevices.length === 0 ? (
                  <option value="">扫描中...</option>
                ) : (outputDevices.map((dev) => (
                  <option key={dev.index} value={dev.index}>{dev.name}</option>
                )))}
              </select>
            </div>

            <div className="space-y-2">
              <div className="flex justify-between">
                <label className="text-[12px] font-body font-semibold text-text-soft tracking-wider">Volume</label>
                <span className="text-[13px] font-mono font-bold text-accent tabular-nums">{Math.round(volume * 100)}%</span>
              </div>
              <input
                type="range"
                min="0.05"
                max="2.0"
                step="0.01"
                value={volume}
                onChange={handleVolumeChange}
                className="w-full"
                style={{
                  background: `linear-gradient(to right, #d4992e ${((volume - 0.05) / 1.95) * 100}%, #1a1714 ${((volume - 0.05) / 1.95) * 100}%)`,
                }}
              />
            </div>
          </>
        )}
      </div>
    </div>
  );
}
