import { useEffect, useCallback } from "react";
import type { HotkeyBindings } from "../types";

/** Normalize a KeyboardEvent into a storable key string, e.g. "F1", "Ctrl+A" */
export function formatHotkey(e: KeyboardEvent): string {
  const parts: string[] = [];
  if (e.ctrlKey) parts.push("Ctrl");
  if (e.altKey) parts.push("Alt");
  if (e.shiftKey) parts.push("Shift");
  if (e.metaKey) parts.push("Meta");
  // Only consider the main key for non-modifier keys
  const key = e.key;
  if (!["Control", "Alt", "Shift", "Meta"].includes(key)) {
    parts.push(key.length === 1 ? key.toUpperCase() : key);
  }
  return parts.join("+");
}

export interface HotkeyActions {
  toggleMute: () => void;
  switchEffect: (slot: number) => void;
  playHotAudioByKey: (filename: string) => void;
}

/**
 * Listen for keyboard events and dispatch hotkey actions when a registered
 * binding matches. Skips events when focus is inside an input/textarea.
 */
export function useHotkeys(bindings: HotkeyBindings, actions: HotkeyActions) {
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      // Skip when focus is in an editable element
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;

      const key = formatHotkey(e);

      // Mute toggle
      if (bindings.muteToggle && key === bindings.muteToggle) {
        e.preventDefault();
        actions.toggleMute();
        return;
      }

      // DSP effect switch
      for (const [slotStr, boundKey] of Object.entries(bindings.effectSwitch)) {
        if (key === boundKey) {
          e.preventDefault();
          actions.switchEffect(Number(slotStr));
          return;
        }
      }

      // Hot audio
      for (const [filename, boundKey] of Object.entries(bindings.hotAudio)) {
        if (key === boundKey) {
          e.preventDefault();
          actions.playHotAudioByKey(filename);
          return;
        }
      }
    };

    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [bindings, actions]);
}

/**
 * Returns a one-shot key-capture callback.
 * Call `startCapture(onCapture)` to enter listening mode;
 * the next keypress (outside inputs) will be caught and passed to `onCapture`.
 */
export function useKeyCapture() {
  const startCapture = useCallback(
    (onCapture: (key: string) => void): (() => void) => {
      let cancelled = false;
      const handler = (e: KeyboardEvent) => {
        const tag = (e.target as HTMLElement)?.tagName;
        if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;

        e.preventDefault();
        e.stopPropagation();
        if (!cancelled) {
          onCapture(formatHotkey(e));
        }
        window.removeEventListener("keydown", handler, true);
      };
      // Use capturing phase so we beat the normal hotkey listener
      window.addEventListener("keydown", handler, true);
      return () => {
        cancelled = true;
        window.removeEventListener("keydown", handler, true);
      };
    },
    []
  );

  return startCapture;
}
