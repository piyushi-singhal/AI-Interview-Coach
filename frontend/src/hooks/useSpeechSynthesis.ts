// Browser text-to-speech (Spec §15.4): sentence chunking (≤200 chars), voice choice
// remembered in localStorage, cancel-before-speak, blocked-autoplay detection.
import { useCallback, useEffect, useState } from 'react';

const VOICE_KEY = 'aic.voice';
const CHUNK = 200;

export function chunkText(text: string, max = CHUNK): string[] {
  const sentences = text.match(/[^.!?]+[.!?]*\s*/g) ?? [text];
  const chunks: string[] = [];
  let current = '';
  for (const raw of sentences) {
    const s = raw.trim();
    if (!s) continue;
    if (s.length > max) {
      if (current) chunks.push(current);
      current = '';
      for (let i = 0; i < s.length; i += max) chunks.push(s.slice(i, i + max));
      continue;
    }
    if ((current + ' ' + s).trim().length > max) {
      chunks.push(current);
      current = s;
    } else {
      current = (current + ' ' + s).trim();
    }
  }
  if (current) chunks.push(current);
  return chunks;
}

function readVoice(): string | null {
  try {
    return localStorage.getItem(VOICE_KEY);
  } catch {
    return null;
  }
}

export function useSpeechSynthesis(lang = 'en-US') {
  const supported = typeof window !== 'undefined' && 'speechSynthesis' in window;
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [voiceName, setVoiceNameState] = useState<string | null>(readVoice);
  const [speaking, setSpeaking] = useState(false);
  const [blocked, setBlocked] = useState(false);

  useEffect(() => {
    if (!supported) return;
    const load = () => setVoices(window.speechSynthesis.getVoices());
    load();
    window.speechSynthesis.addEventListener?.('voiceschanged', load);
    return () => window.speechSynthesis.removeEventListener?.('voiceschanged', load);
  }, [supported]);

  const setVoiceName = useCallback((name: string) => {
    setVoiceNameState(name);
    try {
      localStorage.setItem(VOICE_KEY, name);
    } catch {
      // ignore
    }
  }, []);

  const pickVoice = useCallback((): SpeechSynthesisVoice | undefined => {
    const byName = voices.find((v) => v.name === voiceName);
    if (byName) return byName;
    const prefix = lang.split('-')[0] ?? 'en';
    return (
      voices.find((v) => v.lang === lang && v.default) ??
      voices.find((v) => v.lang === lang) ??
      voices.find((v) => v.lang.startsWith(prefix))
    );
  }, [voices, voiceName, lang]);

  const cancel = useCallback(() => {
    if (!supported) return;
    window.speechSynthesis.cancel();
    setSpeaking(false);
  }, [supported]);

  const speak = useCallback(
    (text: string) => {
      if (!supported || !text) return;
      window.speechSynthesis.cancel();
      const chunks = chunkText(text);
      const voice = pickVoice();
      setBlocked(false);
      chunks.forEach((chunk, i) => {
        const u = new SpeechSynthesisUtterance(chunk);
        u.lang = lang;
        if (voice) u.voice = voice;
        if (i === 0) u.onstart = () => setSpeaking(true);
        if (i === chunks.length - 1) u.onend = () => setSpeaking(false);
        u.onerror = (e) => {
          setSpeaking(false);
          if (e.error === 'not-allowed') setBlocked(true);
        };
        window.speechSynthesis.speak(u);
      });
    },
    [supported, pickVoice, lang],
  );

  useEffect(() => () => cancel(), [cancel]);

  return { supported, voices, voiceName, setVoiceName, speak, cancel, speaking, blocked };
}
