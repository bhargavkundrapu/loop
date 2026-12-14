import { create } from 'zustand';
import type { PerformanceMetrics, PredictionState, TopCandidate } from '../types/loop';

export interface SettingsState {
  theme: 'light' | 'dark';
  selectedCameraId: string;
  selectedMicId: string;
  showLandmarks: boolean;
  autoSpeak: boolean;
  speechRate: number;
  speechVoiceUri: string;
  cloudAiEnabled: boolean;
  saveHistoryConsent: boolean;
  leftHandedMode: boolean;
}

interface LoopState {
  settings: SettingsState;
  updateSettings: (partial: Partial<SettingsState>) => void;

  // Live recognition state
  predictionState: PredictionState;
  currentGloss: string | null;
  provisionalGloss: string | null;
  modelScore: number;
  topCandidates: TopCandidate[];
  modelVersion: string | null;
  wsConnected: boolean;
  metrics: PerformanceMetrics;

  // Transcript state
  confirmedGlosses: string[];
  englishSentence: string;
  sentenceSource: 'local' | 'gemini';
  uncertainParts: string[];

  setRecognitionUpdate: (data: {
    state: PredictionState;
    gloss: string | null;
    score: number;
    isNewConfirmation: boolean;
    topCandidates?: TopCandidate[];
    inferenceMs?: number;
    modelVersion?: string | null;
    queueSize?: number;
  }) => void;
  setWsConnected: (connected: boolean) => void;
  updateMetrics: (partial: Partial<PerformanceMetrics>) => void;
  setSentenceResult: (sentence: string, source: 'local' | 'gemini', uncertainParts?: string[]) => void;
  setEnglishSentenceDirect: (sentence: string) => void;
  undoLastGloss: () => void;
  removeGlossAt: (index: number) => void;
  clearTranscript: () => void;
}

const STORAGE_KEY = 'loop_settings_v1';

function loadInitialSettings(): SettingsState {
  const defaults: SettingsState = {
    theme: 'light',
    selectedCameraId: '',
    selectedMicId: '',
    showLandmarks: true,
    autoSpeak: false,
    speechRate: 1.0,
    speechVoiceUri: '',
    cloudAiEnabled: false,
    saveHistoryConsent: false,
    leftHandedMode: false,
  };
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return defaults;
    return { ...defaults, ...JSON.parse(raw) };
  } catch {
    return defaults;
  }
}

export const useLoopStore = create<LoopState>((set) => ({
  settings: loadInitialSettings(),
  updateSettings: (partial) =>
    set((s) => {
      const next = { ...s.settings, ...partial };
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      } catch {
        // ignore storage quota errors
      }
      return { settings: next };
    }),

  predictionState: 'INITIALIZING',
  currentGloss: null,
  provisionalGloss: null,
  modelScore: 0,
  topCandidates: [],
  modelVersion: null,
  wsConnected: false,
  metrics: {
    cameraFps: 0,
    landmarkFps: 0,
    inferenceMs: 0,
    wsRttMs: 0,
    droppedFrames: 0,
    queueSize: 0,
  },

  confirmedGlosses: [],
  englishSentence: '',
  sentenceSource: 'local',
  uncertainParts: [],

  setRecognitionUpdate: (data) =>
    set((s) => {
      const nextGlosses =
        data.isNewConfirmation && data.gloss
          ? [...s.confirmedGlosses, data.gloss]
          : s.confirmedGlosses;
      return {
        predictionState: data.state,
        currentGloss: data.state === 'CONFIRMED' ? data.gloss : s.currentGloss,
        provisionalGloss: data.state === 'CANDIDATE' || data.state === 'UNCERTAIN' ? data.gloss : null,
        modelScore: data.score,
        topCandidates: data.topCandidates ?? s.topCandidates,
        modelVersion: data.modelVersion ?? s.modelVersion,
        confirmedGlosses: nextGlosses,
        metrics: {
          ...s.metrics,
          inferenceMs: data.inferenceMs ?? s.metrics.inferenceMs,
          queueSize: data.queueSize ?? s.metrics.queueSize,
        },
      };
    }),

  setWsConnected: (connected) => set({ wsConnected: connected }),
  updateMetrics: (partial) => set((s) => ({ metrics: { ...s.metrics, ...partial } })),
  setSentenceResult: (sentence, source, uncertainParts = []) =>
    set({ englishSentence: sentence, sentenceSource: source, uncertainParts }),
  setEnglishSentenceDirect: (sentence) => set({ englishSentence: sentence }),
  undoLastGloss: () =>
    set((s) => ({
      confirmedGlosses: s.confirmedGlosses.slice(0, -1),
      currentGloss: s.confirmedGlosses.length > 1 ? s.confirmedGlosses[s.confirmedGlosses.length - 2] : null,
    })),
  removeGlossAt: (index) =>
    set((s) => ({
      confirmedGlosses: s.confirmedGlosses.filter((_, i) => i !== index),
    })),
  clearTranscript: () =>
    set({
      confirmedGlosses: [],
      englishSentence: '',
      currentGloss: null,
      provisionalGloss: null,
      uncertainParts: [],
    }),
}));
