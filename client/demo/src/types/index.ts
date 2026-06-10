export interface GPUInfo {
  id: number;
  name: string;
  memory: number;
}

export interface ModelSlotInfo {
  slot: number;
  voiceChangerType: string;
  name: string;
  description?: string;
  [key: string]: unknown;
}

export interface AIModelSlot {
  slot: number;
  voiceChangerType: string;
  name: string;
  description?: string;
}

export interface AIStatus {
  hubert_loaded: boolean;
  hifigan_loaded: boolean;
  voice_models: Record<string, boolean>;
  active_model: string | null;
  providers: string[];
  mode: string;
}

export interface AudioDevice {
  name: string;
  index: number;
  [key: string]: unknown;
}

export interface SampleModel {
  name: string;
  id: string;
  type: string;
  [key: string]: unknown;
}

export interface ServerInfo {
  status: string;
  modelSlotIndex: number;
  passThrough: boolean;
  gpus: GPUInfo[];
  modelSlots: ModelSlotInfo[];
  sampleModels: SampleModel[];
  python: string;
  serverInputDevices: AudioDevice[];
  serverOutputDevices: AudioDevice[];
  serverMonitorDevices: AudioDevice[];
  serverAudioActive?: boolean;
  aiModels?: AIModelSlot[];
  aiStatus?: AIStatus;
  [key: string]: unknown;
}

export interface ParameterDef {
  key: string;
  label: string;
  type: "slider" | "dropdown" | "toggle";
  value: number | string | boolean;
  min?: number;
  max?: number;
  step?: number;
  options?: { label: string; value: string | number }[];
  unit?: string;
}

export interface AudioStreamState {
  isStreaming: boolean;
  latency: number;
  perf: number[];
}

export interface HotAudioItem {
  filename: string;
  name: string;
  duration: number;
  added_at: number;
  is_default?: boolean;
  category?: string;
}

export interface HotkeyBindings {
  muteToggle: string | null;
  effectSwitch: Record<number, string>;
  hotAudio: Record<string, string>;
}

export type PageId = "voice" | "hotaudio";

export interface AppState {
  serverInfo: ServerInfo | null;
  connected: boolean;
  audioStream: AudioStreamState;
  activeSlot: number;
  activeEffects: number[];
  sidebarOpen: boolean;
  currentPage: PageId;
  hotAudios: HotAudioItem[];
  hotAudioPlaying: string | null;
  hotkeyBindings: HotkeyBindings;
}
