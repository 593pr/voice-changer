import React, { useState, useCallback, useRef, useEffect } from "react";

type TabId = "chat" | "game";

/* ---- Popover arrow ---- */
function Arrow() {
  return (
    <div className="absolute -top-1.5 left-1/2 -translate-x-1/2 w-3 h-3 rotate-45 bg-surface-700 border-l border-t border-border" />
  );
}

/* ---- Step block ---- */
function Step({ num, title, children }: { num: number; title: string; children: React.ReactNode }) {
  return (
    <div className="border-b border-border/30 pb-2.5 last:border-0 last:pb-0">
      <div className="flex items-center gap-1.5 mb-1">
        <span className="w-4 h-4 rounded-full bg-accent/15 border border-accent/30 flex items-center justify-center text-[10px] font-display font-bold text-accent shrink-0">
          {num}
        </span>
        <span className="text-[12px] font-body font-semibold text-text-soft">{title}</span>
      </div>
      <div className="text-[11px] text-muted leading-relaxed ml-5.5">
        {children}
      </div>
    </div>
  );
}

/* ---- Chat tab content ---- */
function ChatContent() {
  return (
    <div className="space-y-2.5">
      <Step num={1} title="系统声音设置">
        <p>打开 <strong className="text-text-soft">Windows 设置 → 系统 → 声音 → 更多声音设置</strong></p>
        <ul className="mt-1 space-y-0.5">
          <li><span className="text-meter-green">●</span> <strong className="text-text-soft">录制</strong>：将变声器输出的<strong className="text-text-soft">虚拟麦克风</strong>（如 VB-Cable）设为默认设备</li>
          <li><span className="text-meter-yellow">●</span> <strong className="text-text-soft">播放</strong>：将<strong className="text-text-soft">真实耳机/音箱</strong>设为默认设备</li>
        </ul>
      </Step>
      <Step num={2} title="QQ / 微信语音设置">
        <ul className="space-y-0.5">
          <li><span className="text-meter-green">●</span> <strong className="text-text-soft">麦克风</strong>：选择<strong className="text-text-soft">虚拟麦克风</strong></li>
          <li><span className="text-meter-yellow">●</span> <strong className="text-text-soft">扬声器</strong>：选择<strong className="text-text-soft">真实耳机/音箱</strong></li>
        </ul>
      </Step>
      <Step num={3} title="变声器自身设置">
        <ul className="space-y-0.5">
          <li><span className="text-meter-green">●</span> <strong className="text-text-soft">Input (Mic)</strong>：选择<strong className="text-text-soft">真实麦克风</strong></li>
          <li><span className="text-meter-yellow">●</span> <strong className="text-text-soft">Output (Speaker)</strong>：选择<strong className="text-text-soft">虚拟扬声器</strong></li>
        </ul>
      </Step>
      {/* signal flow */}
      <div className="rounded-lg bg-surface-900/70 border border-border/40 p-2 mt-2">
        <p className="text-[10px] font-display font-bold text-muted uppercase tracking-[0.12em] mb-1.5">信号流向</p>
        <div className="flex flex-wrap items-center gap-1 text-[10px] font-body font-semibold">
          <span className="px-1.5 py-0.5 rounded-md bg-accent/10 border border-accent/20 text-accent">真实麦克风</span>
          <span className="text-text-dim">→</span>
          <span className="px-1.5 py-0.5 rounded-md bg-accent/10 border border-accent/20 text-accent">变声器</span>
          <span className="text-text-dim">→</span>
          <span className="px-1.5 py-0.5 rounded-md bg-accent/10 border border-accent/20 text-accent">虚拟设备</span>
          <span className="text-text-dim">→</span>
          <span className="px-1.5 py-0.5 rounded-md bg-accent/10 border border-accent/20 text-accent">聊天/游戏</span>
        </div>
      </div>
    </div>
  );
}

