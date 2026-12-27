import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  MAX_RESTARTS,
  RESTART_DELAY_MS,
  useSpeechRecognition,
} from '../hooks/useSpeechRecognition';
import { chunkText, rankVoices } from '../hooks/useSpeechSynthesis';
import { selectProviders } from '../hooks/useVoiceCapabilities';
import type { SpeechRecognitionLike } from '../hooks/useVoiceCapabilities';

class MockRecognition implements SpeechRecognitionLike {
  static instances: MockRecognition[] = [];
  lang = '';
  continuous = false;
  interimResults = false;
  onresult: SpeechRecognitionLike['onresult'] = null;
  onerror: SpeechRecognitionLike['onerror'] = null;
  onend: SpeechRecognitionLike['onend'] = null;
  starts = 0;
  constructor() {
    MockRecognition.instances.push(this);
  }
  start() {
    this.starts += 1;
  }
  stop() {
    this.onend?.();
  }
  abort() {}
  emit(results: { transcript: string; isFinal: boolean; confidence?: number }[], resultIndex = 0) {
    const list = results.map((r) =>
      Object.assign([{ transcript: r.transcript, confidence: r.confidence ?? 0.9 }], {
        isFinal: r.isFinal,
      }),
    );
    this.onresult?.({ resultIndex, results: list as never });
  }
}

beforeEach(() => {
  MockRecognition.instances = [];
  vi.useFakeTimers();
  vi.stubGlobal('webkitSpeechRecognition', MockRecognition);
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe('useSpeechRecognition', () => {
  it('assembles final and interim transcripts and averages confidence', () => {
    const { result } = renderHook(() => useSpeechRecognition('en-GB'));
    act(() => result.current.start());
    const rec = MockRecognition.instances[0]!;
    expect(rec.lang).toBe('en-GB');
    expect(rec.continuous && rec.interimResults).toBe(true);
    act(() =>
      rec.emit([
        { transcript: 'I measured', isFinal: true, confidence: 0.8 },
        { transcript: ' recall at', isFinal: false },
      ]),
    );
    expect(result.current.finalTranscript).toBe('I measured');
    expect(result.current.interimTranscript).toBe(' recall at');
    act(() =>
      rec.emit(
        [
          { transcript: 'I measured', isFinal: true, confidence: 0.8 },
          { transcript: 'recall at five', isFinal: true, confidence: 1 },
        ],
        1,
      ),
    );
    expect(result.current.finalTranscript).toBe('I measured recall at five');
    act(() => result.current.stop());
    expect(result.current.listening).toBe(false);
    expect(result.current.confidence).toBeCloseTo(0.9);
  });

  it('auto-restarts on silence but caps restarts', () => {
    const { result } = renderHook(() => useSpeechRecognition());
    act(() => result.current.start());
    const rec = MockRecognition.instances[0]!;
    for (let i = 0; i < MAX_RESTARTS + 5; i++) {
      act(() => {
        rec.onend?.();
        vi.advanceTimersByTime(RESTART_DELAY_MS);
      });
    }
    expect(rec.starts).toBe(1 + MAX_RESTARTS);
    expect(result.current.listening).toBe(false);
  });

  it('maps permission errors to a friendly message and stops', () => {
    const { result } = renderHook(() => useSpeechRecognition());
    act(() => result.current.start());
    const rec = MockRecognition.instances[0]!;
    act(() => {
      rec.onerror?.({ error: 'not-allowed' });
      rec.onend?.();
    });
    expect(result.current.error).toMatch(/permission/i);
    expect(result.current.listening).toBe(false);
  });
});

describe('voice helpers', () => {
  it('chunks long text on sentence boundaries', () => {
    const text = `${'A'.repeat(150)}. ${'B'.repeat(120)}. Short one.`;
    const chunks = chunkText(text);
    expect(chunks.every((c) => c.length <= 200)).toBe(true);
    expect(chunks.join(' ')).toContain('Short one.');
  });

  it('ranks natural voices first and drops novelty voices', () => {
    const v = (name: string, lang = 'en-US') => ({ name, lang }) as SpeechSynthesisVoice;
    const ranked = rankVoices(
      [
        v('Albert'),
        v('Bad News'),
        v('Eddy (English (US))'),
        v('Samantha'),
        v('Google US English'),
        v('Ava (Premium)'),
        v('Daniel', 'en-GB'),
        v('Thomas', 'fr-FR'),
      ],
      'en-US',
    ).map((x) => x.name);
    expect(ranked[0]).toBe('Ava (Premium)');
    expect(ranked[1]).toBe('Google US English');
    expect(ranked).not.toContain('Albert');
    expect(ranked).not.toContain('Bad News');
    expect(ranked).not.toContain('Thomas');
    expect(ranked.at(-1)).toBe('Eddy (English (US))');
  });

  it('selects providers per the capability matrix', () => {
    const base = {
      browserStt: false,
      serverStt: false,
      mediaRecorder: true,
      browserTts: true,
      serverTts: false,
    };
    expect(selectProviders({ ...base, browserStt: true }).input).toBe('browser');
    expect(selectProviders({ ...base, serverStt: true }).input).toBe('openai');
    expect(selectProviders(base).input).toBe('none');
    expect(selectProviders({ ...base, browserTts: false, serverTts: true }).output).toBe('openai');
  });
});
