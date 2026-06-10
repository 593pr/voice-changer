import React, { useState, useEffect } from "react";
import { useAppContext } from "../providers/AppProvider";
import { useKeyCapture } from "../hooks/useHotkeys";
import { api } from "../utils/api";

function KeycapDisplay({ binding }: { binding: string | null }) {
  if (!binding) {
    return (
      <span className="px-3 py-1 rounded-lg text-[11px] font-body font-medium text-text-dim italic border border-dashed border-border/40">
        —
      </span>
    );
  }

  return (
    <span className={[
      "px-3 py-1 rounded-lg text-[12px] font-mono font-bold text-text-soft",
      "bg-surface-600 border border-border-light",
      "shadow-[0_2px_0_#141210,0_3px_4px_rgba(0,0,0,0.4)]",
    ].join(" ")}>
      {binding}
    </span>
  );
}

function CaptureBadge({ binding, onChange }: { binding: string | null; onChange: (key: string | null) => void }) {
  const [capturing, setCapturing] = useState(false);
  const startCapture = useKeyCapture();
  const cancelRef = React.useRef<(() => void) | null>(null);

  const beginCapture = () => {
    setCapturing(true);
    cancelRef.current = startCapture((key) => {
      setCapturing(false);
      if (key !== "Escape") {
        onChange(key);
      }
    });
  };

  const handleClear = () => {
    if (cancelRef.current) cancelRef.current();
    setCapturing(false);
    onChange(null);
  };

  return (
    <div className="flex items-center gap-1.5">
      {capturing ? (
        <span className="px-3 py-1 rounded-lg text-[12px] bg-accent/15 border border-accent/30 text-accent animate-pulse font-mono font-bold min-w-[64px] text-center">
          ...
        </span>
      ) : (
        <KeycapDisplay binding={binding} />
      )}
      <button
        onClick={beginCapture}
        className="text-[11px] font-body font-semibold text-accent hover:text-accent-glow transition-colors tracking-wider px-2 py-1 rounded-lg border border-transparent hover:border-accent/20"
      >
        Set
      </button>
      {binding && !capturing && (
        <button
          onClick={handleClear}
          className="text-[11px] font-body font-semibold text-muted hover:text-danger transition-colors tracking-wider px-2 py-1"
        >
          Clear
        </button>
      )}
    </div>
  );
}

