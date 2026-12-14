import { useEffect, useRef, useState } from 'react';
import {
  Check,
  Copy,
  Mic,
  MicOff,
  RotateCcw,
  Save,
  Send,
  Trash2,
  Volume2,
  X,
} from 'lucide-react';
import { LiveCameraRecognizer } from '../features/recognition/LiveCameraRecognizer';
import { SignAvatarViewer } from '../features/avatar/SignAvatarViewer';
import { api } from '../services/api';
import { useLoopStore } from '../stores/useLoopStore';
import type { PredictionState } from '../types/loop';

const STATE_MESSAGES: Record<PredictionState, { text: string; tone: string }> = {
  INITIALIZING: { text: 'Initializing recognition...', tone: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200' },
  MODEL_NOT_AVAILABLE: { text: 'Recognition model not loaded', tone: 'bg-red-100 text-red-800 dark:bg-red-950/60 dark:text-red-300' },
  NO_HANDS: { text: 'Position your hands inside the camera frame', tone: 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300' },
  OBSERVING: { text: 'Ready to recognize', tone: 'bg-blue-100 text-blue-800 dark:bg-blue-950/60 dark:text-blue-300' },
  CANDIDATE: { text: 'Observing sign...', tone: 'bg-teal-100 text-teal-800 dark:bg-teal-950/60 dark:text-teal-300' },
  CONFIRMED: { text: 'Sign recognized', tone: 'bg-green-100 text-green-800 dark:bg-green-950/60 dark:text-green-300' },
  UNCERTAIN: { text: 'Sign not confidently recognized', tone: 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300' },
  RECONNECTING: { text: 'Reconnecting to recognition server...', tone: 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300' },
  ERROR: { text: 'Recognition error', tone: 'bg-red-100 text-red-800 dark:bg-red-950/60 dark:text-red-300' },
};

const QUICK_REPLIES = ['Hello', 'Good morning', 'Thank you', 'I am happy'];

const SPOKEN_GLOSS_MAP: Record<string, string> = {
  goodmorning: 'good morning',
  goodafternoon: 'good afternoon',
  goodevening: 'good evening',
  goodnight: 'good night',
  thankyou: 'thank you',
  biglarge: 'big',
  smalllittle: 'small',
  storeorshop: 'store',
  trainticket: 'train ticket',
  youplural: 'you',
  tshirt: 't-shirt',
};

export function ConversePage() {
  const {
    predictionState,
    currentGloss,
    provisionalGloss,
    modelScore,
    topCandidates,
    modelVersion,
    wsConnected,
    metrics,
    confirmedGlosses,
    englishSentence,
    sentenceSource,
    settings,
    setSentenceResult,
    setEnglishSentenceDirect,
    undoLastGloss,
    removeGlossAt,
    clearTranscript,
    updateSettings,
  } = useLoopStore();

  const [copied, setCopied] = useState(false);
  const [replyText, setReplyText] = useState('');
  const [replyGlosses, setReplyGlosses] = useState<string[]>([]);
  const [unsupportedWords, setUnsupportedWords] = useState<string[]>([]);
  const [listening, setListening] = useState(false);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [aiSuggestion, setAiSuggestion] = useState<{ gloss: string; reason: string } | null>(null);

  const reqIdRef = useRef(0);
  const prevGlossCountRef = useRef(0);
  const lastAiConfirmRef = useRef<{ gloss: string; ts: number }>({ gloss: '', ts: 0 });

  // Debounced Gloss-to-English sentence update with latest-request-wins guard
  useEffect(() => {
    if (confirmedGlosses.length === 0) {
      setSentenceResult('', 'local');
      return;
    }
    const timer = window.setTimeout(async () => {
      const rid = ++reqIdRef.current;
      try {
        const res = await api.glossToEnglish(confirmedGlosses, rid, settings.cloudAiEnabled);
        if (res.request_id === reqIdRef.current) {
          setSentenceResult(res.englishSentence, res.source === 'gemini' ? 'gemini' : 'local', res.uncertainParts);
        }
      } catch {
        // Fallback locally if backend REST is unreachable
        if (rid === reqIdRef.current) {
          setSentenceResult(confirmedGlosses.join(' '), 'local');
        }
      }
    }, 280);
    return () => clearTimeout(timer);
  }, [confirmedGlosses, settings.cloudAiEnabled, setSentenceResult]);

  // Optional AI disambiguation on text-only top candidates + geometry when local score >= 20%
  useEffect(() => {
    if (
      !settings.cloudAiEnabled ||
      predictionState !== 'UNCERTAIN' ||
      topCandidates.length === 0 ||
      topCandidates[0].score < 0.20
    ) {
      setAiSuggestion(null);
      return;
    }
    const timer = window.setTimeout(() => {
      api
        .disambiguateSign(
          topCandidates,
          { topScore: topCandidates[0].score, candidateCount: topCandidates.length },
          true
        )
        .then((res) => {
          if (res.confident && res.gloss) {
            const now = Date.now();
            const prev = lastAiConfirmRef.current;
            const isDuplicate = prev.gloss === res.gloss && now - prev.ts < 2000;
            if (!isDuplicate) {
              lastAiConfirmRef.current = { gloss: res.gloss, ts: now };
              useLoopStore.getState().setRecognitionUpdate({
                state: 'CONFIRMED',
                gloss: res.gloss,
                score: topCandidates[0]?.score ?? 0.20,
                isNewConfirmation: true,
              });
              setAiSuggestion(null);
            } else {
              setAiSuggestion({ gloss: res.gloss, reason: res.reason });
            }
          } else {
            setAiSuggestion(null);
          }
        })
        .catch(() => setAiSuggestion(null));
    }, 500);
    return () => clearTimeout(timer);
  }, [predictionState, topCandidates, settings.cloudAiEnabled]);

  // Speak newly confirmed sign immediately when detected successfully
  useEffect(() => {
    if (confirmedGlosses.length <= prevGlossCountRef.current) {
      prevGlossCountRef.current = confirmedGlosses.length;
      return;
    }
    const latestGloss = confirmedGlosses[confirmedGlosses.length - 1];
    prevGlossCountRef.current = confirmedGlosses.length;
    if (!settings.autoSpeak || !latestGloss) return;
    const spoken = SPOKEN_GLOSS_MAP[latestGloss.toLowerCase()] || latestGloss;
    speakText(spoken);
  }, [confirmedGlosses, settings.autoSpeak]);

  const speakText = (text: string) => {
    if (!text || !('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    window.speechSynthesis.resume();
    const utt = new SpeechSynthesisUtterance(text);
    utt.rate = settings.speechRate;
    if (settings.speechVoiceUri) {
      const v = window.speechSynthesis.getVoices().find((voice) => voice.voiceURI === settings.speechVoiceUri);
      if (v) utt.voice = v;
    }
    window.speechSynthesis.speak(utt);
  };

  const handleCopy = async () => {
    if (!englishSentence) return;
    await navigator.clipboard.writeText(englishSentence);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  const handleTranslateReply = async (textToTranslate = replyText) => {
    const trimmed = textToTranslate.trim();
    if (!trimmed) return;
    try {
      const res = await api.englishToIsl(trimmed, settings.cloudAiEnabled);
      setReplyGlosses(res.glosses);
      setUnsupportedWords(res.unsupportedWords);
    } catch {
      setUnsupportedWords(['Backend unavailable']);
    }
  };

  const handleSpeechInput = () => {
    const SpeechRec =
      (window as unknown as { SpeechRecognition?: new () => unknown; webkitSpeechRecognition?: new () => unknown })
        .SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: new () => unknown }).webkitSpeechRecognition;

    if (!SpeechRec) {
      setUnsupportedWords(['Browser speech recognition is unsupported here; please type your reply.']);
      return;
    }

    const rec = new SpeechRec() as {
      lang: string;
      interimResults: boolean;
      onresult: (e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
      onerror: () => void;
      onend: () => void;
      start: () => void;
    };
    rec.lang = 'en-IN';
    rec.interimResults = false;
    setListening(true);
    rec.onresult = (event) => {
      const transcript = event.results[0]?.[0]?.transcript || '';
      setReplyText(transcript);
      handleTranslateReply(transcript);
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    rec.start();
  };

  const handleSaveHistory = async () => {
    if (!confirmedGlosses.length && !englishSentence) return;
    try {
      await api.saveHistory(confirmedGlosses, englishSentence || confirmedGlosses.join(' '));
      setSavedNotice('Saved to local history');
      setTimeout(() => setSavedNotice(null), 2000);
    } catch (err) {
      setSavedNotice(err instanceof Error ? err.message : 'Unable to save history');
    }
  };

  const statusMeta = STATE_MESSAGES[predictionState] || STATE_MESSAGES.INITIALIZING;

  return (
    <div className="grid gap-4 sm:gap-6 lg:grid-cols-12">
      {/* Left column: Live Camera + Metrics */}
      <div className="space-y-4 lg:col-span-6">
        <div className="rounded-2xl border border-slate-200 bg-white p-3 shadow-sm sm:p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-3 flex items-center justify-between">
            <h1 className="text-base font-bold text-slate-900 dark:text-white">Live ISL Recognition</h1>
            <div className="flex items-center gap-2 text-xs">
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-medium ${
                  wsConnected
                    ? 'bg-green-100 text-green-700 dark:bg-green-950/60 dark:text-green-300'
                    : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400'
                }`}
              >
                <span className={`h-1.5 w-1.5 rounded-full ${wsConnected ? 'bg-green-500' : 'bg-slate-400'}`} />
                {wsConnected ? 'Connected' : 'Standby'}
              </span>
              {modelVersion && (
                <span className="rounded-full bg-blue-50 px-2 py-0.5 font-medium text-blue-700 dark:bg-blue-950/50 dark:text-blue-300">
                  {modelVersion}
                </span>
              )}
            </div>
          </div>

          <LiveCameraRecognizer />

          {/* Status & Current Sign */}
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <div className={`rounded-xl px-3.5 py-2.5 text-xs font-semibold ${statusMeta.tone}`}>
              {statusMeta.text}
            </div>
            <div className="flex items-center justify-between rounded-xl border border-slate-200 px-3.5 py-2 dark:border-slate-800">
              <div>
                <div className="text-[11px] text-slate-500 dark:text-slate-400">
                  {provisionalGloss ? 'Provisional sign' : 'Current confirmed sign'}
                </div>
                <div className="text-base font-bold uppercase text-slate-900 dark:text-white">
                  {provisionalGloss || currentGloss || '—'}
                </div>
              </div>
              <div className="text-right">
                <div className="text-[11px] text-slate-500 dark:text-slate-400">Model score</div>
                <div className="text-sm font-semibold text-blue-600 dark:text-blue-400">
                  {(modelScore * 100).toFixed(0)}%
                </div>
              </div>
            </div>
          </div>

          {/* Performance Metrics */}
          <div className="mt-3 grid grid-cols-3 gap-2 rounded-xl bg-slate-50 p-2.5 text-[11px] text-slate-600 sm:grid-cols-6 dark:bg-slate-800/60 dark:text-slate-400">
            <div>Cam: <strong>{metrics.cameraFps}</strong> fps</div>
            <div>LM: <strong>{metrics.landmarkFps}</strong> fps</div>
            <div>Infer: <strong>{metrics.inferenceMs}</strong> ms</div>
            <div>RTT: <strong>{metrics.wsRttMs}</strong> ms</div>
            <div>Queue: <strong>{metrics.queueSize}</strong></div>
            <div>Drop: <strong>{metrics.droppedFrames}</strong></div>
          </div>

          {topCandidates.length > 0 && (
            <div className="mt-2.5 flex flex-wrap items-center gap-1.5 text-[11px] text-slate-500 dark:text-slate-400">
              <span>Top candidates:</span>
              {topCandidates.map((c) => (
                <span
                  key={c.gloss}
                  className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 font-medium text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                >
                  {c.gloss} ({(c.score * 100).toFixed(0)}%)
                </span>
              ))}
            </div>
          )}
          {aiSuggestion && (
            <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-teal-200 bg-teal-50 px-3 py-2 text-xs text-teal-900 dark:border-teal-900/50 dark:bg-teal-950/40 dark:text-teal-200">
              <span>
                AI-assisted suggestion: <strong className="uppercase">{aiSuggestion.gloss}</strong>{' '}
                {aiSuggestion.reason ? `(${aiSuggestion.reason})` : ''}
              </span>
              <button
                type="button"
                onClick={() => {
                  useLoopStore.getState().setRecognitionUpdate({
                    state: 'CONFIRMED',
                    gloss: aiSuggestion.gloss,
                    score: topCandidates[0]?.score ?? 0.25,
                    isNewConfirmation: true,
                  });
                  setAiSuggestion(null);
                }}
                className="rounded-lg bg-teal-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-teal-700"
              >
                Use Sign
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Right column: Transcript, English Sentence & Two-Way Avatar Reply */}
      <div className="space-y-4 lg:col-span-6">
        {/* Layer 1 & 2: Confirmed Glosses + Natural English */}
        <div className="rounded-2xl border border-slate-200 bg-white p-3 shadow-sm sm:p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-2 flex items-center justify-between">
            <h2 className="text-sm font-bold text-slate-900 dark:text-white">Confirmed Signs & English Output</h2>
            <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600 dark:bg-slate-800 dark:text-slate-300">
              {sentenceSource === 'gemini' ? 'Gemini Enhanced' : 'Local Deterministic'}
            </span>
          </div>

          <div className="mb-3 flex min-h-[44px] flex-wrap items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 p-2 dark:border-slate-800 dark:bg-slate-950/50">
            {confirmedGlosses.length === 0 ? (
              <span className="text-xs text-slate-400">Confirmed ISL signs will appear here automatically...</span>
            ) : (
              confirmedGlosses.map((g, idx) => (
                <span
                  key={`${g}-${idx}`}
                  className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-2.5 py-1 text-xs font-semibold uppercase text-white"
                >
                  {g}
                  <button
                    type="button"
                    onClick={() => removeGlossAt(idx)}
                    aria-label={`Remove ${g}`}
                    className="rounded hover:bg-blue-700"
                  >
                    <X className="h-3 w-3" />
                  </button>
                </span>
              ))
            )}
          </div>

          <textarea
            aria-label="English sentence output"
            rows={2}
            value={englishSentence}
            onChange={(e) => setEnglishSentenceDirect(e.target.value)}
            placeholder="Natural English sentence..."
            className="w-full rounded-xl border border-slate-200 bg-white p-3 text-sm text-slate-900 focus:border-blue-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-white"
          />

          <div className="mt-2.5 flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => speakText(englishSentence)}
              disabled={!englishSentence}
              className="inline-flex items-center gap-1.5 rounded-lg bg-teal-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-teal-700 disabled:opacity-50"
            >
              <Volume2 className="h-3.5 w-3.5" />
              Speak
            </button>
            <button
              type="button"
              onClick={() => updateSettings({ autoSpeak: !settings.autoSpeak })}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium ${
                settings.autoSpeak
                  ? 'border-teal-600 bg-teal-50 text-teal-700 dark:border-teal-500 dark:bg-teal-950/50 dark:text-teal-300'
                  : 'border-slate-300 text-slate-600 dark:border-slate-700 dark:text-slate-300'
              }`}
            >
              Auto-Speak: {settings.autoSpeak ? 'ON' : 'OFF'}
            </button>
            <button
              type="button"
              onClick={handleCopy}
              disabled={!englishSentence}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
            >
              {copied ? <Check className="h-3.5 w-3.5 text-green-600" /> : <Copy className="h-3.5 w-3.5" />}
              {copied ? 'Copied' : 'Copy'}
            </button>
            <button
              type="button"
              onClick={undoLastGloss}
              disabled={!confirmedGlosses.length}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Undo
            </button>
            <button
              type="button"
              onClick={clearTranscript}
              disabled={!confirmedGlosses.length && !englishSentence}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Clear
            </button>
            <button
              type="button"
              onClick={handleSaveHistory}
              disabled={!confirmedGlosses.length && !englishSentence}
              className="ml-auto inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50 px-3 py-1.5 text-xs font-medium text-blue-700 hover:bg-blue-100 disabled:opacity-50 dark:border-blue-900/50 dark:bg-blue-950/50 dark:text-blue-300"
            >
              <Save className="h-3.5 w-3.5" />
              Save
            </button>
          </div>
          {savedNotice && <p className="mt-1.5 text-xs text-teal-600 dark:text-teal-400">{savedNotice}</p>}
        </div>

        {/* Hearing Reply -> English-to-ISL Avatar */}
        <div className="rounded-2xl border border-slate-200 bg-white p-3 shadow-sm sm:p-4 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="mb-2 text-sm font-bold text-slate-900 dark:text-white">Reply in ISL (English → 3D Avatar)</h2>
          <div className="flex flex-wrap gap-2">
            <input
              type="text"
              value={replyText}
              onChange={(e) => setReplyText(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleTranslateReply()}
              placeholder="Type a reply (e.g. Hello, thank you)..."
              className="min-w-0 flex-1 rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-white"
            />
            <button
              type="button"
              onClick={handleSpeechInput}
              aria-label="Speak reply"
              className={`rounded-xl border px-3 py-2 text-xs font-medium ${
                listening
                  ? 'border-red-500 bg-red-50 text-red-600 dark:bg-red-950/50 dark:text-red-300'
                  : 'border-slate-300 text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800'
              }`}
            >
              {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
            </button>
            <button
              type="button"
              onClick={() => handleTranslateReply()}
              className="inline-flex items-center gap-1 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700"
            >
              <Send className="h-3.5 w-3.5" />
              Sign
            </button>
          </div>

          <div className="mt-2 flex flex-wrap gap-1.5">
            {QUICK_REPLIES.map((phrase) => (
              <button
                key={phrase}
                type="button"
                onClick={() => {
                  setReplyText(phrase);
                  handleTranslateReply(phrase);
                }}
                className="rounded-lg bg-slate-100 px-2.5 py-1 text-xs text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
              >
                {phrase}
              </button>
            ))}
          </div>

          {unsupportedWords.length > 0 && (
            <p className="mt-2 text-xs text-amber-700 dark:text-amber-300">
              Unsupported words (not in verified ISL vocabulary): {unsupportedWords.join(', ')}
            </p>
          )}

          <div className="mt-3">
            <SignAvatarViewer
              glossSequence={replyGlosses.length > 0 ? replyGlosses : currentGloss ? [currentGloss] : []}
              compact
            />
          </div>
        </div>
      </div>
    </div>
  );
}
