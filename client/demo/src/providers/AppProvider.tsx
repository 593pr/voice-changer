import React, { createContext, useContext, useReducer, useEffect, useCallback, type ReactNode } from "react";
import { api } from "../utils/api";
import type { AppState, ServerInfo, AudioStreamState, PageId, HotAudioItem, HotkeyBindings } from "../types";

// ---- Actions ----
type Action =
  | { type: "SET_SERVER_INFO"; payload: ServerInfo }
  | { type: "SET_CONNECTED"; payload: boolean }
  | { type: "SET_AUDIO_STREAM"; payload: Partial<AudioStreamState> }
  | { type: "SET_ACTIVE_SLOT"; payload: number }
  | { type: "TOGGLE_SIDEBAR" }
  | { type: "SET_PAGE"; payload: PageId }
  | { type: "SET_HOT_AUDIOS"; payload: HotAudioItem[] }
  | { type: "SET_HOT_AUDIO_PLAYING"; payload: string | null }
  | { type: "SET_HOTKEY_BINDINGS"; payload: HotkeyBindings };

const HK_STORAGE_KEY = "ycvoice_hotkeys";

function loadHotkeyBindings(): HotkeyBindings {
  try {
    const raw = localStorage.getItem(HK_STORAGE_KEY);
    if (raw) return JSON.parse(raw);
  } catch (_) {}
  return { muteToggle: null, effectSwitch: {}, hotAudio: {} };
}

const initialState: AppState = {
  serverInfo: null,
  connected: false,
  audioStream: { isStreaming: false, latency: 0, perf: [0, 0, 0] },
  activeSlot: -1,
  activeEffects: [],
  sidebarOpen: true,
  currentPage: "voice",
  hotAudios: [],
  hotAudioPlaying: null,
  hotkeyBindings: loadHotkeyBindings(),
};

function reducer(state: AppState, action: Action): AppState {
  switch (action.type) {
    case "SET_SERVER_INFO":
      return {
        ...state,
        serverInfo: action.payload,
        activeSlot: action.payload.modelSlotIndex ?? state.activeSlot,
        activeEffects: (action.payload as any).activeEffects ?? state.activeEffects,
      };
    case "SET_CONNECTED":
      return { ...state, connected: action.payload };
    case "SET_AUDIO_STREAM":
      return { ...state, audioStream: { ...state.audioStream, ...action.payload } };
    case "SET_ACTIVE_SLOT":
      return { ...state, activeSlot: action.payload };
    case "TOGGLE_SIDEBAR":
      return { ...state, sidebarOpen: !state.sidebarOpen };
    case "SET_PAGE":
      return { ...state, currentPage: action.payload };
    case "SET_HOT_AUDIOS":
      return { ...state, hotAudios: action.payload };
    case "SET_HOT_AUDIO_PLAYING":
      return { ...state, hotAudioPlaying: action.payload };
    case "SET_HOTKEY_BINDINGS":
      return { ...state, hotkeyBindings: action.payload };
    default:
      return state;
  }
}

// ---- Context ----
interface AppContextValue {
  state: AppState;
  dispatch: React.Dispatch<Action>;
  updateSetting: (key: string, val: string | number | boolean) => Promise<void>;
  toggleEffect: (slot: number) => Promise<void>;
  startStreaming: () => void;
  stopStreaming: () => void;
  setPage: (page: PageId) => void;
  refreshHotAudios: () => Promise<void>;
  uploadHotAudio: (file: File, name: string) => Promise<void>;
  renameHotAudio: (filename: string, newName: string) => Promise<void>;
  deleteHotAudio: (filename: string) => Promise<void>;
  playHotAudio: (filename: string) => Promise<void>;
  stopHotAudio: () => Promise<void>;
  updateHotkeyBinding: (category: string, key: string | null, target?: string) => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export function useAppContext(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useAppContext must be used within AppProvider");
  return ctx;
}

// ---- Provider ----
export function AppProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(reducer, initialState);

  // Poll server info every 2 seconds (REST only, no Socket.IO here)
  useEffect(() => {
    let running = true;
    const poll = async () => {
      try {
        const info = await api.getInfo();
        if (running && info.status === "OK") {
          dispatch({ type: "SET_SERVER_INFO", payload: info });
        }
      } catch (_e) {
        // Server may not be ready
      }
    };
    poll();
    const interval = setInterval(poll, 2000);
    return () => {
      running = false;
      clearInterval(interval);
    };
  }, []);

  const updateSetting = useCallback(async (key: string, val: string | number | boolean) => {
    try {
      const info = await api.updateSettings(key, val);
      if (info.status === "OK") {
        dispatch({ type: "SET_SERVER_INFO", payload: info });
      }
    } catch (e) {
      console.error("updateSetting failed:", e);
    }
  }, []);

  const toggleEffect = useCallback(async (slot: number) => {
    try {
      const info = await api.updateSettings("toggleEffect", slot);
      if (info.status === "OK") {
        dispatch({ type: "SET_SERVER_INFO", payload: info });
      }
    } catch (e) {
      console.error("toggleEffect failed:", e);
    }
  }, []);

