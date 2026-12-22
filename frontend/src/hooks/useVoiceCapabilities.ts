// Voice capability selection (Spec §15.1).
import { usePublicConfig } from './usePublicConfig';

export type VoiceInputProvider = 'browser' | 'openai' | 'none';
export type VoiceOutputProvider = 'browser' | 'openai' | 'none';

export function getSpeechRecognitionCtor(): SpeechRecognitionCtor | null {
  if (typeof window === 'undefined') return null;
  const w = window as unknown as {
    SpeechRecognition?: SpeechRecognitionCtor;
    webkitSpeechRecognition?: SpeechRecognitionCtor;
  };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}

export function selectProviders(opts: {
  browserStt: boolean;
  serverStt: boolean;
  mediaRecorder: boolean;
  browserTts: boolean;
  serverTts: boolean;
}): { input: VoiceInputProvider; output: VoiceOutputProvider } {
  const input: VoiceInputProvider = opts.browserStt
    ? 'browser'
    : opts.serverStt && opts.mediaRecorder
      ? 'openai'
      : 'none';
  const output: VoiceOutputProvider = opts.browserTts
    ? 'browser'
    : opts.serverTts
      ? 'openai'
      : 'none';
  return { input, output };
}

export function useVoiceCapabilities() {
  const { data: config } = usePublicConfig();
  const providers = selectProviders({
    browserStt: getSpeechRecognitionCtor() !== null,
    serverStt: config?.stt_server_enabled ?? false,
    mediaRecorder: typeof window !== 'undefined' && 'MediaRecorder' in window,
    browserTts: typeof window !== 'undefined' && 'speechSynthesis' in window,
    serverTts: config?.tts_server_enabled ?? false,
  });
  const reason =
    providers.input === 'none'
      ? 'Voice input is not supported in this browser. Try Chrome or Edge, or keep typing.'
      : null;
  return { ...providers, reason, sttModel: config?.stt_model ?? null };
}

// Minimal Web Speech API typings (not in TypeScript's DOM lib).
export interface SpeechRecognitionAlternativeLike {
  transcript: string;
  confidence: number;
}
export interface SpeechRecognitionResultLike {
  isFinal: boolean;
  0: SpeechRecognitionAlternativeLike;
  length: number;
}
export interface SpeechRecognitionEventLike {
  resultIndex: number;
  results: ArrayLike<SpeechRecognitionResultLike>;
}
export interface SpeechRecognitionLike {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((e: SpeechRecognitionEventLike) => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
}
export type SpeechRecognitionCtor = new () => SpeechRecognitionLike;
