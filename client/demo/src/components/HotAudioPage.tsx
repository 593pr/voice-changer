import React, { useState, useRef, useMemo } from "react";
import { useAppContext } from "../providers/AppProvider";
import type { HotAudioItem } from "../types";

function formatDuration(seconds: number): string {
  if (!seconds || seconds <= 0) return "--:--";
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
}

/* ---- Category constants ---- */
const DEFAULT_CATEGORIES = ["提示音效", "氛围音效", "趣味音效"];

/* ---- Editable name (inline) ---- */
function EditableName({ name, onSave }: { name: string; onSave: (newName: string) => void }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(name);
  const inputRef = useRef<HTMLInputElement>(null);

  const startEdit = () => { setDraft(name); setEditing(true); setTimeout(() => inputRef.current?.select(), 0); };
  const confirm = () => {
    const t = draft.trim();
    if (t && t !== name) onSave(t);
    setEditing(false);
  };

  if (!editing) {
    return (
      <span className="text-[12px] font-body font-semibold truncate cursor-pointer hover:text-accent transition-colors"
        onClick={startEdit} title="点击重命名">{name}</span>
    );
  }
  return (
    <input ref={inputRef} type="text" value={draft} onChange={e => setDraft(e.target.value)}
      onKeyDown={e => { if (e.key === "Enter") confirm(); if (e.key === "Escape") setEditing(false); }}
      onBlur={confirm}
      className="text-[12px] font-body font-semibold bg-surface-900 border border-accent/40 rounded-lg px-2 py-1 text-text-soft focus:outline-none w-full"
      onClick={e => e.stopPropagation()} />
  );
}

