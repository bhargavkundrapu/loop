export type PredictionState =
  | 'INITIALIZING'
  | 'MODEL_NOT_AVAILABLE'
  | 'NO_HANDS'
  | 'OBSERVING'
  | 'CANDIDATE'
  | 'CONFIRMED'
  | 'UNCERTAIN'
  | 'RECONNECTING'
  | 'ERROR';

export interface TopCandidate {
  gloss: string;
  score: number;
}

export interface RecognitionMessage {
  type: 'prediction' | 'status' | 'pong' | 'error';
  sequence?: number;
  state?: PredictionState;
  gloss?: string | null;
  modelScore?: number;
  inferenceMs?: number;
  modelVersion?: string | null;
  isNewConfirmation?: boolean;
  topCandidates?: TopCandidate[];
  queueSize?: number;
  detail?: string;
  clientTs?: number;
}

export interface VocabularyItem {
  id: string;
  gloss: string;
  englishMeaning: string;
  category: string;
  description: string;
  recognitionSupported: boolean;
  avatarSupported: boolean;
  practiceSupported: boolean;
  referenceVideo: string | null;
  motionClip: string | null;
  source: string | null;
  license: string | null;
}

export interface GlossToEnglishResponse {
  recognizedGlosses: string[];
  englishSentence: string;
  uncertainParts: string[];
  requiresClarification: boolean;
  source: string;
  request_id: number;
}

export interface EnglishToIslResponse {
  sourceText: string;
  glosses: string[];
  nonManualMarkers: string[];
  unsupportedWords: string[];
  needsReview: boolean;
  source: string;
}

export type HandShape = 'open' | 'flat' | 'point' | 'fist' | 'pinch' | 'thumbsUp' | 'phone';

export interface MotionKeyframe {
  t: number;
  leftHandShape?: HandShape;
  rightHandShape?: HandShape;
  bones: Record<string, [number, number, number]>;
}

export interface MotionClip {
  gloss: string;
  durationMs: number;
  source: string;
  license: string;
  keyframes: MotionKeyframe[];
}

export interface HistoryItem {
  id: string;
  createdAt: string;
  glosses: string[];
  englishSentence: string;
  direction: string;
}

export interface PracticeEvaluateResponse {
  signId: string;
  gloss: string;
  modelRecognized: boolean;
  recognizedGloss: string | null;
  modelScore: number;
  dtwDistance: number | null;
  feedback: string[];
  detailedAssessmentAvailable: boolean;
}

export interface PerformanceMetrics {
  cameraFps: number;
  landmarkFps: number;
  inferenceMs: number;
  wsRttMs: number;
  droppedFrames: number;
  queueSize: number;
}
