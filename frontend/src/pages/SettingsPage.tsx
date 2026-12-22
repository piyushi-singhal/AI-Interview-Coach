import { useState } from 'react';

import { ConfirmDialog, ErrorBanner } from '../components/ui';
import { useSpeechSynthesis } from '../hooks/useSpeechSynthesis';
import { useVoiceCapabilities } from '../hooks/useVoiceCapabilities';
import { api } from '../services/api';
import { useAuth } from '../services/auth';

export function SettingsPage() {
  const { user, logout } = useAuth();
  const caps = useVoiceCapabilities();
  const tts = useSpeechSynthesis();
  const [confirm, setConfirm] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const deleteAccount = async () => {
    setConfirm(false);
    try {
      await api.deleteAccount();
      logout();
    } catch (e) {
      setError(e);
    }
  };

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <h1 className="text-2xl font-semibold">Settings</h1>
      <section className="card space-y-1 text-sm">
        <h2 className="mb-2 font-semibold">Account</h2>
        <p>{user?.name}</p>
        <p className="text-slate-500">{user?.email}</p>
      </section>
      <section className="card space-y-3 text-sm">
        <h2 className="font-semibold">Voice</h2>
        <p>
          Speech input:{' '}
          {caps.input === 'browser'
            ? 'Browser Web Speech API'
            : caps.input === 'openai'
              ? `Server transcription (OpenAI${caps.sttModel ? `, ${caps.sttModel}` : ''})`
              : 'not available in this browser'}
        </p>
        <p>
          Speech output:{' '}
          {caps.output === 'browser'
            ? 'Browser speech synthesis'
            : caps.output === 'openai'
              ? 'Server text-to-speech'
              : 'not available'}
        </p>
        {tts.supported && tts.voices.length > 0 && (
          <div>
            <label htmlFor="voice" className="label">
              Read-aloud voice
            </label>
            <select
              id="voice"
              className="input"
              value={tts.voiceName ?? ''}
              onChange={(e) => tts.setVoiceName(e.target.value)}
            >
              <option value="">Automatic</option>
              {tts.voices.map((v) => (
                <option key={v.name} value={v.name}>
                  {v.name} ({v.lang})
                </option>
              ))}
            </select>
            <button
              type="button"
              className="btn-secondary mt-2"
              onClick={() => tts.speak('This is how questions will sound.')}
            >
              Test voice
            </button>
          </div>
        )}
      </section>
      <section className="card space-y-2 text-sm">
        <h2 className="font-semibold">Your data</h2>
        <p className="text-slate-600 dark:text-slate-300">
          We store your interview transcripts (text only), evaluations and reports. Audio is never
          stored. Deleting your account permanently removes everything you own.
        </p>
        <ErrorBanner error={error} />
        <button type="button" className="btn-danger" onClick={() => setConfirm(true)}>
          Delete my account
        </button>
      </section>
      <ConfirmDialog
        open={confirm}
        title="Delete your account?"
        danger
        confirmLabel="Delete everything"
        onCancel={() => setConfirm(false)}
        onConfirm={() => void deleteAccount()}
      >
        All sessions, transcripts, evaluations and reports will be permanently deleted. This cannot
        be undone.
      </ConfirmDialog>
    </div>
  );
}
