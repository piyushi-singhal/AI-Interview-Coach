import { useEffect, useRef } from 'react';

import type { ChatItem } from '../hooks/useInterview';
import { TypingIndicator } from './ui';

export function ChatMessage({
  item,
  onReplay,
}: {
  item: ChatItem;
  onReplay?: (text: string) => void;
}) {
  const isInterviewer = item.role === 'interviewer';
  const special = item.messageType === 'opening' || item.messageType === 'closing';
  return (
    <div className={`flex ${isInterviewer ? 'justify-start' : 'justify-end'}`}>
      <div
        className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed sm:max-w-[75%] ${
          isInterviewer
            ? special
              ? 'border border-brand-100 bg-brand-50 text-slate-900 dark:border-brand-700/40 dark:bg-brand-700/10 dark:text-slate-100'
              : 'bg-white text-slate-900 shadow-sm ring-1 ring-slate-200 dark:bg-slate-900 dark:text-slate-100 dark:ring-slate-800'
            : `bg-brand-600 text-white ${item.pending ? 'opacity-70' : ''}`
        }`}
      >
        <div className="mb-0.5 flex items-center gap-2 text-xs font-medium opacity-70">
          <span>{isInterviewer ? 'Interviewer' : 'You'}</span>
          {item.isFollowUp && <span className="chip px-1.5 py-0 text-[10px]">follow-up</span>}
          {item.pending && <span>sending…</span>}
          {isInterviewer && onReplay && (
            <button
              type="button"
              className="ml-auto text-xs underline-offset-2 hover:underline"
              onClick={() => onReplay(item.text)}
              aria-label="Replay this message aloud"
            >
              Replay 🔊
            </button>
          )}
        </div>
        <p className="whitespace-pre-wrap">{item.text}</p>
      </div>
    </div>
  );
}

export function ChatTranscript({
  items,
  typing,
  onReplay,
}: {
  items: ChatItem[];
  typing: boolean;
  onReplay?: (text: string) => void;
}) {
  const endRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    endRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'end' });
  }, [items.length, typing]);
  return (
    <section aria-label="Interview transcript" aria-live="polite" className="flex flex-col gap-3">
      {items.map((item) => (
        <ChatMessage key={item.key} item={item} onReplay={onReplay} />
      ))}
      {typing && (
        <div className="flex justify-start">
          <div className="rounded-2xl bg-white ring-1 ring-slate-200 dark:bg-slate-900 dark:ring-slate-800">
            <TypingIndicator />
          </div>
        </div>
      )}
      <div ref={endRef} />
    </section>
  );
}
