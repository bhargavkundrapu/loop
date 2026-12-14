import {
  FilesetResolver,
  HandLandmarker,
  PoseLandmarker,
  type NormalizedLandmark,
} from '@mediapipe/tasks-vision';

export interface ExtractedLandmarks {
  /** 134 floats: 25 pose (x,y) + 21 hand1 (x,y) + 21 hand2 (x,y), NaN for missing */
  features: Float32Array;
  hasHands: boolean;
  poseLandmarks: NormalizedLandmark[];
  handsLandmarks: NormalizedLandmark[][];
}

const WASM_URL = 'https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.18/wasm';
const POSE_MODEL_URL =
  'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task';
const HAND_MODEL_URL =
  'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task';

export class MediaPipeLandmarkExtractor {
  private poseLandmarker: PoseLandmarker | null = null;
  private handLandmarker: HandLandmarker | null = null;
  private initPromise: Promise<void> | null = null;

  async init(): Promise<void> {
    if (this.poseLandmarker && this.handLandmarker) return;
    if (this.initPromise) return this.initPromise;

    this.initPromise = (async () => {
      const vision = await FilesetResolver.forVisionTasks(WASM_URL);
      const [pose, hand] = await Promise.all([
        PoseLandmarker.createFromOptions(vision, {
          baseOptions: { modelAssetPath: POSE_MODEL_URL, delegate: 'GPU' },
          runningMode: 'VIDEO',
          numPoses: 1,
          minPoseDetectionConfidence: 0.5,
          minPosePresenceConfidence: 0.5,
          minTrackingConfidence: 0.5,
        }).catch(() =>
          PoseLandmarker.createFromOptions(vision, {
            baseOptions: { modelAssetPath: POSE_MODEL_URL, delegate: 'CPU' },
            runningMode: 'VIDEO',
            numPoses: 1,
          })
        ),
        HandLandmarker.createFromOptions(vision, {
          baseOptions: { modelAssetPath: HAND_MODEL_URL, delegate: 'GPU' },
          runningMode: 'VIDEO',
          numHands: 2,
          minHandDetectionConfidence: 0.5,
          minHandPresenceConfidence: 0.5,
          minTrackingConfidence: 0.5,
        }).catch(() =>
          HandLandmarker.createFromOptions(vision, {
            baseOptions: { modelAssetPath: HAND_MODEL_URL, delegate: 'CPU' },
            runningMode: 'VIDEO',
            numHands: 2,
          })
        ),
      ]);
      this.poseLandmarker = pose;
      this.handLandmarker = hand;
    })();

    return this.initPromise;
  }

  extract(video: HTMLVideoElement, timestampMs: number): ExtractedLandmarks {
    const features = new Float32Array(134);
    features.fill(Number.NaN);

    if (!this.poseLandmarker || !this.handLandmarker) {
      return { features, hasHands: false, poseLandmarks: [], handsLandmarks: [] };
    }

    const poseResult = this.poseLandmarker.detectForVideo(video, timestampMs);
    const handResult = this.handLandmarker.detectForVideo(video, timestampMs);

    const pose = poseResult.landmarks?.[0] ?? [];
    for (let i = 0; i < Math.min(25, pose.length); i++) {
      features[i * 2] = pose[i].x;
      features[i * 2 + 1] = pose[i].y;
    }

    const hands = handResult.landmarks ?? [];
    let hand1: NormalizedLandmark[] | null = null;
    let hand2: NormalizedLandmark[] | null = null;

    if (hands.length === 1) {
      const h = hands[0];
      if (pose.length > 16) {
        const lw = pose[15];
        const rw = pose[16];
        const dLeft = (lw.x - h[0].x) ** 2 + (lw.y - h[0].y) ** 2;
        const dRight = (rw.x - h[0].x) ** 2 + (rw.y - h[0].y) ** 2;
        if (dLeft <= dRight) {
          hand1 = h;
        } else {
          hand2 = h;
        }
      } else {
        hand1 = h;
      }
    } else if (hands.length >= 2) {
      if (pose.length > 16) {
        const lw = pose[15];
        const d0 = (lw.x - hands[0][0].x) ** 2 + (lw.y - hands[0][0].y) ** 2;
        const d1 = (lw.x - hands[1][0].x) ** 2 + (lw.y - hands[1][0].y) ** 2;
        if (d0 <= d1) {
          hand1 = hands[0];
          hand2 = hands[1];
        } else {
          hand1 = hands[1];
          hand2 = hands[0];
        }
      } else {
        hand1 = hands[0];
        hand2 = hands[1];
      }
    }

    if (hand1) {
      for (let i = 0; i < Math.min(21, hand1.length); i++) {
        features[50 + i * 2] = hand1[i].x;
        features[50 + i * 2 + 1] = hand1[i].y;
      }
    }
    if (hand2) {
      for (let i = 0; i < Math.min(21, hand2.length); i++) {
        features[92 + i * 2] = hand2[i].x;
        features[92 + i * 2 + 1] = hand2[i].y;
      }
    }

    return {
      features,
      hasHands: hands.length > 0,
      poseLandmarks: pose,
      handsLandmarks: hands,
    };
  }

  close(): void {
    this.poseLandmarker?.close();
    this.handLandmarker?.close();
    this.poseLandmarker = null;
    this.handLandmarker = null;
    this.initPromise = null;
  }
}
