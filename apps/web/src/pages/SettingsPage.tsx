import { useEffect, useState } from 'react';
import { Settings } from 'lucide-react';
import { api } from '../services/api';
import { useLoopStore } from '../stores/useLoopStore';

export function SettingsPage() {
  const { settings, updateSettings } = useLoopStore();
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [modelInfo, setModelInfo] = useState<{
    loaded: boolean;
    n_classes: number;
    load_time_ms: number;
    model_version: string | null;
    error: string | null;
  } | null>(null);
  const [signs, setSigns] = useState<string[]>([]);

  useEffect(() => {
    if ('speechSynthesis' in window) {
      const loadVoices = () => setVoices(window.speechSynthesis.getVoices());
      loadVoices();
      window.speechSynthesis.onvoiceschanged = loadVoices;
    }
    api.modelStatus().then(setModelInfo).catch(() => {});
    api.dictionary().then((d) => setSigns(d.items.filter((i) => i.recognitionSupported).map((i) => i.gloss))).catch(() => {});
  }, []);

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex items-center gap-2 rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
        <Settings className="h-5 w-5 text-blue-600" />
        <h1 className="text-base font-bold text-slate-900 dark:text-white">Settings & Model Information</h1>
      </div>

      <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="text-sm font-bold text-slate-900 dark:text-white">Appearance & Recognition</h2>

        <div className="flex items-center justify-between">
          <div>
            <div className="text-sm font-medium">Theme</div>
            <div className="text-xs text-slate-500">Choose light or dark interface</div>
          </div>
          <select
            value={settings.theme}
            onChange={(e) => updateSettings({ theme: e.target.value as 'light' | 'dark' })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
          >
            <option value="light">Light</option>
            <option value="dark">Dark</option>
          </select>
        </div>

        <label className="flex items-center justify-between">
          <div>
            <div className="text-sm font-medium">Show Landmark Overlay</div>
            <div className="text-xs text-slate-500">Draw MediaPipe pose and hand landmarks on camera preview</div>
          </div>
          <input
            type="checkbox"
            checked={settings.showLandmarks}
            onChange={(e) => updateSettings({ showLandmarks: e.target.checked })}
            className="h-4 w-4 accent-blue-600"
          />
        </label>

        <label className="flex items-center justify-between">
          <div>
            <div className="text-sm font-medium">Left-Handed Signing Mode</div>
            <div className="text-xs text-slate-500">Mirrors landmark coordinates so left-handed one-handed signs match right-handed training data</div>
          </div>
          <input
            type="checkbox"
            checked={settings.leftHandedMode}
            onChange={(e) => updateSettings({ leftHandedMode: e.target.checked })}
            className="h-4 w-4 accent-blue-600"
          />
        </label>

        <label className="flex items-center justify-between">
          <div>
            <div className="text-sm font-medium">Auto-Speak Confirmed Sentences</div>
            <div className="text-xs text-slate-500">Disabled by default to prevent unexpected audio</div>
          </div>
          <input
            type="checkbox"
            checked={settings.autoSpeak}
            onChange={(e) => updateSettings({ autoSpeak: e.target.checked })}
            className="h-4 w-4 accent-blue-600"
          />
        </label>

        <div className="flex items-center justify-between">
          <div>
            <div className="text-sm font-medium">Speech Output Speed ({settings.speechRate.toFixed(1)}x)</div>
          </div>
          <input
            type="range"
            min={0.6}
            max={1.5}
            step={0.1}
            value={settings.speechRate}
            onChange={(e) => updateSettings({ speechRate: parseFloat(e.target.value) })}
            className="w-36 accent-blue-600"
          />
        </div>

        {voices.length > 0 && (
          <div className="flex items-center justify-between gap-4">
            <div className="text-sm font-medium">Speech Voice</div>
            <select
              value={settings.speechVoiceUri}
              onChange={(e) => updateSettings({ speechVoiceUri: e.target.value })}
              className="max-w-xs rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="">Browser Default</option>
              {voices.map((v) => (
                <option key={v.voiceURI} value={v.voiceURI}>
                  {v.name} ({v.lang})
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      <div className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="text-sm font-bold text-slate-900 dark:text-white">Privacy & Cloud AI</h2>
        <label className="flex items-center justify-between">
          <div>
            <div className="text-sm font-medium">Enable Optional Gemini Sentence Enhancement</div>
            <div className="text-xs text-slate-500">
              When enabled (and configured on backend), confirmed text glosses are sent to Gemini API. Raw camera video is never uploaded.
            </div>
          </div>
          <input
            type="checkbox"
            checked={settings.cloudAiEnabled}
            onChange={(e) => updateSettings({ cloudAiEnabled: e.target.checked })}
            className="h-4 w-4 accent-blue-600"
          />
        </label>
      </div>

      <div className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="text-sm font-bold text-slate-900 dark:text-white">Loaded ISL Model</h2>
        {modelInfo ? (
          <div className="space-y-1 text-xs text-slate-600 dark:text-slate-300">
            <div>Status: <strong>{modelInfo.loaded ? 'Loaded (CPU)' : `Not Loaded (${modelInfo.error})`}</strong></div>
            <div>Version: <strong>{modelInfo.model_version || '—'}</strong></div>
            <div>Supported Classes: <strong>{modelInfo.n_classes}</strong></div>
            <div>Load Time: <strong>{modelInfo.load_time_ms} ms</strong></div>
          </div>
        ) : (
          <div className="text-xs text-slate-500">Backend unreachable</div>
        )}

        {signs.length > 0 && (
          <div>
            <div className="mb-1.5 text-xs font-semibold text-slate-700 dark:text-slate-200">
              Supported Recognition Vocabulary ({signs.length}):
            </div>
            <div className="flex flex-wrap gap-1">
              {signs.map((s) => (
                <span key={s} className="rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                  {s}
                </span>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
