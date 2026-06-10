import { io, Socket } from "socket.io-client";
import type { ServerInfo, HotAudioItem } from "../types";

const API_BASE = ""; // same origin in production

export class VoiceChangerAPI {
  private socket: Socket | null = null;
  private onAudioResponse: ((timestamp: number, audio: Int16Array, perf: number[]) => void) | null = null;
  private onConnectionChange: ((connected: boolean) => void) | null = null;

  // ---- REST API ----

  async getInfo(): Promise<ServerInfo> {
    const res = await fetch(`${API_BASE}/info`);
    if (!res.ok) throw new Error(`GET /info failed: ${res.status}`);
    return res.json();
  }

  async getPerformance(): Promise<Record<string, unknown>> {
    const res = await fetch(`${API_BASE}/performance`);
    if (!res.ok) throw new Error(`GET /performance failed: ${res.status}`);
    return res.json();
  }

  async updateSettings(key: string, val: string | number | boolean): Promise<ServerInfo> {
    const formData = new FormData();
    formData.append("key", key);
    formData.append("val", String(val));
    const res = await fetch(`${API_BASE}/update_settings`, {
      method: "POST",
      body: formData,
    });
    if (!res.ok) throw new Error(`POST /update_settings failed: ${res.status}`);
    return res.json();
  }

  // ---- Socket.IO ----

  connect(onAudio: (timestamp: number, audio: Int16Array, perf: number[]) => void, onConnection: (connected: boolean) => void): void {
    this.onAudioResponse = onAudio;
    this.onConnectionChange = onConnection;

    // Connect to the /test namespace
    this.socket = io("/test", {
      transports: ["websocket", "polling"],
      reconnection: true,
      reconnectionDelay: 1000,
    });

    this.socket.on("connect", () => {
      console.log("[Socket.IO] connected");
      this.onConnectionChange?.(true);
    });

    this.socket.on("disconnect", () => {
      console.log("[Socket.IO] disconnected");
      this.onConnectionChange?.(false);
    });

    this.socket.on("response", (data: [number, ArrayBuffer, number[]]) => {
      const [timestamp, bin, perf] = data;
      const audio = new Int16Array(bin);
      this.onAudioResponse?.(timestamp, audio, perf);
    });
  }

  disconnect(): void {
    if (this.socket) {
      this.socket.disconnect();
      this.socket = null;
    }
  }

  sendAudio(timestamp: number, audioData: Int16Array): void {
    if (this.socket?.connected) {
      const buf = audioData.buffer.slice(0);
      this.socket.emit("request_message", [timestamp, buf]);
    }
  }

  isConnected(): boolean {
    return this.socket?.connected ?? false;
  }

  // ---- Hot Audio ----

  async uploadHotAudio(file: File, name: string): Promise<HotAudioItem> {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("name", name);
    const res = await fetch(`${API_BASE}/upload_hot_audio`, {
      method: "POST",
      body: formData,
    });
    if (!res.ok) throw new Error(`POST /upload_hot_audio failed: ${res.status}`);
    const data = await res.json();
    if (data.status !== "OK") throw new Error(data.error || "Upload failed");
    return data.item;
  }

  async getHotAudios(): Promise<HotAudioItem[]> {
    const res = await fetch(`${API_BASE}/hot_audios`);
    if (!res.ok) throw new Error(`GET /hot_audios failed: ${res.status}`);
    const data = await res.json();
    return data.items ?? [];
  }

  async renameHotAudio(filename: string, newName: string): Promise<void> {
    const formData = new FormData();
    formData.append("filename", filename);
    formData.append("new_name", newName);
    const res = await fetch(`${API_BASE}/rename_hot_audio`, {
      method: "POST",
      body: formData,
    });
    if (!res.ok) throw new Error(`POST /rename_hot_audio failed: ${res.status}`);
  }

  async deleteHotAudio(filename: string): Promise<void> {
    const formData = new FormData();
    formData.append("filename", filename);
    const res = await fetch(`${API_BASE}/hot_audio`, {
      method: "DELETE",
      body: formData,
    });
    if (!res.ok) throw new Error(`DELETE /hot_audio failed: ${res.status}`);
  }

  async playHotAudio(filename: string): Promise<void> {
    const formData = new FormData();
    formData.append("filename", filename);
    const res = await fetch(`${API_BASE}/play_hot_audio`, {
      method: "POST",
      body: formData,
    });
    if (!res.ok) throw new Error(`POST /play_hot_audio failed: ${res.status}`);
  }

  async stopHotAudio(): Promise<void> {
    const res = await fetch(`${API_BASE}/stop_hot_audio`, { method: "POST" });
    if (!res.ok) throw new Error(`POST /stop_hot_audio failed: ${res.status}`);
  }

  async getHotAudioPlaying(): Promise<string | null> {
    const res = await fetch(`${API_BASE}/hot_audio_playing`);
    if (!res.ok) return null;
    const data = await res.json();
    return data.playing ? data.filename : null;
  }

  // ---- Global Hotkeys ----

  async syncHotkeys(bindings: Record<string, unknown>): Promise<{ status: string; global: boolean }> {
    const res = await fetch(`${API_BASE}/update_hotkeys_body`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(bindings),
    });
    if (!res.ok) throw new Error(`POST /update_hotkeys_body failed: ${res.status}`);
    return res.json();
  }

  async getHotkeyStatus(): Promise<{ available: boolean; bindings: Record<string, unknown> }> {
    const res = await fetch(`${API_BASE}/hotkey_status`);
    if (!res.ok) throw new Error(`GET /hotkey_status failed: ${res.status}`);
    return res.json();
  }
}

// Singleton
export const api = new VoiceChangerAPI();
