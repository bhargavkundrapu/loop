import { describe, expect, it, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { useLoopStore } from '../stores/useLoopStore';
import { HistoryPage } from '../pages/HistoryPage';

describe('LOOP Store & Stabilization UI state', () => {
  beforeEach(() => {
    useLoopStore.getState().clearTranscript();
  });

  it('prevents duplicate transcript entries when holding a confirmed sign', () => {
    const store = useLoopStore.getState();
    store.setRecognitionUpdate({
      state: 'CONFIRMED',
      gloss: 'hello',
      score: 0.91,
      isNewConfirmation: true,
    });
    store.setRecognitionUpdate({
      state: 'CONFIRMED',
      gloss: 'hello',
      score: 0.92,
      isNewConfirmation: false,
    });
    expect(useLoopStore.getState().confirmedGlosses).toEqual(['hello']);
  });

  it('supports undo and individual gloss removal', () => {
    const store = useLoopStore.getState();
    store.setRecognitionUpdate({ state: 'CONFIRMED', gloss: 'hello', score: 0.9, isNewConfirmation: true });
    store.setRecognitionUpdate({ state: 'CONFIRMED', gloss: 'thankyou', score: 0.89, isNewConfirmation: true });
    expect(useLoopStore.getState().confirmedGlosses).toEqual(['hello', 'thankyou']);

    useLoopStore.getState().undoLastGloss();
    expect(useLoopStore.getState().confirmedGlosses).toEqual(['hello']);

    useLoopStore.getState().removeGlossAt(0);
    expect(useLoopStore.getState().confirmedGlosses).toEqual([]);
  });

  it('renders HistoryPage empty state cleanly', () => {
    render(
      <MemoryRouter>
        <HistoryPage />
      </MemoryRouter>
    );
    expect(screen.getByText(/Local Conversation History/i)).toBeInTheDocument();
  });
});
