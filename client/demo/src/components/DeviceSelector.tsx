import React, { useCallback, useMemo } from "react";
import { useAppContext } from "../providers/AppProvider";
import type { AudioDevice } from "../types";

function effectiveDeviceId(savedId: unknown, devices: AudioDevice[]): string {
  if (devices.length === 0) return "";
  const id = typeof savedId === "number" ? savedId : -1;
  const exists = devices.some(d => d.index === id);
  return exists ? String(id) : "";
}

export function DeviceSelector() {
  const { state, updateSetting } = useAppContext();
  const { serverInfo } = state;
  const inputDevices: AudioDevice[] = serverInfo?.serverInputDevices ?? [];
  const outputDevices: AudioDevice[] = serverInfo?.serverOutputDevices ?? [];

  const inputValue = useMemo(
    () => effectiveDeviceId(serverInfo?.serverInputDeviceId, inputDevices),
    [serverInfo?.serverInputDeviceId, inputDevices]
  );
  const outputValue = useMemo(
    () => effectiveDeviceId(serverInfo?.serverOutputDeviceId, outputDevices),
    [serverInfo?.serverOutputDeviceId, outputDevices]
  );

  const handleInputChange = useCallback(
    (e: React.ChangeEvent<HTMLSelectElement>) => {
      const val = e.target.value;
      if (val !== "") updateSetting("serverInputDeviceId", parseInt(val));
    },
    [updateSetting]
  );
  const handleOutputChange = useCallback(
    (e: React.ChangeEvent<HTMLSelectElement>) => {
      const val = e.target.value;
      if (val !== "") updateSetting("serverOutputDeviceId", parseInt(val));
    },
    [updateSetting]
  );

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2 px-1">
        <span className="w-2 h-2 rounded-full bg-meter-yellow" />
        <h2 className="text-[13px] font-display font-bold text-muted uppercase tracking-[0.15em]">
          Audio I/O
        </h2>
      </div>
      <div className="panel-rack rounded-3xl p-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="space-y-1.5">
            <label className="text-[12px] font-body font-semibold text-text-soft tracking-wider flex items-center gap-1.5">
              <svg className="w-3.5 h-3.5 text-meter-green" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M19 11a7 7 0 01-7 7m0 0a7 7 0 01-7-7m7 7v4m0 0H8m4 0h4m-4-8a3 3 0 01-3-3V5a3 3 0 116 0v6a3 3 0 01-3 3z" />
              </svg>
              Input (Mic)
            </label>
            <select value={inputValue} onChange={handleInputChange}
              className="w-full h-10 px-3 rounded-xl bg-surface-900/80 border border-border text-[13px] font-body font-semibold
                focus:outline-none focus:border-accent/40 focus:ring-1 focus:ring-accent/20
                appearance-none cursor-pointer transition-colors text-text-soft hover:text-white">
              {inputDevices.length === 0 ? (
                <option value="">扫描中...</option>
              ) : (inputDevices.map((dev) => (
                <option key={dev.index} value={dev.index}>{dev.name}</option>
              )))}
            </select>
          </div>

          <div className="space-y-1.5">
            <label className="text-[12px] font-body font-semibold text-text-soft tracking-wider flex items-center gap-1.5">
              <svg className="w-3.5 h-3.5 text-meter-yellow" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M15.536 8.464a5 5 0 010 7.072M17.95 6.05a8 8 0 010 11.9M6.5 8.8l4.7-3.5a.5.5 0 01.8.4v12.6a.5.5 0 01-.8.4L6.5 15.2H3.5a1 1 0 01-1-1v-4.4a1 1 0 011-1h3z" />
              </svg>
              Output (Speaker)
            </label>
            <select value={outputValue} onChange={handleOutputChange}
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
        </div>
      </div>
    </div>
  );
}