/* ---- Sound Card ---- */
function SoundCard({ item, isPlaying, onPlay, onDelete, onRename, showDelete }:
  { item: HotAudioItem; isPlaying: boolean; onPlay: (f: string) => void; onDelete?: (f: string) => void; onRename?: (f: string, n: string) => void; showDelete: boolean }) {
  const [hovered, setHovered] = useState(false);

  return (
    <div
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
      className={[
        "relative flex flex-col gap-2 p-4 rounded-2xl border cursor-pointer select-none transition-all duration-300 group",
        isPlaying
          ? "border-accent/50 bg-accent/8 shadow-[0_0_20px_rgba(212,153,46,0.12)]"
          : "border-border/50 bg-surface-800/30 hover:border-accent/30 hover:bg-surface-700/40 hover:-translate-y-0.5",
      ].join(" ")}
      onClick={() => onPlay(item.filename)}
    >
      {/* Left accent */}
      <div className={[
        "absolute left-0 top-0 bottom-0 w-[3px] rounded-l-2xl transition-all duration-500",
        isPlaying ? "bg-accent opacity-100" : hovered ? "bg-accent/60 opacity-100" : "bg-accent/0 opacity-0",
      ].join(" ")} />

      {/* Top row: icon + duration */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          {/* Waveform icon */}
          <div className="flex items-end gap-[1.5px] h-4 shrink-0">
            {[0.5, 1, 0.35, 0.85, 0.55].map((h, i) => (
              <span key={i} className="w-[2px] rounded-full transition-all duration-500"
                style={{
                  height: isPlaying ? `${h * 100}%` : `${h * 40}%`,
                  background: isPlaying ? "#d4992e" : hovered ? "#a89878" : "#5c5544",
                  animation: isPlaying ? `waveformAnim 0.5s ease-in-out infinite` : "none",
                  animationDelay: `${i * 0.1}s`,
                }} />
            ))}
          </div>
          {/* Category badge */}
          {item.category ? (
            <span className="text-[10px] px-1.5 py-0.5 rounded-md bg-accent/8 border border-accent/20 text-accent/70 font-body font-semibold">
              {item.category}
            </span>
          ) : (
            <span className="text-[10px] px-1.5 py-0.5 rounded-md bg-surface-600/50 border border-border/40 text-muted font-body font-semibold">
              自定义
            </span>
          )}
        </div>
        <span className="text-[11px] font-mono font-bold tabular-nums text-text-dim">{formatDuration(item.duration)}</span>
      </div>

      {/* Name */}
      <div className="min-w-0">
        {onRename ? (
          <EditableName name={item.name} onSave={n => onRename(item.filename, n)} />
        ) : (
          <span className="block text-[13px] font-body font-semibold truncate text-text-soft group-hover:text-white transition-colors">{item.name}</span>
        )}
      </div>

      {/* Bottom: play button + delete */}
      <div className="flex items-center justify-between">
        <button
          onClick={e => { e.stopPropagation(); onPlay(item.filename); }}
          className={[
            "w-8 h-8 rounded-full flex items-center justify-center transition-all duration-300",
            isPlaying
              ? "bg-accent/20 border border-accent/40 text-accent"
              : "bg-surface-700/40 border border-border/40 text-muted group-hover:border-accent/30 group-hover:text-accent",
          ].join(" ")}
        >
          {isPlaying ? (
            <div className="flex items-center gap-[2px]">
              <span className="w-[2px] h-2.5 rounded-sm bg-accent animate-pulse" style={{ animationDelay: "0s", animationDuration: "0.5s" }} />
              <span className="w-[2px] h-3.5 rounded-sm bg-accent animate-pulse" style={{ animationDelay: "0.12s", animationDuration: "0.5s" }} />
              <span className="w-[2px] h-2 rounded-sm bg-accent animate-pulse" style={{ animationDelay: "0.24s", animationDuration: "0.5s" }} />
            </div>
          ) : (
            <svg className="w-3.5 h-3.5 ml-0.5" fill="currentColor" viewBox="0 0 24 24"><path d="M8 5v14l11-7z" /></svg>
          )}
        </button>

        {showDelete && onDelete && (
          <button
            onClick={e => { e.stopPropagation(); onDelete(item.filename); }}
            className={[
              "w-6 h-6 rounded-full flex items-center justify-center transition-all duration-300",
              hovered ? "opacity-100" : "opacity-0",
              "text-muted hover:text-danger hover:bg-danger/10",
            ].join(" ")}
            title="删除"
          >
            <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        )}
      </div>
    </div>
  );
}

/* ---- Category section ---- */
function CategorySection({ title, items, playing, onPlay, onDelete, onRename, showDelete }:
  { title: string; items: HotAudioItem[]; playing: string | null; onPlay: (f: string) => void; onDelete?: (f: string) => void; onRename?: (f: string, n: string) => void; showDelete: boolean }) {
  if (items.length === 0) return null;
  return (
    <div>
      <div className="flex items-center gap-2 mb-3 px-1">
        <div className="flex items-center gap-1">
          <span className="w-1.5 h-1.5 rounded-full bg-meter-green animate-pulse" />
          <span className="w-1.5 h-1.5 rounded-full bg-meter-yellow animate-pulse" style={{ animationDelay: "0.3s" }} />
          <span className="w-1.5 h-1.5 rounded-full bg-meter-red animate-pulse" style={{ animationDelay: "0.6s" }} />
        </div>
        <h3 className="text-[12px] font-display font-bold text-muted uppercase tracking-[0.15em]">{title}</h3>
        <span className="text-[11px] font-mono font-bold text-text-dim">({items.length})</span>
      </div>
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-3">
        {items.map(item => (
          <SoundCard key={item.filename} item={item} isPlaying={playing === item.filename}
            onPlay={onPlay} onDelete={onDelete} onRename={onRename} showDelete={showDelete} />
        ))}
      </div>
    </div>
  );
}

/* ---- Main page ---- */
export function HotAudioPage() {
  const { state, uploadHotAudio, renameHotAudio, deleteHotAudio, playHotAudio, stopHotAudio } = useAppContext();
  const { hotAudios, hotAudioPlaying } = state;

  const [showModal, setShowModal] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [customName, setCustomName] = useState("");
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selCategory, setSelCategory] = useState<string>("全部");
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setSelectedFile(file);
    setCustomName(file.name.replace(/\.[^.]+$/, ""));
    setError(null);
  };

  const handleUpload = async () => {
    if (!selectedFile || !customName.trim()) return;
    setUploading(true); setError(null);
    try {
      await uploadHotAudio(selectedFile, customName.trim());
      setShowModal(false); setSelectedFile(null); setCustomName("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "导入失败");
    } finally { setUploading(false); }
  };

  const handlePlay = async (filename: string) => {
    if (hotAudioPlaying === filename) await stopHotAudio();
    else await playHotAudio(filename);
  };

  const defaultAudios = useMemo(() => hotAudios.filter(a => a.is_default), [hotAudios]);
  const userAudios = useMemo(() => hotAudios.filter(a => !a.is_default), [hotAudios]);

  const categoryFilters = useMemo(() => ["全部", ...DEFAULT_CATEGORIES, "自定义"], []);

  const displayedAudios = useMemo(() => {
    if (selCategory === "全部") return hotAudios;
    if (selCategory === "自定义") return userAudios;
    return hotAudios.filter(a => a.category === selCategory || (!a.is_default && selCategory === "自定义"));
  }, [hotAudios, selCategory, userAudios]);

  const groupedDefault = useMemo(() => {
    const grouped: Record<string, HotAudioItem[]> = {};
    for (const c of DEFAULT_CATEGORIES) {
      const items = defaultAudios.filter(a => a.category === c);
      if (items.length > 0) grouped[c] = items;
    }
    return grouped;
  }, [defaultAudios]);

  const filtering = selCategory !== "全部";
  const showAllSections = !filtering;

  return (
    <div className="flex-1 flex flex-col overflow-hidden scan-lines">
      {/* Top bar */}
      <div className="px-6 py-4 flex items-center justify-between shrink-0 border-b border-border">
        <div>
          <h2 className="text-lg font-display font-bold uppercase tracking-[0.12em] text-text-soft">音效库</h2>
          <p className="text-[11px] text-muted font-body font-medium mt-0.5 tracking-wider">
            {hotAudios.length > 0 ? `${hotAudios.length} 个音效` : "导入音频素材，一键播放到输出设备"}
          </p>
        </div>
        <button
          onClick={() => { setSelectedFile(null); setCustomName(""); setError(null); setShowModal(true); }}
          className="px-5 py-2.5 rounded-2xl border border-accent/30 bg-accent/10 hover:bg-accent/20 hover:scale-105 text-accent text-[13px] font-body font-bold tracking-wider transition-all duration-300 flex items-center gap-2 active:scale-95"
        >
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M12 4v16m8-8H4" />
          </svg>
          导入音效
        </button>
      </div>

      {/* Content area: sidebar + main */}
      <div className="flex-1 flex overflow-hidden">
        {/* Category sidebar */}
        <aside className="w-40 shrink-0 border-r border-border bg-surface-800/30 p-4 flex flex-col gap-1 overflow-y-auto">
          <p className="text-[10px] font-display font-bold text-text-dim uppercase tracking-[0.15em] mb-2">分类筛选</p>
          {categoryFilters.map(c => {
            const count = c === "全部" ? hotAudios.length
              : c === "自定义" ? userAudios.length
              : defaultAudios.filter(a => a.category === c).length;
            return (
              <button key={c}
                onClick={() => setSelCategory(c)}
                className={[
                  "text-left px-3 py-2 rounded-xl text-[12px] font-body font-semibold tracking-wider transition-all duration-200 flex items-center justify-between",
                  selCategory === c
                    ? "bg-accent/15 text-accent border border-accent/30"
                    : "text-muted hover:text-text-soft hover:bg-surface-700/30 border border-transparent",
                ].join(" ")}
              >
                <span>{c}</span>
                <span className="text-[10px] font-mono opacity-60">{count}</span>
              </button>
            );
          })}
        </aside>

        {/* Main grid */}
        <div className="flex-1 overflow-y-auto p-5">
          {hotAudios.length === 0 ? (
            <div className="flex flex-col items-center justify-center mt-20 text-muted">
              <div className="w-24 h-24 rounded-full border-2 border-dashed border-border/50 flex items-center justify-center mb-5 opacity-40 animate-pulse">
                <svg className="w-10 h-10" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={0.8}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M9 19V6l12-3v13M9 19c0 1.105-1.343 2-3 2s-3-.895-3-2 1.343-2 3-2 3 .895 3 2zm12-3c0 1.105-1.343 2-3 2s-3-.895-3-2 1.343-2 3-2 3 .895 3 2zM9 10l12-3" />
                </svg>
              </div>
              <p className="text-[15px] font-display font-bold uppercase tracking-wider">空空如也</p>
              <p className="text-[11px] mt-1 font-body font-medium text-text-dim">点击「导入音效」添加素材</p>
            </div>
          ) : filtering ? (
            <CategorySection title={selCategory} items={displayedAudios}
              playing={hotAudioPlaying} onPlay={handlePlay}
              onDelete={selCategory === "自定义" ? deleteHotAudio : undefined}
              onRename={selCategory === "自定义" ? renameHotAudio : undefined}
              showDelete={selCategory === "自定义"} />
          ) : (
            <div className="space-y-8">
              {/* Default categories */}
              {Object.entries(groupedDefault).map(([cat, items]) => (
                <CategorySection key={cat} title={cat} items={items}
                  playing={hotAudioPlaying} onPlay={handlePlay} showDelete={false} />
              ))}
              {/* User tracks */}
              {userAudios.length > 0 && (
                <CategorySection title="自定义音效" items={userAudios}
                  playing={hotAudioPlaying} onPlay={handlePlay}
                  onDelete={deleteHotAudio} onRename={renameHotAudio} showDelete={true} />
              )}
            </div>
          )}
        </div>
      </div>

      {/* Import Modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm animate-fade-up"
          onClick={() => !uploading && setShowModal(false)}>
          <div className="bg-surface-800 border border-border rounded-3xl w-full max-w-md mx-4 p-6 shadow-2xl panel-rack"
            onClick={e => e.stopPropagation()}>
            <h3 className="text-lg font-display font-bold uppercase tracking-[0.12em] text-text-soft mb-5">导入音效</h3>
            <div className="mb-4">
              <label className="block text-[12px] font-body font-semibold text-text-soft tracking-wider mb-2">选择文件</label>
              <input ref={fileInputRef} type="file"
                accept=".wav,.mp3,.ogg,.flac,.m4a,.aac,.wma" onChange={handleFileChange}
                className="block w-full text-[12px] text-text-soft file:mr-3 file:py-2 file:px-4 file:rounded-xl file:border file:border-accent/20 file:text-[12px] file:font-body file:font-bold file:bg-accent/10 file:text-accent hover:file:bg-accent/20 file:cursor-pointer file:transition-all file:tracking-wider" />
              <p className="text-[10px] text-text-dim mt-1.5 font-body font-medium">WAV / MP3 / OGG / FLAC / M4A / AAC / WMA</p>
            </div>
            <div className="mb-5">
              <label className="block text-[12px] font-body font-semibold text-text-soft tracking-wider mb-2">音效名称</label>
              <input type="text" value={customName} onChange={e => setCustomName(e.target.value)}
                placeholder="输入音效名称..." disabled={uploading}
                className="w-full px-3 py-2 rounded-xl bg-surface-900/80 border border-border text-[13px] font-body font-semibold text-text-soft placeholder:text-text-dim/50 focus:outline-none focus:border-accent/40 transition-all" />
            </div>
            {error && <p className="text-[11px] text-danger mb-4 font-body font-semibold">{error}</p>}
            <div className="flex items-center justify-end gap-3">
              <button onClick={() => setShowModal(false)} disabled={uploading}
                className="px-4 py-2 rounded-xl text-[12px] font-body font-bold text-muted hover:text-text-soft transition-all disabled:opacity-50 tracking-wider">取消</button>
              <button onClick={handleUpload} disabled={!selectedFile || !customName.trim() || uploading}
                className="px-5 py-2 rounded-xl border border-accent/30 bg-accent/15 text-accent text-[12px] font-body font-bold hover:bg-accent/25 transition-all disabled:opacity-30 disabled:cursor-not-allowed flex items-center gap-2 tracking-wider">
                {uploading ? <><div className="w-3.5 h-3.5 border-2 border-accent/30 border-t-accent rounded-full animate-spin" />导入中...</> : "确认导入"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
