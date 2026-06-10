import { useCallback, useRef } from "react";
import { useAppContext } from "../providers/AppProvider";
import { api } from "../utils/api";

export function useAudioStream() {
  const { state, dispatch, startStreaming, stopStreaming, updateSetting } = useAppContext();
  const { audioStream } = state;
  const streamRef = useRef<MediaStream | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);

  const startMicCapture = useCallback(async () => {
    try {
      // Start server-side audio capture
      await updateSetting("serverAudioMode", "true");
      await updateSetting("passThrough", false);

      // Also try browser capture as fallback
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          audio: { sampleRate: 16000, channelCount: 1, echoCancellation: false, noiseSuppression: false },
        });
        streamRef.current = stream;
        const audioCtx = new AudioContext({ sampleRate: 16000 });
        audioCtxRef.current = audioCtx;
        const micSource = audioCtx.createMediaStreamSource(stream);
        const captureProcessor = audioCtx.createScriptProcessor(4096, 1, 1);
        captureProcessor.onaudioprocess = (e: AudioProcessingEvent) => {
          const input = e.inputBuffer.getChannelData(0);
          const int16 = new Int16Array(input.length);
          for (let i = 0; i < input.length; i++)
            int16[i] = Math.max(-32768, Math.min(32767, Math.round(input[i] * 32767)));
          api.sendAudio(Date.now(), int16);
        };
        micSource.connect(captureProcessor);
        captureProcessor.connect(audioCtx.destination);
      } catch (e) {
        console.log("Browser mic not available, using server audio mode only");
      }

      // Set up Socket.IO for playback (used in browser-only mode)
      api.connect(
        (_timestamp, audioChunk, perf) => {
          dispatch({ type: "SET_AUDIO_STREAM", payload: { latency: perf[0] + perf[1] + perf[2], perf } });
          if (audioCtxRef.current) {
            const ctx = audioCtxRef.current;
            const buffer = ctx.createBuffer(1, audioChunk.length, ctx.sampleRate);
            const ch = buffer.getChannelData(0);
            for (let i = 0; i < audioChunk.length; i++) ch[i] = audioChunk[i] / 32768;
            const src = ctx.createBufferSource();
            src.buffer = buffer;
            src.connect(ctx.destination);
            src.start();
          }
        },
        (connected) => { dispatch({ type: "SET_CONNECTED", payload: connected }); }
      );

      startStreaming();
    } catch (e) {
      console.error("Start failed:", e);
      dispatch({ type: "SET_AUDIO_STREAM", payload: { isStreaming: false } });
    }
  }, [dispatch, startStreaming, updateSetting]);

  const stopMicCapture = useCallback(async () => {
    await updateSetting("passThrough", true);
    await updateSetting("serverAudioMode", "false");

    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close();
      audioCtxRef.current = null;
    }
    api.disconnect();
    dispatch({ type: "SET_CONNECTED", payload: false });
    stopStreaming();
  }, [dispatch, stopStreaming, updateSetting]);

  const toggle = useCallback(() => {
    if (audioStream.isStreaming) stopMicCapture();
    else startMicCapture();
  }, [audioStream.isStreaming, startMicCapture, stopMicCapture]);

  return {
    isStreaming: audioStream.isStreaming,
    latency: audioStream.latency,
    perf: audioStream.perf,
    connected: state.connected,
    serverActive: state.serverInfo?.serverAudioActive || false,
    toggle,
  };
}
