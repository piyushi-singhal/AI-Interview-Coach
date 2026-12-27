import { useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';

import { AnswerComposer } from '../components/AnswerComposer';
import { ChatTranscript } from '../components/chat';
import {
  ConfirmDialog,
  ErrorBanner,
  ProgressBar,
  Skeleton,
  SpeakingIndicator,
  Spinner,
} from '../components/ui';
import { VoiceControls } from '../components/VoiceControls';
import { useInterview } from '../hooks/useInterview';
import { useMediaRecorder, MAX_SERVER_RECORDING_MS } from '../hooks/useMediaRecorder';
import { usePublicConfig } from '../hooks/usePublicConfig';
import { MAX_RECORDING_MS, useSpeechRecognition } from '../hooks/useSpeechRecognition';
import { useSpeechSynthesis } from '../hooks/useSpeechSynthesis';
import { useVoiceCapabilities } from '../hooks/useVoiceCapabilities';
import { ApiError, api } from '../services/api';
import type { SttProvider } from '../types';

const draftKey = (turnId: string) => `aic.draft.${turnId}`;

function readDraft(turnId: string | undefined): string {
  if (!turnId) return '';
  try {
    return sessionStorage.getItem(draftKey(turnId)) ?? '';
  } catch {
    return '';
  }
}

function Elapsed({ since }: { since: string | null }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);
  if (!since) return null;
  const s = Math.max(0, Math.floor((now - new Date(since).getTime()) / 1000));
  return (
    <span className="text-xs tabular-nums text-stone-500" aria-label="Elapsed interview time">
      ⏱ {Math.floor(s / 60)}:{String(s % 60).padStart(2, '0')}
    </span>
  );
}

