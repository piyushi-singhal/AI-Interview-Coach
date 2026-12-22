// Interview state machine (Spec §16.5): loads session + transcript, submits answers with
// resumable retry semantics (the same turn_id is re-sent; the server is idempotent).
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback, useMemo, useState } from 'react';

import { ApiError, api } from '../services/api';
import type { OpenTurn, TurnOut, TurnSubmit } from '../types';

export type InterviewPhase = 'idle' | 'submitting' | 'awaiting_retry' | 'completed';

export interface ChatItem {
  key: string;
  role: 'interviewer' | 'candidate';
  text: string;
  messageType?: OpenTurn['message_type'];
  isFollowUp?: boolean;
  pending?: boolean;
}

export function transcriptToChat(turns: TurnOut[]): ChatItem[] {
  const items: ChatItem[] = [];
  for (const t of turns) {
    items.push({
      key: `${t.turn_id}-q`,
      role: 'interviewer',
      text: t.interviewer_text,
      messageType: t.message_type,
      isFollowUp: t.is_follow_up,
    });
    if (t.candidate_text !== null) {
      items.push({ key: `${t.turn_id}-a`, role: 'candidate', text: t.candidate_text });
    }
  }
  return items;
}

export function useInterview(sessionId: string) {
  const qc = useQueryClient();
  const session = useQuery({
    queryKey: ['session', sessionId],
    queryFn: () => api.getSession(sessionId),
  });
  const turns = useQuery({ queryKey: ['turns', sessionId], queryFn: () => api.turns(sessionId) });
  const [pendingAnswer, setPendingAnswer] = useState<TurnSubmit | null>(null);
  const [lastError, setLastError] = useState<ApiError | null>(null);
  const [lastMessage, setLastMessage] = useState<OpenTurn | null>(null);

  const submit = useMutation({
    mutationFn: (body: TurnSubmit) => api.submitTurn(sessionId, body),
    onSuccess: async (data) => {
      setPendingAnswer(null);
      setLastError(null);
      setLastMessage(data.next);
      await Promise.all([
        qc.invalidateQueries({ queryKey: ['turns', sessionId] }),
        qc.invalidateQueries({ queryKey: ['session', sessionId] }),
      ]);
    },
    onError: (err) => {
      setLastError(err instanceof ApiError ? err : new ApiError(0, 'unknown', String(err)));
    },
  });

  const submitAnswer = useCallback(
    (body: TurnSubmit) => {
      setPendingAnswer(body);
      setLastError(null);
      submit.mutate(body);
    },
    [submit],
  );

  const retry = useCallback(() => {
    if (pendingAnswer) submit.mutate(pendingAnswer);
  }, [pendingAnswer, submit]);

  const endInterview = useMutation({
    mutationFn: async () => {
      const answered = (turns.data?.items ?? []).some((t) => t.candidate_text !== null);
      return api.setStatus(sessionId, answered ? 'completed' : 'abandoned');
    },
    onSuccess: async () => {
      await Promise.all([
        qc.invalidateQueries({ queryKey: ['turns', sessionId] }),
        qc.invalidateQueries({ queryKey: ['session', sessionId] }),
      ]);
    },
  });

  const chat = useMemo(() => {
    const items = transcriptToChat(turns.data?.items ?? []);
    if (pendingAnswer && !items.some((i) => i.key === `${pendingAnswer.turn_id}-a`)) {
      items.push({
        key: 'pending',
        role: 'candidate',
        text: pendingAnswer.candidate_text,
        pending: true,
      });
    }
    return items;
  }, [turns.data, pendingAnswer]);

  const status = session.data?.status;
  const phase: InterviewPhase =
    status === 'completed' || status === 'abandoned'
      ? 'completed'
      : submit.isPending
        ? 'submitting'
        : lastError && pendingAnswer
          ? 'awaiting_retry'
          : 'idle';

  return {
    session,
    turns,
    chat,
    phase,
    openTurn: session.data?.open_turn ?? null,
    lastMessage,
    lastError,
    submitAnswer,
    retry,
    endInterview,
  };
}
