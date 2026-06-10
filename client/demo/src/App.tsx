import React, { useState } from "react";
import { AppProvider, useAppContext } from "./providers/AppProvider";
import { Header } from "./components/Header";
import { ModelSlotGrid } from "./components/ModelSlotGrid";
import { ParameterPanel } from "./components/ParameterPanel";
import { DeviceSelector } from "./components/DeviceSelector";
import { ConversionButton } from "./components/ConversionButton";
import { MonitorPanel } from "./components/MonitorPanel";
import { PerformanceBar } from "./components/PerformanceBar";
import { AIPanel } from "./components/AIPanel";
import { HotAudioPage } from "./components/HotAudioPage";
import { HotkeySettings } from "./components/HotkeySettings";
import { SetupGuide } from "./components/SetupGuide";
import { useHotkeys } from "./hooks/useHotkeys";

function VoiceChangerPage() {
  const { state } = useAppContext();
  const { serverInfo } = state;

  return (
    <div className="flex-1 flex relative overflow-hidden scan-lines">
      <ParameterPanel />
      <main className="flex-1 flex flex-col items-center gap-8 px-6 py-8 pb-20 overflow-y-auto transition-all duration-300">
        {!serverInfo ? (
          <div className="flex flex-col items-center gap-6 mt-32">
            <div className="relative">
              <div className="w-20 h-20 rounded-full border-3 border-amber-500/20 border-t-amber-500 animate-spin" />
              <div className="absolute inset-2 rounded-full border-2 border-amber-500/10 border-b-amber-500/30 animate-spin" style={{ animationDuration: "2.5s", animationDirection: "reverse" }} />
            </div>
            <div className="text-center space-y-2">
              <p className="text-[15px] font-display font-bold text-amber-500/80 uppercase tracking-[0.15em]">Connecting</p>
              <p className="text-[13px] text-muted animate-pulse font-body font-medium">正在连接服务器...</p>
            </div>
            <div className="waveform-bars opacity-30">
              <span /><span /><span /><span /><span /><span /><span /><span />
            </div>
          </div>
        ) : (
          <>
            <div className="w-full max-w-4xl animate-fade-up"><ModelSlotGrid /></div>
            <div className="w-full max-w-4xl animate-fade-up stagger-2"><AIPanel /></div>
            <div className="animate-fade-up stagger-3"><ConversionButton /></div>
            <div className="w-full max-w-lg animate-fade-up stagger-4"><MonitorPanel /></div>
            <div className="w-full max-w-lg animate-fade-up stagger-5"><DeviceSelector /></div>
          </>
        )}
      </main>
    </div>
  );
}

function AppContent() {
  const { state, updateSetting, startStreaming, stopStreaming, playHotAudio } = useAppContext();
  const { currentPage, hotkeyBindings, audioStream, hotAudios } = state;
  const [hotkeySettingsOpen, setHotkeySettingsOpen] = useState(false);

  useHotkeys(hotkeyBindings, {
    toggleMute: () => {
      if (audioStream.isStreaming) {
        stopStreaming();
      } else {
        startStreaming();
      }
    },
    switchEffect: (slot) => {
      updateSetting("modelSlotIndex", slot);
    },
    playHotAudioByKey: (filename) => {
      const audio = hotAudios.find(a => a.filename === filename);
      if (audio) playHotAudio(filename);
    },
  });

  return (
    <div className="h-screen w-screen flex flex-col bg-surface-900 overflow-hidden">
      <Header onOpenHotkeySettings={() => setHotkeySettingsOpen(true)} />
      {currentPage === "voice" ? <VoiceChangerPage /> : <HotAudioPage />}
      <PerformanceBar />
      <SetupGuide />
      <HotkeySettings open={hotkeySettingsOpen} onClose={() => setHotkeySettingsOpen(false)} />
    </div>
  );
}

export default function App() {
  return (<AppProvider><AppContent /></AppProvider>);
}