export function HotkeySettings({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { state, updateHotkeyBinding } = useAppContext();
  const { hotkeyBindings, serverInfo, hotAudios } = state;
  const [globalAvailable, setGlobalAvailable] = useState(true);

  useEffect(() => {
    if (!open) return;
    api.getHotkeyStatus().then(r => setGlobalAvailable(r.available)).catch(() => setGlobalAvailable(false));
  }, [open]);

  if (!open) return null;

  const dspSlots = serverInfo?.modelSlots?.filter(s => s.slot < 20) ?? [];
  const userAudios = hotAudios.filter(a => !a.is_default);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="bg-surface-800 border border-border rounded-3xl w-full max-w-lg mx-4 max-h-[80vh] flex flex-col shadow-2xl panel-rack"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="px-5 py-4 border-b border-border flex items-center justify-between shrink-0">
          <div>
            <h3 className="text-base font-display font-bold uppercase tracking-[0.12em] text-text-soft">Hotkeys</h3>
            <p className="text-[11px] text-muted font-body font-medium mt-0.5 tracking-wider">点击「SET」后按下目标按键即可绑定</p>
          </div>
          <button onClick={onClose} className="text-muted hover:text-text-soft transition-colors p-1 rounded-lg hover:bg-surface-700">
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        <div className="px-5 pt-3 space-y-2 shrink-0">
          {!globalAvailable && (
            <div className="px-3 py-2 rounded-xl border border-meter-yellow/30 bg-meter-yellow/5 text-[11px] font-body font-semibold text-meter-yellow/80 tracking-wider">
              Global hotkey unavailable. Install <code className="text-meter-yellow font-mono">keyboard</code> library on server.
            </div>
          )}
          <div className="px-3 py-2 rounded-xl border border-border bg-surface-700/20 text-[11px] font-body text-muted leading-relaxed">
            <span className="text-text-soft font-bold">Tip: </span>
            快捷键为<strong className="text-muted">系统级全局热键</strong>，游戏中也生效。
            建议使用 <strong className="text-accent/70 font-bold">F1-F12、Ctrl+Shift+数字、小键盘</strong> 等不冲突的按键。
          </div>
        </div>

        <div className="flex-1 overflow-y-auto px-5 py-4 space-y-5">
          <section>
            <h4 className="text-[12px] font-display font-bold text-muted uppercase tracking-[0.12em] mb-2 flex items-center gap-2">
              <svg className="w-4 h-4 text-accent" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M15.536 8.464a5 5 0 010 7.072M17.95 6.05a8 8 0 010 11.9M6.5 8.8l4.7-3.5a.5.5 0 01.8.4v12.6a.5.5 0 01-.8.4L6.5 15.2H3.5a1 1 0 01-1-1v-4.4a1 1 0 011-1h3z" />
              </svg>
              Global Control
            </h4>
            <div className="flex items-center justify-between px-3 py-2.5 rounded-xl border border-border bg-surface-700/20">
              <span className="text-[12px] font-body font-semibold text-text-soft tracking-wider">Mute Toggle</span>
              <CaptureBadge
                binding={hotkeyBindings.muteToggle}
                onChange={(key) => updateHotkeyBinding("muteToggle", key)}
              />
            </div>
          </section>

          {dspSlots.length > 0 && (
            <section>
              <h4 className="text-[12px] font-display font-bold text-muted uppercase tracking-[0.12em] mb-2 flex items-center gap-2">
                <svg className="w-4 h-4 text-accent" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M9 19V6l12-3v13M9 19c0 1.105-1.343 2-3 2s-3-.895-3-2 1.343-2 3-2 3 .895 3 2zm12-3c0 1.105-1.343 2-3 2s-3-.895-3-2 1.343-2 3-2 3 .895 3 2zM9 10l12-3" />
                </svg>
                DSP Effects
              </h4>
              <div className="space-y-1 max-h-32 overflow-y-auto">
                {dspSlots.map((slot) => (
                  <div key={slot.slot} className="flex items-center justify-between px-3 py-2 rounded-xl border border-border/50 bg-surface-700/10 hover:bg-surface-700/30 transition-colors">
                    <span className="text-[12px] font-body font-semibold text-text-soft truncate mr-3 tracking-wider">{slot.name}</span>
                    <CaptureBadge
                      binding={hotkeyBindings.effectSwitch[slot.slot] ?? null}
                      onChange={(key) => updateHotkeyBinding("effectSwitch", key, String(slot.slot))}
                    />
                  </div>
                ))}
              </div>
            </section>
          )}

          {userAudios.length > 0 && (
            <section>
              <h4 className="text-[12px] font-display font-bold text-muted uppercase tracking-[0.12em] mb-2 flex items-center gap-2">
                <svg className="w-4 h-4 text-accent" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z" />
                  <path strokeLinecap="round" strokeLinejoin="round" d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
                Hot Audio
              </h4>
              <div className="space-y-1 max-h-32 overflow-y-auto">
                {userAudios.map((audio) => (
                  <div key={audio.filename} className="flex items-center justify-between px-3 py-2 rounded-xl border border-border/50 bg-surface-700/10 hover:bg-surface-700/30 transition-colors">
                    <span className="text-[12px] font-body font-semibold text-text-soft truncate mr-3 tracking-wider">{audio.name}</span>
                    <CaptureBadge
                      binding={hotkeyBindings.hotAudio[audio.filename] ?? null}
                      onChange={(key) => updateHotkeyBinding("hotAudio", key, audio.filename)}
                    />
                  </div>
                ))}
              </div>
            </section>
          )}

          {userAudios.length === 0 && (
            <p className="text-[11px] text-muted font-body font-medium text-center py-3 tracking-wider">导入音频后可为其设置快捷键</p>
          )}
        </div>

        <div className="px-5 py-3 border-t border-border shrink-0 text-right">
          <button
            onClick={onClose}
            className="px-6 py-2 rounded-xl border border-accent/30 bg-accent/10 hover:bg-accent/20 text-accent text-[13px] font-body font-bold tracking-wider transition-all"
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
}