export function InterviewPage() {
  const { sessionId = '' } = useParams();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const { data: config } = usePublicConfig();
  const maxChars = config?.max_answer_chars ?? 4000;
  const iv = useInterview(sessionId);
  const session = iv.session.data;
  const open = iv.openTurn;
  const caps = useVoiceCapabilities();

  const [draft, setDraft] = useState('');
  const [voiceOn, setVoiceOn] = useState(false);
  const [readAloud, setReadAloud] = useState(false);
  const [muted, setMuted] = useState(false);
  const [confirmEnd, setConfirmEnd] = useState(false);
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState<unknown>(null);
  const [voiceMeta, setVoiceMeta] = useState<{
    provider: SttProvider;
    confidence: number | null;
    durationMs: number;
  } | null>(null);
  const [transcribing, setTranscribing] = useState(false);
  const [sttError, setSttError] = useState<string | null>(null);
  const [preparingReport, setPreparingReport] = useState(false);
  const initialised = useRef(false);
  const spokenFor = useRef<string | null>(null);
  const voiceStartedAt = useRef<number | null>(null);

  const stt = useSpeechRecognition('en-US');
  const recorder = useMediaRecorder(config?.max_audio_bytes ?? 10 * 1024 * 1024);
  const tts = useSpeechSynthesis('en-US');
  const recording = stt.listening || recorder.recording;

  useEffect(() => {
    if (session && !initialised.current) {
      initialised.current = true;
      setVoiceOn(session.config.voice_enabled && caps.input !== 'none');
      setReadAloud(session.config.tts_enabled);
    }
  }, [session, caps.input]);

  // Restore / persist the draft per open turn (sessionStorage, Spec §16.6).
  const openTurnId = open?.turn_id;
  useEffect(() => {
    setDraft(readDraft(openTurnId));
  }, [openTurnId]);
  useEffect(() => {
    if (!openTurnId) return;
    try {
      if (draft) sessionStorage.setItem(draftKey(openTurnId), draft);
      else sessionStorage.removeItem(draftKey(openTurnId));
    } catch {
      // ignore
    }
  }, [draft, openTurnId]);

  // Speak each new interviewer message once when read-aloud is on.
  const latestInterviewer = [...iv.chat].reverse().find((c) => c.role === 'interviewer');
  useEffect(() => {
    if (!latestInterviewer || !readAloud || muted || recording) return;
    if (spokenFor.current === latestInterviewer.key) return;
    spokenFor.current = latestInterviewer.key;
    tts.speak(latestInterviewer.text);
  }, [latestInterviewer, readAloud, muted, recording, tts]);

  // Never talk over the candidate.
  useEffect(() => {
    if (recording) tts.cancel();
  }, [recording, tts]);

  // Browser STT: final transcript flows into the editable review box.
  useEffect(() => {
    if (stt.finalTranscript) setDraft(stt.finalTranscript);
  }, [stt.finalTranscript]);

  useEffect(() => {
    if (!recording) return;
    const onBeforeUnload = (e: BeforeUnloadEvent) => {
      e.preventDefault();
    };
    window.addEventListener('beforeunload', onBeforeUnload);
    return () => window.removeEventListener('beforeunload', onBeforeUnload);
  }, [recording]);

  // On completion: generate the report, then go to it. The timer lives in a ref so the
  // re-render caused by setPreparingReport cannot cancel it; only unmounting does.
  const status = session?.status;
  const reportTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => {
    if (status !== 'completed' || reportTimer.current) return;
    setPreparingReport(true);
    reportTimer.current = setTimeout(() => {
      api
        .createReport(sessionId)
        .catch(() => undefined)
        .finally(() => navigate(`/report/${sessionId}`, { replace: true }));
    }, 2500);
  }, [status, sessionId, navigate]);
  useEffect(
    () => () => {
      if (reportTimer.current) clearTimeout(reportTimer.current);
      reportTimer.current = null;
    },
    [],
  );

  const startVoice = useCallback(async () => {
    setSttError(null);
    voiceStartedAt.current = Date.now();
    if (caps.input === 'browser') stt.start();
    else if (caps.input === 'openai') await recorder.start();
  }, [caps.input, stt, recorder]);

  const stopVoice = useCallback(async () => {
    const duration = Date.now() - (voiceStartedAt.current ?? Date.now());
    if (caps.input === 'browser') {
      stt.stop();
      setVoiceMeta({ provider: 'browser', confidence: stt.confidence, durationMs: duration });
      return;
    }
    const result = await recorder.stop();
    if (!result) return;
    setTranscribing(true);
    try {
      const out = await api.transcribe(sessionId, result.blob, result.durationMs, 'en-US');
      setDraft((d) => (d ? `${d} ${out.text}` : out.text));
      setVoiceMeta({
        provider: 'openai',
        confidence: out.confidence,
        durationMs: result.durationMs,
      });
    } catch (e) {
      setSttError(
        e instanceof Error ? e.message : 'Transcription failed. Please type your answer.',
      );
    } finally {
      setTranscribing(false);
    }
  }, [caps.input, stt, recorder, sessionId]);

  const send = useCallback(() => {
    if (!open || !draft.trim()) return;
    const usedVoice = voiceMeta !== null;
    iv.submitAnswer({
      turn_id: open.turn_id,
      candidate_text: draft,
      input_mode: usedVoice ? 'voice' : 'text',
      stt_provider: usedVoice ? voiceMeta.provider : null,
      transcript_confidence: usedVoice ? voiceMeta.confidence : null,
      answer_duration_ms: usedVoice ? Math.round(voiceMeta.durationMs) : null,
    });
    try {
      sessionStorage.removeItem(draftKey(open.turn_id));
    } catch {
      // ignore
    }
    setDraft('');
    setVoiceMeta(null);
  }, [open, draft, voiceMeta, iv]);

  const startInterview = async () => {
    setStarting(true);
    setStartError(null);
    try {
      await api.start(sessionId);
      await qc.invalidateQueries({ queryKey: ['session', sessionId] });
      await qc.invalidateQueries({ queryKey: ['turns', sessionId] });
    } catch (e) {
      setStartError(e);
    } finally {
      setStarting(false);
    }
  };

  if (iv.session.isLoading) {
    return (
      <div className="space-y-3">
        <Skeleton className="h-10 w-full" />
        <Skeleton className="h-24 w-2/3" />
        <Skeleton className="h-24 w-1/2" />
      </div>
    );
  }
  if (iv.session.error || !session)
    return <ErrorBanner error={iv.session.error} onRetry={() => void iv.session.refetch()} />;

  const questionNumber = open?.question_number ?? session.state.question_index;
  const total = session.state.total_questions;
  const interactive = session.status === 'in_progress' && !!open;
  const retryMessage = iv.lastError
    ? iv.lastError.status === 502 || iv.lastError.status === 0
      ? "Couldn't reach the AI service — your answer is saved. Retry to continue."
      : iv.lastError.message
    : null;

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-10">
      <div className="surface sticky top-16 z-20 -mx-4 -mt-8 space-y-3 px-4 pb-4 pt-6 sm:-mt-12 sm:pt-8">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="min-w-0">
            <h1 className="truncate text-2xl sm:text-3xl">{session.role}</h1>
            <p className="mt-1 text-xs capitalize text-stone-500">
              {session.experience_level} · {session.interview_type} · {session.difficulty}
            </p>
          </div>
          <div className="flex items-center gap-3">
            <Elapsed since={session.started_at} />
            {total > 0 && (
              <ProgressBar
                current={questionNumber}
                total={total}
                label={`Question ${questionNumber} of ${total}`}
              />
            )}
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-stone-600 dark:text-stone-300">
          <label className="flex items-center gap-1.5" title={caps.reason ?? undefined}>
            <input
              type="checkbox"
              className="h-4 w-4 accent-brand-600"
              checked={voiceOn}
              disabled={caps.input === 'none'}
              onChange={(e) => setVoiceOn(e.target.checked)}
            />
            Voice
          </label>
          <label className="flex items-center gap-1.5">
            <input
              type="checkbox"
              className="h-4 w-4 accent-brand-600"
              checked={readAloud}
              disabled={!tts.supported}
              onChange={(e) => setReadAloud(e.target.checked)}
            />
            Read aloud
          </label>
          <button
            type="button"
            className="btn-ghost px-0 py-0"
            aria-pressed={muted}
            onClick={() => {
              setMuted((m) => !m);
              tts.cancel();
            }}
          >
            {muted ? 'Unmute' : 'Mute'}
          </button>
          {tts.speaking && <SpeakingIndicator />}
          {tts.blocked && (
            <button
              type="button"
              className="btn-secondary py-0"
              onClick={() => latestInterviewer && tts.speak(latestInterviewer.text)}
            >
              Tap to enable voice
            </button>
          )}
          {caps.input === 'none' && voiceOn === false && (
            <span className="text-xs text-stone-500">{caps.reason}</span>
          )}
          {session.status === 'in_progress' && (
            <button
              type="button"
              className="btn-secondary ml-auto py-0"
              onClick={() => setConfirmEnd(true)}
            >
              End interview
            </button>
          )}
        </div>
      </div>

      {session.status === 'ready' && (
        <div className="flex flex-wrap items-center justify-between gap-4 py-6">
          <p className="font-display text-2xl">Your interview plan is ready.</p>
          <button
            type="button"
            className="btn-primary"
            onClick={() => void startInterview()}
            disabled={starting}
          >
            {starting ? 'Starting…' : 'Start interview'}
          </button>
          {startError ? <ErrorBanner error={startError} /> : null}
        </div>
      )}

      <ChatTranscript
        items={iv.chat}
        typing={iv.phase === 'submitting'}
        onReplay={tts.supported ? (t) => tts.speak(t) : undefined}
      />

      {preparingReport && (
        <div className="flex items-center gap-3" role="status">
          <Spinner label="Preparing your report" />
          <span className="text-sm">Preparing your report…</span>
        </div>
      )}

      {interactive && (
        <div className="surface no-print sticky bottom-0 -mx-4 px-4 pb-5 pt-3">
          {iv.phase === 'awaiting_retry' && retryMessage && (
            <div className="mb-3">
              <ErrorBanner
                error={
                  new ApiError(
                    iv.lastError?.status ?? 0,
                    iv.lastError?.code ?? 'error',
                    retryMessage,
                    {},
                    iv.lastError?.requestId ?? null,
                  )
                }
                onRetry={iv.retry}
              />
            </div>
          )}
          {voiceOn && (
            <VoiceControls
              provider={caps.input}
              recording={recording}
              transcribing={transcribing}
              elapsedMs={stt.listening ? stt.elapsedMs : recorder.elapsedMs}
              maxMs={caps.input === 'browser' ? MAX_RECORDING_MS : MAX_SERVER_RECORDING_MS}
              interim={stt.interimTranscript}
              error={stt.error ?? recorder.error ?? sttError}
              disabled={iv.phase === 'submitting'}
              onStart={() => void startVoice()}
              onStop={() => void stopVoice()}
            />
          )}
          <AnswerComposer
            value={draft}
            onChange={setDraft}
            onSend={send}
            disabled={iv.phase === 'submitting' || iv.phase === 'awaiting_retry' || recording}
            maxChars={maxChars}
            placeholder={
              voiceOn ? 'Speak, then review your transcript here before sending…' : undefined
            }
          />
        </div>
      )}

      <ConfirmDialog
        open={confirmEnd}
        title="End the interview now?"
        confirmLabel="End interview"
        onCancel={() => setConfirmEnd(false)}
        onConfirm={() => {
          setConfirmEnd(false);
          iv.endInterview.mutate(undefined, {
            onSuccess: (s) => {
              if (s.status === 'abandoned') navigate('/', { replace: true });
            },
          });
        }}
      >
        Your report will cover the questions you've answered so far. If you haven't answered any,
        the session is cancelled.
      </ConfirmDialog>
      {iv.endInterview.error ? <ErrorBanner error={iv.endInterview.error} /> : null}
    </div>
  );
}
