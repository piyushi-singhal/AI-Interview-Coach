// Server STT fallback recorder (Spec §15.3): first supported MIME type, 120 s cap.
import { useCallback, useEffect, useRef, useState } from 'react';

export const MIME_CANDIDATES = [
  'audio/webm;codecs=opus',
  'audio/webm',
  'audio/ogg;codecs=opus',
  'audio/mp4',
];
export const MAX_SERVER_RECORDING_MS = 120_000;

export function pickMimeType(): string | null {
  if (typeof MediaRecorder === 'undefined') return null;
  return MIME_CANDIDATES.find((m) => MediaRecorder.isTypeSupported(m)) ?? null;
}

export function useMediaRecorder(maxBytes: number) {
  const [recording, setRecording] = useState(false);
  const [elapsedMs, setElapsedMs] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const startedRef = useRef(0);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const resolveRef = useRef<((r: { blob: Blob; durationMs: number } | null) => void) | null>(null);

  const cleanup = () => {
    if (timerRef.current) clearInterval(timerRef.current);
    timerRef.current = null;
    recorderRef.current?.stream.getTracks().forEach((t) => t.stop());
  };

  const stop = useCallback((): Promise<{ blob: Blob; durationMs: number } | null> => {
    const rec = recorderRef.current;
    if (!rec || rec.state === 'inactive') return Promise.resolve(null);
    return new Promise((resolve) => {
      resolveRef.current = resolve;
      rec.stop();
    });
  }, []);

  const start = useCallback(async () => {
    setError(null);
    const mime = pickMimeType();
    if (!mime) {
      setError('Audio recording is not supported in this browser.');
      return;
    }
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      setError(
        'Microphone permission was denied. Allow it in your browser settings or type your answer.',
      );
      return;
    }
    const rec = new MediaRecorder(stream, { mimeType: mime });
    chunksRef.current = [];
    rec.ondataavailable = (e) => {
      if (e.data.size) chunksRef.current.push(e.data);
    };
    rec.onstop = () => {
      cleanup();
      setRecording(false);
      const blob = new Blob(chunksRef.current, { type: mime.split(';')[0] });
      const durationMs = Date.now() - startedRef.current;
      if (blob.size > maxBytes) {
        setError('The recording is too large. Please record a shorter answer.');
        resolveRef.current?.(null);
      } else {
        resolveRef.current?.({ blob, durationMs });
      }
      resolveRef.current = null;
    };
    recorderRef.current = rec;
    startedRef.current = Date.now();
    setElapsedMs(0);
    rec.start(1000);
    setRecording(true);
    timerRef.current = setInterval(() => {
      const elapsed = Date.now() - startedRef.current;
      setElapsedMs(elapsed);
      if (elapsed >= MAX_SERVER_RECORDING_MS && rec.state === 'recording') rec.stop();
    }, 250);
  }, [maxBytes]);

  useEffect(() => () => cleanup(), []);

  return { recording, elapsedMs, error, start, stop };
}
