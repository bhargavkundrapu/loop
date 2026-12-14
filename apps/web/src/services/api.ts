import type {
  EnglishToIslResponse,
  GlossToEnglishResponse,
  HistoryItem,
  MotionClip,
  PracticeEvaluateResponse,
  VocabularyItem,
} from '../types/loop';

const defaultApiUrl =
  typeof window !== 'undefined' && import.meta.env.PROD
    ? window.location.origin
    : 'http://127.0.0.1:8000';

const defaultWsUrl =
  typeof window !== 'undefined' && import.meta.env.PROD
    ? `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}`
    : 'ws://127.0.0.1:8000';

export const API_URL = import.meta.env.VITE_API_URL || defaultApiUrl;
export const WS_URL = import.meta.env.VITE_WS_URL || defaultWsUrl;

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${API_URL}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  });
  if (!resp.ok) {
    const text = await resp.text();
    throw new Error(text || `HTTP ${resp.status}`);
  }
  return resp.json() as Promise<T>;
}

export const api = {
  health: () => fetchJson<{ status: string; modelLoaded: boolean; cloudAiEnabled: boolean }>('/api/health'),
  modelStatus: () => fetchJson<{ loaded: boolean; n_classes: number; load_time_ms: number; model_version: string | null; error: string | null }>('/api/model/status'),
  dictionary: (category?: string, q?: string) => {
    const params = new URLSearchParams();
    if (category && category !== 'all') params.set('category', category);
    if (q) params.set('q', q);
    const qs = params.toString();
    return fetchJson<{ total: number; recognitionSupportedCount: number; avatarSupportedCount: number; items: VocabularyItem[] }>(
      `/api/dictionary${qs ? `?${qs}` : ''}`
    );
  },
  glossToEnglish: (glosses: string[], requestId: number, useCloudAi: boolean) =>
    fetchJson<GlossToEnglishResponse>('/api/translate/gloss-to-english', {
      method: 'POST',
      body: JSON.stringify({ glosses, request_id: requestId, use_cloud_ai: useCloudAi }),
    }),
  englishToIsl: (text: string, useCloudAi: boolean) =>
    fetchJson<EnglishToIslResponse>('/api/translate/english-to-isl', {
      method: 'POST',
      body: JSON.stringify({ text, use_cloud_ai: useCloudAi }),
    }),
  disambiguateSign: (
    candidates: Array<{ gloss: string; score: number }>,
    geometrySummary: Record<string, unknown>,
    useCloudAi: boolean
  ) =>
    fetchJson<{ gloss: string | null; confident: boolean; reason: string; source: string }>(
      '/api/translate/disambiguate-sign',
      {
        method: 'POST',
        body: JSON.stringify({ candidates, geometrySummary, use_cloud_ai: useCloudAi }),
      }
    ),
  getMotion: (gloss: string) => fetchJson<MotionClip>(`/api/motions/${encodeURIComponent(gloss)}`),
  practiceEvaluate: (signId: string, sequence: number[][]) =>
    fetchJson<PracticeEvaluateResponse>('/api/practice/evaluate', {
      method: 'POST',
      body: JSON.stringify({ signId, sequence }),
    }),
  practiceProgress: () =>
    fetchJson<{ items: Array<{ sign_id: string; gloss: string; attempts: number; best_score: number; last_practiced: string }> }>('/api/practice/progress'),
  listHistory: () => fetchJson<{ items: HistoryItem[] }>('/api/history'),
  saveHistory: (glosses: string[], englishSentence: string, direction = 'isl_to_english') =>
    fetchJson<HistoryItem>('/api/history', {
      method: 'POST',
      body: JSON.stringify({ glosses, englishSentence, direction, consentGiven: true }),
    }),
  deleteHistory: (id: string) => fetchJson<{ deleted: boolean }>(`/api/history/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  clearHistory: () => fetchJson<{ deletedCount: number }>('/api/history', { method: 'DELETE' }),
};
