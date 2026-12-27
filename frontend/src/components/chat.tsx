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
    <div
      className={
        isInterviewer
          ? ''
          : `ml-6 border-l-2 border-brand-500 pl-5 sm:ml-12 ${item.pending ? 'opacity-60' : ''}`
      }
    >
      <div className="eyebrow mb-1.5 flex items-center gap-3">
        <span className={isInterviewer ? 'text-brand-600 dark:text-brand-100' : ''}>
          {isInterviewer ? 'Interviewer' : 'You'}
        </span>
        {item.isFollowUp && (
          <span className="text-stone-400 before:mr-3 before:content-['·']">follow-up</span>
        )}
        {item.pending && <span className="normal-case tracking-normal">sending…</span>}
        {isInterviewer && onReplay && (
          <button
            type="button"
            className="ml-auto normal-case tracking-normal text-stone-400 hover:text-stone-900 dark:hover:text-stone-100"
            onClick={() => onReplay(item.text)}
            aria-label="Replay this message aloud"
          >
            Replay 🔊
          </button>
        )}
      </div>
      <p
        className={`whitespace-pre-wrap ${
          isInterviewer
            ? `font-display leading-snug ${special ? 'text-lg text-stone-600 dark:text-stone-300' : 'text-xl sm:text-2xl'}`
            : 'text-[15px] leading-relaxed text-stone-700 dark:text-stone-300'
        }`}
      >
        {item.text}
      </p>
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
    <section aria-label="Interview transcript" aria-live="polite" className="flex flex-col gap-10">
      {items.map((item) => (
        <ChatMessage key={item.key} item={item} onReplay={onReplay} />
      ))}
      {typing && (
        <div className="-ml-3">
          <TypingIndicator />
        </div>
      )}
      <div ref={endRef} />
    </section>
  );
}
