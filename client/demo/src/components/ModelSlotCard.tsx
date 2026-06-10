import React from "react";
import type { ModelSlotInfo } from "../types";

interface Props {
  slot: number;
  model: ModelSlotInfo | undefined;
  isActive: boolean;
  activeIndex?: number;
  onClick: (slot: number) => void;
}

const typeBadges: Record<string, { bg: string; text: string }> = {
  PitchShift:    { bg: "bg-amber-500/20", text: "text-amber-300" },
  Robot:         { bg: "bg-slate-400/20", text: "text-slate-300" },
  Reverb:        { bg: "bg-blue-400/20", text: "text-blue-300" },
  Echo:          { bg: "bg-teal-400/20", text: "text-teal-300" },
  Chorus:        { bg: "bg-purple-400/20", text: "text-purple-300" },
  Flanger:       { bg: "bg-cyan-400/20", text: "text-cyan-300" },
  Tremolo:       { bg: "bg-yellow-400/20", text: "text-yellow-300" },
  Distortion:    { bg: "bg-red-500/20", text: "text-red-300" },
  Bitcrusher:    { bg: "bg-lime-500/20", text: "text-lime-300" },
  WahWah:        { bg: "bg-fuchsia-400/20", text: "text-fuchsia-300" },
  RVC:           { bg: "bg-amber-500/20", text: "text-amber-300" },
  Beatrice:      { bg: "bg-purple-500/20", text: "text-purple-300" },
  Alien:         { bg: "bg-emerald-400/20", text: "text-emerald-300" },
  Phone:         { bg: "bg-gray-400/20", text: "text-gray-300" },
  Demon:         { bg: "bg-red-600/20", text: "text-red-300" },
  Chipmunk:      { bg: "bg-yellow-300/20", text: "text-yellow-200" },
  Underwater:    { bg: "bg-sky-400/20", text: "text-sky-300" },
  Vibrato:       { bg: "bg-rose-300/20", text: "text-rose-200" },
  Phaser:        { bg: "bg-violet-400/20", text: "text-violet-300" },
  Compressor:    { bg: "bg-amber-300/20", text: "text-amber-200" },
  Autotune:      { bg: "bg-cyan-300/20", text: "text-cyan-200" },
  RingMod:       { bg: "bg-orange-400/20", text: "text-orange-300" },
};

const descriptions: Record<string, string> = {
  PitchShift: "改变音调高低，声音变尖或变沉",
  Robot: "机械电子音，像机器人说话",
  Reverb: "添加空间混响，模拟大厅回声",
  Echo: "重复延时，产生回声效果",
  Chorus: "叠加多层声音，模拟合唱感",
  Flanger: "扫频呼啸，像飞机起飞声",
  Tremolo: "音量周期性波动颤动",
  Distortion: "声音失真，沙哑粗糙质感",
  Bitcrusher: "降低采样率，老式游戏机音质",
  WahWah: "哇音滤波，像哇音吉他",
  RVC: "AI 语音转换，变成目标音色",
  Beatrice: "AI 转换，女性音色",
  Alien: "外星人般怪异音效",
  Phone: "模拟电话窄频音质",
  Demon: "低沉恐怖恶魔音色",
  Chipmunk: "尖锐加速，花栗鼠音效",
  Underwater: "模拟水下朦胧听感",
  Vibrato: "音高周期性波动颤音",
  Phaser: "相位扫移，太空感音效",
  Compressor: "压缩动态范围，音量更均衡",
  Autotune: "自动修正音高，电音效果",
  RingMod: "环形调制，金属质感音效",
};

export function ModelSlotCard({ slot, model, isActive, activeIndex, onClick }: Props) {
  const type = model?.voiceChangerType ?? "";
  const name = model?.name ?? "空槽位";
  const isEmpty = !model;
  const badge = type ? typeBadges[type] : null;
  const desc = descriptions[type] ?? "";

  return (
    <button
      onClick={() => onClick(slot)}
      className={[
        "relative group flex flex-col items-center justify-center gap-2",
        "w-full aspect-square rounded-2xl transition-all duration-300 ease-out",
        "border-2",
        isActive
          ? "border-accent/50 bg-accent/5 shadow-amber-sm"
          : "border-border bg-surface-700/30 hover:border-border-light hover:bg-surface-700/50",
        "hover:shadow-lg hover:shadow-black/30",
        "active:animate-mechanical-press",
      ].join(" ")}
    >
      {/* Slot number */}
      <span className="absolute top-2.5 left-2.5 text-[11px] font-mono font-bold text-muted bg-surface-900/80 px-1.5 py-0.5 rounded-md tracking-wider">
        {String(slot).padStart(2, "0")}
      </span>

      {isEmpty ? (
        /* Empty jack socket */
        <div className="flex flex-col items-center gap-1.5 opacity-25 group-hover:opacity-40 transition-opacity">
          <div className="jack-ring w-10 h-10">
            <div className="center-pin" />
          </div>
          <span className="text-[11px] font-semibold text-muted">空</span>
        </div>
      ) : (
        <>
          {/* Active jack socket */}
          <div className={`jack-ring w-10 h-10 ${isActive ? "active" : ""}`}>
            <div className="center-pin" />
          </div>

          {/* Type badge - thicker, larger, higher contrast */}
          {badge && (
            <span className={[
              "px-2.5 py-1 rounded-lg text-[11px] font-bold border",
              isActive ? "border-accent/40" : "border-white/10",
              badge.bg, badge.text,
            ].join(" ")}>
              {name}
            </span>
          )}

          {/* Chained index */}
          {isActive && activeIndex !== undefined && (
            <span className="absolute bottom-2.5 text-[11px] font-mono font-bold text-accent tracking-wider">
              CH{activeIndex + 1}
            </span>
          )}

          {/* Description - popup above card (no border overlap) */}
          {desc && (
            <div className="tooltip-popup">
              <div className="bg-surface-900/95 backdrop-blur-sm border border-accent/30 rounded-xl px-3 py-2 shadow-xl shadow-black/50 whitespace-nowrap">
                <p className="text-[12px] leading-relaxed text-text-soft font-medium text-center">{desc}</p>
              </div>
            </div>
          )}
        </>
      )}
    </button>
  );
}
