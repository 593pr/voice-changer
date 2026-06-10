import React from "react";

interface Props {
  label: string;
  value: number;
  min: number;
  max: number;
  step?: number;
  unit?: string;
  onChange: (val: number) => void;
}

export function ParameterSlider({ label, value, min, max, step = 0.01, unit = "", onChange }: Props) {
  const pct = ((value - min) / (max - min)) * 100;

  return (
    <div className="space-y-2">
      <div className="flex justify-between items-baseline">
        <label className="text-[12px] font-body font-semibold text-text-soft tracking-wider">{label}</label>
        <span className="text-[12px] font-mono font-bold text-accent tabular-nums">
          {value.toFixed(step < 1 ? 2 : 0)}{unit}
        </span>
      </div>
      <div className="relative">
        <div className="absolute inset-0 h-full w-full rounded-full bg-surface-900 border border-border overflow-hidden">
          <div
            className="h-full rounded-full transition-all duration-150"
            style={{
              width: `${pct}%`,
              background: pct > 85
                ? "linear-gradient(90deg, #7a9a5c, #c4a040 70%, #c44b3c)"
                : pct > 60
                  ? "linear-gradient(90deg, #7a9a5c, #c4a040)"
                  : "#7a9a5c",
              opacity: 0.3,
            }}
          />
        </div>
        <input
          type="range"
          min={min}
          max={max}
          step={step}
          value={value}
          onChange={(e) => onChange(parseFloat(e.target.value))}
          className="relative w-full h-1 rounded-full appearance-none cursor-pointer z-10"
          style={{ background: "transparent" }}
        />
      </div>
    </div>
  );
}
