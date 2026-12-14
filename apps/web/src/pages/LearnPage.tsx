import { useCallback, useEffect, useRef, useState } from 'react';
import { BookOpen, CheckCircle2, Search, Sparkles } from 'lucide-react';
import { api } from '../services/api';
import type { PracticeEvaluateResponse, VocabularyItem } from '../types/loop';
import { SignAvatarViewer } from '../features/avatar/SignAvatarViewer';
import { LiveCameraRecognizer } from '../features/recognition/LiveCameraRecognizer';

const CATEGORIES = [
  'all',
  'greetings',
  'daily_life',
  'family',
  'feelings',
  'travel',
  'education',
  'common_actions',
  'emergency',
];

export function LearnPage() {
  const [items, setItems] = useState<VocabularyItem[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [avatarCount, setAvatarCount] = useState(0);
  const [loadingList, setLoadingList] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('all');
  const [selected, setSelected] = useState<VocabularyItem | null>(null);
  const [practicing, setPracticing] = useState(false);
  const [evaluating, setEvaluating] = useState(false);
  const [feedback, setFeedback] = useState<PracticeEvaluateResponse | null>(null);
  const [progress, setProgress] = useState<Array<{ sign_id: string; gloss: string; attempts: number; best_score: number }>>([]);
  const [only3dReady, setOnly3dReady] = useState(false);

  const capturedFramesRef = useRef<number[][]>([]);

  const fetchDictionary = useCallback(() => {
    setLoadingList(true);
    setLoadError(null);
    api
      .dictionary(category, search)
      .then((res) => {
        setTotalCount(res.total);
        setAvatarCount(res.avatarSupportedCount);
        const sorted = [...res.items].sort(
          (a, b) => Number(b.avatarSupported) - Number(a.avatarSupported)
        );
        const filtered = only3dReady ? sorted.filter((i) => i.avatarSupported) : sorted;
        setItems(filtered);
        if (filtered.length > 0 && (!selected || !filtered.some((i) => i.id === selected.id))) {
          setSelected(filtered[0]);
        }
      })
      .catch((err) => {
        setLoadError(err instanceof Error ? err.message : 'Unable to load dictionary from backend');
        setItems([]);
      })
      .finally(() => setLoadingList(false));
  }, [category, search, only3dReady]);

  useEffect(() => {
    fetchDictionary();
  }, [fetchDictionary]);

  useEffect(() => {
    api.practiceProgress().then((res) => setProgress(res.items)).catch(() => {});
  }, [feedback]);

  const handleFrameFeatures = useCallback((features: Float32Array) => {
    if (!practicing) return;
    if (capturedFramesRef.current.length < 60) {
      capturedFramesRef.current.push(Array.from(features, (v) => (Number.isNaN(v) ? 0 : v)));
    }
  }, [practicing]);

  const handleEvaluatePractice = async () => {
    if (!selected || capturedFramesRef.current.length === 0) return;
    setEvaluating(true);
    try {
      const res = await api.practiceEvaluate(selected.id, capturedFramesRef.current);
      setFeedback(res);
    } catch {
      setFeedback(null);
    } finally {
      setEvaluating(false);
      setPracticing(false);
      capturedFramesRef.current = [];
    }
  };

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      {/* Dictionary list */}
      <div className="space-y-4 lg:col-span-5">
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-3 flex items-center gap-2">
            <BookOpen className="h-5 w-5 text-blue-600" />
            <h1 className="text-base font-bold text-slate-900 dark:text-white">ISL Learning Studio</h1>
          </div>

          <div className="relative mb-3">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search verified ISL signs..."
              className="w-full rounded-xl border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
            />
          </div>

          <div className="mb-3 flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              onClick={() => setOnly3dReady(false)}
              className={`rounded-lg px-2.5 py-1 text-xs font-semibold ${
                !only3dReady
                  ? 'bg-teal-600 text-white'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300'
              }`}
            >
              All Signs ({totalCount})
            </button>
            <button
              type="button"
              onClick={() => setOnly3dReady(true)}
              className={`rounded-lg px-2.5 py-1 text-xs font-semibold ${
                only3dReady
                  ? 'bg-teal-600 text-white'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300'
              }`}
            >
              3D Ready ({avatarCount})
            </button>
            {CATEGORIES.map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setCategory(cat)}
                className={`rounded-lg px-2.5 py-1 text-xs font-medium capitalize ${
                  category === cat
                    ? 'bg-blue-600 text-white'
                    : 'bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300'
                }`}
              >
                {cat.replace('_', ' ')}
              </button>
            ))}
          </div>

          <div className="max-h-[260px] space-y-2 overflow-y-auto pr-1 lg:max-h-[460px]">
            {loadingList ? (
              <div className="rounded-xl border border-slate-200 p-6 text-center text-xs text-slate-500 dark:border-slate-800">
                Loading ISL dictionary...
              </div>
            ) : loadError ? (
              <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-center text-xs text-red-700 dark:border-red-900/50 dark:bg-red-950/40 dark:text-red-300">
                <p>{loadError}</p>
                <button
                  type="button"
                  onClick={fetchDictionary}
                  className="mt-2 rounded-lg bg-red-600 px-3 py-1 font-medium text-white hover:bg-red-700"
                >
                  Retry
                </button>
              </div>
            ) : items.length === 0 ? (
              <div className="rounded-xl border border-slate-200 p-6 text-center text-xs text-slate-500 dark:border-slate-800">
                No signs found for this filter. Try switching to "All" category or clearing search.
              </div>
            ) : (
              items.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  setSelected(item);
                  setFeedback(null);
                }}
                className={`w-full rounded-xl border p-3 text-left transition ${
                  selected?.id === item.id
                    ? 'border-blue-600 bg-blue-50/70 dark:border-blue-500 dark:bg-blue-950/40'
                    : 'border-slate-200 hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/50'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-900 dark:text-white">{item.englishMeaning}</span>
                  <span className="text-[11px] uppercase text-slate-500">{item.gloss}</span>
                </div>
                <div className="mt-1 flex gap-2 text-[10px]">
                  {item.recognitionSupported && (
                    <span className="rounded bg-green-100 px-1.5 py-0.5 text-green-700 dark:bg-green-950/60 dark:text-green-300">
                      Model Recognition
                    </span>
                  )}
                  {item.avatarSupported && (
                    <span className="rounded bg-teal-100 px-1.5 py-0.5 text-teal-700 dark:bg-teal-950/60 dark:text-teal-300">
                      3D Motion
                    </span>
                  )}
                </div>
              </button>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Selected sign detail & Try Signing It */}
      <div className="space-y-4 lg:col-span-7">
        {selected ? (
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <div className="mb-3 flex items-start justify-between">
              <div>
                <h2 className="text-xl font-bold text-slate-900 dark:text-white">{selected.englishMeaning}</h2>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Gloss: {selected.gloss} • Category: {selected.category.replace('_', ' ')} • Source: {selected.source} ({selected.license})
                </p>
              </div>
              {selected.recognitionSupported && (
                <span className="inline-flex items-center gap-1 rounded-full bg-green-100 px-2.5 py-1 text-xs font-medium text-green-700 dark:bg-green-950/60 dark:text-green-300">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Practice Supported
                </span>
              )}
            </div>

            <p className="mb-4 text-sm text-slate-700 dark:text-slate-300">{selected.description}</p>

            <SignAvatarViewer glossSequence={selected.avatarSupported ? [selected.gloss] : []} compact />

            <div className="mt-5 border-t border-slate-200 pt-4 dark:border-slate-800">
              <div className="mb-3 flex items-center justify-between">
                <h3 className="flex items-center gap-1.5 text-sm font-bold text-slate-900 dark:text-white">
                  <Sparkles className="h-4 w-4 text-teal-600" />
                  Try Signing It
                </h3>
                <div className="flex gap-2">
                  {!practicing ? (
                    <button
                      type="button"
                      onClick={() => {
                        capturedFramesRef.current = [];
                        setFeedback(null);
                        setPracticing(true);
                      }}
                      className="rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
                    >
                      Record Practice Clip
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={handleEvaluatePractice}
                      disabled={evaluating}
                      className="rounded-lg bg-teal-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-700"
                    >
                      {evaluating ? 'Evaluating...' : 'Evaluate Motion'}
                    </button>
                  )}
                </div>
              </div>

              <LiveCameraRecognizer enableRecognitionSocket={false} onFrameFeatures={handleFrameFeatures} />

              {feedback && (
                <div className="mt-3 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs dark:border-slate-800 dark:bg-slate-950/50">
                  <div className="font-semibold text-slate-900 dark:text-white">
                    Model score: {(feedback.modelScore * 100).toFixed(0)}%{' '}
                    {feedback.recognizedGloss ? `(Top match: ${feedback.recognizedGloss})` : ''}
                  </div>
                  <ul className="mt-1.5 list-disc space-y-1 pl-4 text-slate-700 dark:text-slate-300">
                    {feedback.feedback.map((line, i) => (
                      <li key={i}>{line}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </div>
        ) : null}

        {progress.length > 0 && (
          <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <h3 className="mb-2 text-sm font-bold text-slate-900 dark:text-white">Recent Practice Progress</h3>
            <div className="grid gap-2 sm:grid-cols-3">
              {progress.slice(0, 6).map((p) => (
                <div key={p.sign_id} className="rounded-xl bg-slate-50 p-2.5 text-xs dark:bg-slate-800/60">
                  <div className="font-semibold uppercase text-slate-900 dark:text-white">{p.gloss}</div>
                  <div className="text-slate-500 dark:text-slate-400">
                    Attempts: {p.attempts} • Best score: {(p.best_score * 100).toFixed(0)}%
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
