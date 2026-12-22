// Browser speech-to-text (Spec §15.2): continuous + interim results, auto-restart on
// silence (200 ms delay, max 20 restarts per answer), auto-stop at 180 s.
import { useCallback, useEffect, useRef, useState } from 'react';

import { getSpeechRecognitionCtor } from './useVoiceCapabilities';
import type { SpeechRecognitionEventLike, SpeechRecognitionLike } from './useVoiceCapabilities';

export const MAX_RESTARTS = 20;
export const RESTART_DELAY_MS = 200;
export const MAX_RECORDING_MS = 180_000;

const ERROR_MESSAGES: Record<string, string> = {
  'not-allowed':
    'Microphone permission was denied. Allow it in your browser settings or type your answer.',
  'service-not-allowed': 'Speech recognition is blocked in this browser. Please type your answer.',
  'no-speech': 'No speech was detected. Try again closer to the microphone.',
  'audio-capture': 'No microphone was found. Check your audio input device.',
  network: "The browser's speech service needs an internet connection.",
  aborted: 'Recording was stopped.',
};

export function friendlySpeechError(code: string): string {
  return ERROR_MESSAGES[code] ?? `Speech recognition error: ${code}`;
}

export function useSpeechRecognition(lang = 'en-US') {
  const [listening, setListening] = useState(false);
  const [finalTranscript, setFinalTranscript] = useState('');
  const [interimTranscript, setInterimTranscript] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [elapsedMs, setElapsedMs] = useState(0);
  const recRef = useRef<SpeechRecognitionLike | null>(null);
  const wantRef = useRef(false);
  const restartsRef = useRef(0);
  const confidencesRef = useRef<number[]>([]);
  const startedAtRef = useRef<number | null>(null);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const finalRef = useRef('');

  const clearTimer = () => {
    if (timerRef.current) clearInterval(timerRef.current);
    timerRef.current = null;
  };

  const stop = useCallback(() => {
    wantRef.current = false;
    clearTimer();
    recRef.current?.stop();
    setListening(false);
    setInterimTranscript('');
  }, []);

  const start = useCallback(() => {
    const Ctor = getSpeechRecognitionCtor();
    if (!Ctor) {
      setError('Speech recognition is not supported in this browser.');
      return;
    }
    const rec = new Ctor();
    rec.lang = lang;
    rec.continuous = true;
    rec.interimResults = true;
    rec.onresult = (e: SpeechRecognitionEventLike) => {
      let interim = '';
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const result = e.results[i];
        if (!result) continue;
        const alt = result[0];
        if (result.isFinal) {
          finalRef.current = `${finalRef.current} ${alt.transcript}`.trim();
          if (typeof alt.confidence === 'number' && alt.confidence > 0) {
            confidencesRef.current.push(alt.confidence);
          }
        } else {
          interim += alt.transcript;
        }
      }
      setFinalTranscript(finalRef.current);
      setInterimTranscript(interim);
    };
    rec.onerror = (e) => {
      if (e.error === 'no-speech' && wantRef.current) return; // silence: onend will restart
      setError(friendlySpeechError(e.error));
      if (
        e.error === 'not-allowed' ||
        e.error === 'audio-capture' ||
        e.error === 'service-not-allowed'
      ) {
        wantRef.current = false;
      }
    };
    rec.onend = () => {
      if (wantRef.current && restartsRef.current < MAX_RESTARTS) {
        restartsRef.current += 1;
        setTimeout(() => {
          if (wantRef.current) {
            try {
              rec.start();
            } catch {
              wantRef.current = false;
              setListening(false);
            }
          }
        }, RESTART_DELAY_MS);
        return;
      }
      wantRef.current = false;
      clearTimer();
      setListening(false);
    };
    recRef.current = rec;
    wantRef.current = true;
    restartsRef.current = 0;
    confidencesRef.current = [];
    finalRef.current = '';
    setFinalTranscript('');
    setInterimTranscript('');
    setError(null);
    startedAtRef.current = Date.now();
    setElapsedMs(0);
    clearTimer();
    timerRef.current = setInterval(() => {
      const elapsed = Date.now() - (startedAtRef.current ?? Date.now());
      setElapsedMs(elapsed);
      if (elapsed >= MAX_RECORDING_MS) stop();
    }, 250);
    try {
      rec.start();
      setListening(true);
    } catch {
      setError('Could not start the microphone.');
      wantRef.current = false;
    }
  }, [lang, stop]);

  useEffect(
    () => () => {
      wantRef.current = false;
      clearTimer();
      recRef.current?.abort();
    },
    [],
  );

  const confidence = confidencesRef.current.length
    ? confidencesRef.current.reduce((a, b) => a + b, 0) / confidencesRef.current.length
    : null;

  return {
    listening,
    finalTranscript,
    interimTranscript,
    error,
    elapsedMs,
    confidence,
    restarts: restartsRef.current,
    start,
    stop,
  };
}
