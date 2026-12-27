import type { VoiceInputProvider } from '../hooks/useVoiceCapabilities';
import { RecordingIndicator } from './ui';

export const PRIVACY_NOTE =
  "Browser speech recognition may send audio to your browser vendor's speech service. Server transcription (if enabled) sends audio to the configured provider and is not stored by this app.";

interface Props {
  provider: VoiceInputProvider;
  recording: boolean;
  transcribing: boolean;
  elapsedMs: number;
  maxMs: number;
  interim: string;
  error: string | null;
  disabled: boolean;
  onStart: () => void;
  onStop: () => void;
}

export function VoiceControls({
  provider,
  recording,
  transcribing,
  elapsedMs,
  maxMs,
  interim,
  error,
  disabled,
  onStart,
  onStop,
}: Props) {
  return (
    <div className="mb-3 space-y-2">
      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          aria-pressed={recording}
          disabled={disabled || transcribing || provider === 'none'}
          onClick={recording ? onStop : onStart}
          className={recording ? 'btn-danger' : 'btn-secondary px-0'}
        >
          {recording ? '■ Stop' : '🎤 Start speaking'}
        </button>
        {recording && <RecordingIndicator elapsedMs={elapsedMs} maxMs={maxMs} />}
        {transcribing && <span className="muted">Transcribing…</span>}
        {interim && (
          <span className="muted italic" aria-live="polite">
            Live: “{interim}”
          </span>
        )}
      </div>
      {error && (
        <p role="alert" className="text-sm text-rose-600">
          {error}
        </p>
      )}
      <p className="text-xs text-stone-500">{PRIVACY_NOTE}</p>
    </div>
  );
}