  const startStreaming = useCallback(() => {
    updateSetting("passThrough", false);
    dispatch({ type: "SET_AUDIO_STREAM", payload: { isStreaming: true } });
    dispatch({ type: "SET_CONNECTED", payload: api.isConnected() });
  }, [updateSetting]);

  const stopStreaming = useCallback(() => {
    updateSetting("passThrough", true);
    dispatch({ type: "SET_AUDIO_STREAM", payload: { isStreaming: false } });
  }, [updateSetting]);

  const setPage = useCallback((page: PageId) => {
    dispatch({ type: "SET_PAGE", payload: page });
  }, []);

  const refreshHotAudios = useCallback(async () => {
    try {
      const items = await api.getHotAudios();
      dispatch({ type: "SET_HOT_AUDIOS", payload: items });
    } catch (_e) {
      // Server may not be ready
    }
  }, []);

  // Poll hot audio list when on hot audio page
  useEffect(() => {
    if (state.currentPage !== "hotaudio") return;
    refreshHotAudios();
    const interval = setInterval(refreshHotAudios, 3000);
    return () => clearInterval(interval);
  }, [state.currentPage, refreshHotAudios]);

  // Poll playback state
  useEffect(() => {
    let running = true;
    const poll = async () => {
      try {
        const filename = await api.getHotAudioPlaying();
        if (running) {
          dispatch({ type: "SET_HOT_AUDIO_PLAYING", payload: filename });
        }
      } catch (_e) {}
    };
    const interval = setInterval(poll, 1000);
    return () => { running = false; clearInterval(interval); };
  }, []);

  const uploadHotAudio = useCallback(async (file: File, name: string) => {
    await api.uploadHotAudio(file, name);
    await refreshHotAudios();
  }, [refreshHotAudios]);

  const renameHotAudio = useCallback(async (filename: string, newName: string) => {
    await api.renameHotAudio(filename, newName);
    await refreshHotAudios();
  }, [refreshHotAudios]);

  const deleteHotAudio = useCallback(async (filename: string) => {
    await api.deleteHotAudio(filename);
    await refreshHotAudios();
  }, [refreshHotAudios]);

  const playHotAudio = useCallback(async (filename: string) => {
    await api.playHotAudio(filename);
    dispatch({ type: "SET_HOT_AUDIO_PLAYING", payload: filename });
  }, []);

  const stopHotAudio = useCallback(async () => {
    await api.stopHotAudio();
    dispatch({ type: "SET_HOT_AUDIO_PLAYING", payload: null });
  }, []);

  const updateHotkeyBinding = useCallback((category: string, key: string | null, target?: string) => {
    const bindings = { ...state.hotkeyBindings };
    if (category === "muteToggle") {
      bindings.muteToggle = key;
    } else if (category === "effectSwitch" && target) {
      const next = { ...bindings.effectSwitch };
      if (key) {
        next[Number(target)] = key;
      } else {
        delete next[Number(target)];
      }
      bindings.effectSwitch = next;
    } else if (category === "hotAudio" && target) {
      const next = { ...bindings.hotAudio };
      if (key) {
        next[target] = key;
      } else {
        delete next[target];
      }
      bindings.hotAudio = next;
    }
    dispatch({ type: "SET_HOTKEY_BINDINGS", payload: bindings });
  }, [state.hotkeyBindings]);

  // Persist hotkey bindings to localStorage and sync to backend
  useEffect(() => {
    try {
      localStorage.setItem(HK_STORAGE_KEY, JSON.stringify(state.hotkeyBindings));
    } catch (_) {}
    // Sync to backend for global hotkey registration
    api.syncHotkeys(state.hotkeyBindings as unknown as Record<string, unknown>).catch(() => {});
  }, [state.hotkeyBindings]);

  // On initial load, try to pull bindings from backend
  useEffect(() => {
    api.getHotkeyStatus().then((res) => {
      if (res.available && res.bindings && Object.keys(res.bindings as object).length > 0) {
        const remote = res.bindings as any;
        const merged = {
          muteToggle: remote.muteToggle ?? loadHotkeyBindings().muteToggle,
          effectSwitch: { ...loadHotkeyBindings().effectSwitch, ...remote.effectSwitch },
          hotAudio: { ...loadHotkeyBindings().hotAudio, ...remote.hotAudio },
        };
        dispatch({ type: "SET_HOTKEY_BINDINGS", payload: merged });
      }
    }).catch(() => {});
  }, []);

  return (
    <AppContext.Provider value={{
      state, dispatch, updateSetting, toggleEffect, startStreaming, stopStreaming,
      setPage, refreshHotAudios, uploadHotAudio, renameHotAudio, deleteHotAudio,
      playHotAudio, stopHotAudio, updateHotkeyBinding,
    }}>
      {children}
    </AppContext.Provider>
  );
}