/* ---- Game tab content ---- */
function GameContent() {
  return (
    <div className="space-y-2.5">
      <Step num={1} title="系统声音设置">
        <p>打开 <strong className="text-text-soft">Windows 设置 → 系统 → 声音 → 更多声音设置</strong></p>
        <ul className="mt-1 space-y-0.5">
          <li><span className="text-meter-green">●</span> <strong className="text-text-soft">录制</strong>：将变声器输出的<strong className="text-text-soft">虚拟麦克风</strong>设为默认设备</li>
          <li><span className="text-meter-yellow">●</span> <strong className="text-text-soft">播放</strong>：将<strong className="text-text-soft">真实耳机/音箱</strong>设为默认设备</li>
        </ul>
      </Step>
      <Step num={2} title="游戏内音频设置">
        <ul className="space-y-0.5">
          <li><span className="text-meter-green">●</span> <strong className="text-text-soft">语音输入/麦克风</strong>：选择<strong className="text-text-soft">虚拟麦克风</strong></li>
          <li><span className="text-meter-yellow">●</span> <strong className="text-text-soft">语音输出/扬声器</strong>：选择<strong className="text-text-soft">真实耳机</strong></li>
        </ul>
        <p className="mt-1 text-[10px] text-text-dim">
          若无独立语音设备选项，确保系统默认录制设备已是虚拟麦克风即可。
        </p>
      </Step>
      <Step num={3} title="变声器自身设置">
        <ul className="space-y-0.5">
          <li><span className="text-meter-green">●</span> <strong className="text-text-soft">Input (Mic)</strong>：选择<strong className="text-text-soft">真实麦克风</strong></li>
          <li><span className="text-meter-yellow">●</span> <strong className="text-text-soft">Output (Speaker)</strong>：选择<strong className="text-text-soft">虚拟扬声器</strong></li>
        </ul>
      </Step>
      <div className="rounded-lg bg-surface-900/70 border border-border/40 p-2 mt-2">
        <p className="text-[10px] font-display font-bold text-muted uppercase tracking-[0.12em] mb-1.5">信号流向</p>
        <div className="flex flex-wrap items-center gap-1 text-[10px] font-body font-semibold">
          <span className="px-1.5 py-0.5 rounded-md bg-accent/10 border border-accent/20 text-accent">真实麦克风</span>
          <span className="text-text-dim">→</span>
          <span className="px-1.5 py-0.5 rounded-md bg-accent/10 border border-accent/20 text-accent">变声器</span>
          <span className="text-text-dim">→</span>
          <span className="px-1.5 py-0.5 rounded-md bg-accent/10 border border-accent/20 text-accent">虚拟设备</span>
          <span className="text-text-dim">→</span>
          <span className="px-1.5 py-0.5 rounded-md bg-accent/10 border border-accent/20 text-accent">聊天/游戏</span>
        </div>
      </div>
    </div>
  );
}

/* ---- Main component ---- */
const POPOVER_W = 290;
const POPOVER_H = 370;
const BTN_SIZE = 40;
const GAP = 8;

function popoverOffset(flipY: boolean, flipX: boolean) {
  return {
    oy: flipY ? -(POPOVER_H + GAP) : BTN_SIZE + GAP,
    ox: flipX ? BTN_SIZE - POPOVER_W : 0,
  };
}

