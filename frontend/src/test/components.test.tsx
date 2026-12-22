import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AnswerComposer } from '../components/AnswerComposer';
import { ProtectedRoute } from '../components/Layout';
import { mockFetch, renderAt } from './utils';

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

function Harness({ onSend, max = 20 }: { onSend: () => void; max?: number }) {
  const [v, setV] = useState('');
  return <AnswerComposer value={v} onChange={setV} onSend={onSend} maxChars={max} />;
}

describe('AnswerComposer', () => {
  it('disables send when empty, enforces the limit and shows a counter', async () => {
    const onSend = vi.fn();
    render(<Harness onSend={onSend} />);
    const send = screen.getByRole('button', { name: /send/i });
    expect(send).toBeDisabled();
    const box = screen.getByLabelText(/your answer/i);
    expect(box).toHaveAttribute('maxLength', '20');
    await userEvent.type(box, 'hello');
    expect(screen.getByText('5/20')).toBeInTheDocument();
    expect(send).toBeEnabled();
  });

  it('sends on Ctrl/Cmd+Enter but not on plain Enter', async () => {
    const onSend = vi.fn();
    render(<Harness onSend={onSend} />);
    const box = screen.getByLabelText(/your answer/i);
    await userEvent.type(box, 'answer');
    fireEvent.keyDown(box, { key: 'Enter' });
    expect(onSend).not.toHaveBeenCalled();
    fireEvent.keyDown(box, { key: 'Enter', ctrlKey: true });
    fireEvent.keyDown(box, { key: 'Enter', metaKey: true });
    expect(onSend).toHaveBeenCalledTimes(2);
  });
});

describe('route guard', () => {
  it('redirects to /login when unauthenticated', async () => {
    mockFetch({});
    renderAt('/secret', [
      { path: '/login', element: <p>login page</p> },
      { path: '/', element: <ProtectedRoute /> },
      { path: '/secret', element: <ProtectedRoute /> },
    ]);
    await waitFor(() => expect(screen.getByText('login page')).toBeInTheDocument());
  });
});
