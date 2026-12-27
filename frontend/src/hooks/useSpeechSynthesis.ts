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

// macOS novelty / effect voices: never chosen automatically and hidden from the picker.
const NOVELTY =
  /^(albert|bad news|bahh|bells|boing|bubbles|cellos|good news|jester|organ|superstar|trinoids|whisper|wobble|zarvox|fred|junior|ralph|kathy)\b/i;
// Apple's older formant voices: usable but robotic, so ranked below everything natural.
const ROBOTIC = /^(eddy|flo|grandma|grandpa|reed|rocko|sandy|shelley)\b/i;
// Natural-sounding standard voices that ship with macOS / iOS.
const GOOD_APPLE =
  /^(samantha|ava|allison|susan|zoe|evan|nathan|tom|joelle|noelle|daniel|karen|moira|tessa|serena|kate|oliver|rishi|veena)\b/i;

function voiceQuality(v: SpeechSynthesisVoice): number {
  const n = v.name;
  if (NOVELTY.test(n)) return -1;
  if (/natural|neural|premium/i.test(n)) return 100;
  if (/enhanced/i.test(n)) return 90;
  if (/^google/i.test(n)) return 80;
  if (/^microsoft/i.test(n)) return 60;
  if (GOOD_APPLE.test(n)) return 50;
  if (ROBOTIC.test(n)) return 5;
  return 20;
}

/** Voices for `lang`'s language, best-sounding first, with novelty voices removed. */
export function rankVoices(voices: SpeechSynthesisVoice[], lang: string): SpeechSynthesisVoice[] {
  const prefix = (lang.split('-')[0] ?? 'en').toLowerCase();
  const norm = (l: string) => l.replace('_', '-').toLowerCase();
  const score = (v: SpeechSynthesisVoice) =>
    voiceQuality(v) + (norm(v.lang) === lang.toLowerCase() ? 10 : 0);
  return voices
    .filter((v) => norm(v.lang).startsWith(prefix) && voiceQuality(v) >= 0)
    .sort((a, b) => score(b) - score(a) || a.name.localeCompare(b.name));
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
    const load = () => setVoices(rankVoices(window.speechSynthesis.getVoices(), lang));
    load();
    window.speechSynthesis.addEventListener?.('voiceschanged', load);
    return () => window.speechSynthesis.removeEventListener?.('voiceschanged', load);
  }, [supported, lang]);

  const setVoiceName = useCallback((name: string) => {
    setVoiceNameState(name);
    try {
      localStorage.setItem(VOICE_KEY, name);
    } catch {
      // ignore
    }
  }, []);

  const pickVoice = useCallback((): SpeechSynthesisVoice | undefined => {
    return voices.find((v) => v.name === voiceName) ?? voices[0];
  }, [voices, voiceName]);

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
