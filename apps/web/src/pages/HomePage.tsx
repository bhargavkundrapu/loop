import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, BookOpen, MessageSquare, ShieldCheck, Sparkles } from 'lucide-react';
import { api } from '../services/api';
import { SignAvatarViewer } from '../features/avatar/SignAvatarViewer';

const QUICK_PHRASES = [
  { label: 'Hello', glosses: ['hello'] },
  { label: 'Good morning', glosses: ['goodmorning'] },
  { label: 'Thank you', glosses: ['thankyou'] },
  { label: 'I am happy', glosses: ['i', 'happy'] },
];

export function HomePage() {
  const [stats, setStats] = useState<{ total: number; rec: number; avatar: number; modelLoaded: boolean } | null>(null);
  const [greetingGlosses, setGreetingGlosses] = useState<string[]>(['hello']);

  useEffect(() => {
    Promise.all([api.dictionary().catch(() => null), api.modelStatus().catch(() => null)]).then(
      ([dict, model]) => {
        if (dict) {
          setStats({
            total: dict.total,
            rec: dict.recognitionSupportedCount,
            avatar: dict.avatarSupportedCount,
            modelLoaded: Boolean(model?.loaded),
          });
        }
      }
    );
  }, []);

  return (
    <div className="space-y-8">
      <section className="grid items-center gap-8 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm md:grid-cols-2 md:p-10 dark:border-slate-800 dark:bg-slate-900">
        <div className="space-y-5">
          <div className="inline-flex items-center gap-2 rounded-full bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-700 dark:bg-blue-950/60 dark:text-blue-300">
            <Sparkles className="h-3.5 w-3.5" />
            Indian Sign Language (ISL) • Local CPU Inference
          </div>
          <h1 className="text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl dark:text-white">
            LOOP — Connecting People Beyond Words.
          </h1>
          <p className="text-sm leading-relaxed text-slate-600 sm:text-base dark:text-slate-300">
            Bidirectional Indian Sign Language translation and interactive learning. Sign naturally in front of your webcam for continuous real-time recognition, or type and speak English to see verified ISL avatar motions.
          </p>

          <div className="flex flex-wrap gap-3">
            <Link
              to="/converse"
              className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white hover:bg-blue-700"
            >
              <MessageSquare className="h-4 w-4" />
              Start Conversation
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              to="/learn"
              className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-5 py-3 text-sm font-semibold text-slate-800 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 dark:hover:bg-slate-700"
            >
              <BookOpen className="h-4 w-4" />
              Learn ISL
            </Link>
          </div>

          <div className="grid grid-cols-3 gap-3 pt-2">
            <div className="rounded-xl bg-slate-50 p-3 dark:bg-slate-800/70">
              <div className="text-xl font-bold text-blue-600 dark:text-blue-400">
                {stats ? stats.rec : '—'}
              </div>
              <div className="text-xs text-slate-500 dark:text-slate-400">Model-supported signs</div>
            </div>
            <div className="rounded-xl bg-slate-50 p-3 dark:bg-slate-800/70">
              <div className="text-xl font-bold text-teal-600 dark:text-teal-400">
                {stats ? stats.avatar : '—'}
              </div>
              <div className="text-xs text-slate-500 dark:text-slate-400">3D avatar motions</div>
            </div>
            <div className="rounded-xl bg-slate-50 p-3 dark:bg-slate-800/70">
              <div className="text-sm font-semibold text-slate-800 dark:text-slate-200">
                {stats ? (stats.modelLoaded ? 'Ready' : 'Not loaded') : 'Checking...'}
              </div>
              <div className="text-xs text-slate-500 dark:text-slate-400">ISL Engine</div>
            </div>
          </div>
        </div>

        <div className="space-y-3">
          <SignAvatarViewer glossSequence={greetingGlosses} />
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-medium text-slate-500 dark:text-slate-400">Quick avatar phrases:</span>
            {QUICK_PHRASES.map((p) => (
              <button
                key={p.label}
                type="button"
                onClick={() => setGreetingGlosses([...p.glosses])}
                className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-blue-50 hover:text-blue-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
              >
                {p.label}
              </button>
            ))}
          </div>
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="font-semibold text-slate-900 dark:text-white">Continuous Webcam Recognition</h2>
          <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
            Activate your camera once. MediaPipe extracts pose and hand landmarks locally, streaming compact vectors to the AI4Bharat/INCLUDE Transformer model.
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="font-semibold text-slate-900 dark:text-white">Offline-First Privacy</h2>
          <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
            No raw camera video is uploaded or stored. Basic recognition and local sentence assembly work even without Gemini cloud AI.
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center gap-1.5 font-semibold text-slate-900 dark:text-white">
            <ShieldCheck className="h-4 w-4 text-teal-600" />
            Honest Vocabulary & Confidence
          </div>
          <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
            Unsupported or uncertain signs are rejected rather than guessed. Only verified INCLUDE-50 signs are advertised as model-supported.
          </p>
        </div>
      </section>
    </div>
  );
}