export function SetupGuide() {
  const [open, setOpen] = useState(false);
  const [tab, setTab] = useState<TabId>("chat");
  const [pos, setPos] = useState({ x: 0, y: 0 });
  const [flipY, setFlipY] = useState(false);
  const [flipX, setFlipX] = useState(false);
  const btnRef = useRef<HTMLButtonElement>(null);
  const popoverRef = useRef<HTMLDivElement>(null);
  const posRef = useRef({ x: 0, y: 0 });
  const dragRef = useRef({ sx: 0, sy: 0, px: 0, py: 0, moved: false, oy: 0, ox: 0 });
  const initialized = useRef(false);

  useEffect(() => {
    if (!initialized.current) {
      const x = window.innerWidth - BTN_SIZE - 20;
      const y = window.innerHeight - BTN_SIZE - 120;
      posRef.current = { x, y };
      setPos({ x, y });
      initialized.current = true;
    }
  }, []);

  // Close on outside click (but not on the trigger button)
  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      const target = e.target as Node;
      if (popoverRef.current && !popoverRef.current.contains(target)) {
        if (btnRef.current && !btnRef.current.contains(target)) {
          setOpen(false);
        }
      }
    };
    const timer = setTimeout(() => document.addEventListener("mousedown", onDown), 0);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("mousedown", onDown);
    };
  }, [open]);

  // Drag: direct DOM, works whether popover is open or closed
  const onBtnMouseDown = useCallback((e: React.MouseEvent) => {
    const btn = btnRef.current;
    if (!btn) return;

    dragRef.current = {
      sx: e.clientX,
      sy: e.clientY,
      px: posRef.current.x,
      py: posRef.current.y,
      moved: false,
      oy: 0,
      ox: 0,
    };

    // If popover is open, capture its offset from the button so we can move them together
    if (open) {
      const off = popoverOffset(flipY, flipX);
      dragRef.current.oy = off.oy;
      dragRef.current.ox = off.ox;
      const pp = popoverRef.current;
      if (pp) pp.style.transition = "none";
    }

    e.preventDefault();
    btn.style.transition = "none";

    const onMove = (ev: MouseEvent) => {
      const nx = dragRef.current.px + (ev.clientX - dragRef.current.sx);
      const ny = dragRef.current.py + (ev.clientY - dragRef.current.sy);
      const cx = Math.max(0, Math.min(nx, window.innerWidth - BTN_SIZE));
      const cy = Math.max(0, Math.min(ny, window.innerHeight - BTN_SIZE));
      if (cx !== posRef.current.x || cy !== posRef.current.y) {
        dragRef.current.moved = true;
      }
      posRef.current = { x: cx, y: cy };
      btn.style.left = cx + "px";
      btn.style.top = cy + "px";

      // Move popover together with button
      if (open && popoverRef.current) {
        const pp = popoverRef.current;
        const py = cy + dragRef.current.oy;
        const px = cx + dragRef.current.ox;
        pp.style.top = Math.max(4, Math.min(py, window.innerHeight - POPOVER_H - 4)) + "px";
        pp.style.left = Math.max(4, Math.min(px, window.innerWidth - POPOVER_W - 4)) + "px";
      }
    };

    const onUp = () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
      btn.style.transition = "";
      if (popoverRef.current) popoverRef.current.style.transition = "";
      setPos({ ...posRef.current });
    };

    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
  }, [open, flipY, flipX]);

  const handleBtnClick = useCallback(() => {
    if (dragRef.current.moved) return;
    if (open) {
      setOpen(false);
    } else {
      const p = posRef.current;
      const btnBottom = p.y + BTN_SIZE;
      setFlipY(window.innerHeight - btnBottom - GAP < POPOVER_H);
      setFlipX(window.innerWidth - (p.x + BTN_SIZE) < POPOVER_W);
      setOpen(true);
    }
  }, [open]);

  // Popover position (reads live posRef, not React state)
  const popoverStyle: React.CSSProperties = (() => {
    const p = pos; // snapshot for initial render; posRef is live during drag
    const top = flipY ? p.y - POPOVER_H - GAP : p.y + BTN_SIZE + GAP;
    const left = flipX ? p.x + BTN_SIZE - POPOVER_W : p.x;
    return {
      position: "fixed" as const,
      top: Math.max(4, Math.min(top, window.innerHeight - POPOVER_H - 4)),
      left: Math.max(4, Math.min(left, window.innerWidth - POPOVER_W - 4)),
      width: POPOVER_W,
      maxHeight: POPOVER_H,
    };
  })();

  const tabs: { id: TabId; label: string }[] = [
    { id: "chat", label: "聊天平台" },
    { id: "game", label: "游戏场景" },
  ];

  return (
    <>
      {/* Draggable trigger button */}
      <button
        ref={btnRef}
        onClick={handleBtnClick}
        onMouseDown={onBtnMouseDown}
        className="fixed z-[60] w-10 h-10 rounded-full bg-surface-700 border border-border shadow-lg flex items-center justify-center hover:border-accent/40 hover:bg-surface-600 hover:shadow-amber-sm transition-all select-none"
        style={{
          left: pos.x,
          top: pos.y,
          cursor: open ? "pointer" : "grab",
        }}
        title={open ? "点击关闭" : "设备设置指南（可拖拽移动）"}
      >
        <span className="text-accent text-[15px] font-display font-bold leading-none select-none">
          ?
        </span>
      </button>

      {/* Popover */}
      {open && (
        <div
          ref={popoverRef}
          className="fixed z-[59] rounded-xl panel-rack shadow-amber flex flex-col overflow-hidden animate-fade-up"
          style={popoverStyle}
        >
          <Arrow />
          {/* Tabs */}
          <div className="flex mx-2.5 mt-2.5 bg-surface-700/60 rounded-lg border border-border p-0.5 gap-0.5 shrink-0">
            {tabs.map((t) => (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                className={[
                  "flex-1 py-1.5 text-[12px] rounded-md font-body font-semibold tracking-wider transition-all duration-200",
                  tab === t.id
                    ? "bg-accent/15 text-accent border border-accent/30"
                    : "text-muted hover:text-white/70 border border-transparent",
                ].join(" ")}
              >
                {t.label}
              </button>
            ))}
          </div>

          {/* Content */}
          <div className="flex-1 overflow-y-auto px-3 py-2.5">
            {tab === "chat" ? <ChatContent /> : <GameContent />}
          </div>
        </div>
      )}
    </>
  );
}
