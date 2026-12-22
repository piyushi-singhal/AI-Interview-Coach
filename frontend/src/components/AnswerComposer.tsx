import { useEffect, useRef } from 'react';
import type { KeyboardEvent } from 'react';

interface Props {
  value: string;
  onChange: (v: string) => void;
  onSend: () => void;
  disabled?: boolean;
  maxChars: number;
  placeholder?: string;
}

const MAX_ROWS = 8;

export function AnswerComposer({
  value,
  onChange,
  onSend,
  disabled,
  maxChars,
  placeholder,
}: Props) {
  const ref = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = 'auto';
    const lineHeight = parseInt(getComputedStyle(el).lineHeight || '20', 10) || 20;
    el.style.height = `${Math.min(el.scrollHeight, lineHeight * MAX_ROWS + 16)}px`;
  }, [value]);

  const canSend = !disabled && value.trim().length > 0 && value.length <= maxChars;

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      if (canSend) onSend();
    }
  };

  return (
    <div className="flex items-end gap-2">
      <div className="flex-1">
        <label htmlFor="answer" className="sr-only">
          Your answer
        </label>
        <textarea
          id="answer"
          ref={ref}
          rows={2}
          value={value}
          maxLength={maxChars}
          disabled={disabled}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder={placeholder ?? 'Type or review your answer… (Ctrl/Cmd + Enter to send)'}
          className="input resize-none leading-5"
        />
        <div className="mt-1 text-right text-xs tabular-nums text-slate-500" aria-live="polite">
          {value.length}/{maxChars}
        </div>
      </div>
      <button type="button" className="btn-primary mb-6" onClick={onSend} disabled={!canSend}>
        Send ➤
      </button>
    </div>
  );
}
