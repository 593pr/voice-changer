import React from "react";
import { useAppContext } from "../providers/AppProvider";
import { ModelSlotCard } from "./ModelSlotCard";
import type { ModelSlotInfo } from "../types";

const DSP_SLOTS = 20;

export function ModelSlotGrid() {
  const { state, toggleEffect } = useAppContext();
  const { serverInfo, activeEffects } = state;

  const dspSlots: (ModelSlotInfo | undefined)[] = Array.from(
    { length: DSP_SLOTS },
    (_, i) => serverInfo?.modelSlots?.find((s) => s.slot === i)
  );

  const handleClick = async (slot: number) => {
    await toggleEffect(slot);
  };

  const activeCount = activeEffects.length;

  return (
    <div className="space-y-3">
      {/* Section header */}
      <div className="flex items-center justify-between px-1">
        <div className="flex items-center gap-2.5">
          <div className="flex items-center gap-1">
            <span className="w-2 h-2 rounded-full bg-meter-green" />
            <span className="w-2 h-2 rounded-full bg-meter-yellow" />
            <span className="w-2 h-2 rounded-full bg-meter-red" />
          </div>
          <h2 className="text-[13px] font-display font-bold text-muted uppercase tracking-[0.15em]">
            DSP Effects
          </h2>
        </div>
        <div className="flex items-center gap-2">
          {activeCount > 0 && (
            <span className="text-[12px] font-mono font-bold text-accent">
              {activeCount} ACTIVE
            </span>
          )}
          <span className="text-[11px] font-mono font-semibold text-muted">
            CH 0—19
          </span>
        </div>
      </div>

      {/* Patch bay grid */}
      <div className="panel-rack rounded-3xl p-5">
        <div className="grid grid-cols-5 gap-3">
          {dspSlots.map((model, i) => {
            const idx = activeEffects.indexOf(i);
            return (
              <ModelSlotCard
                key={i}
                slot={i}
                model={model}
                isActive={idx !== -1}
                activeIndex={idx !== -1 ? idx : undefined}
                onClick={handleClick}
              />
            );
          })}
        </div>
      </div>
    </div>
  );
}
