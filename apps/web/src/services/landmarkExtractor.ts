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

export interface ExtractOptions {
  leftHandedMode?: boolean;
}

const WASM_URL = 'https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.18/wasm';
const POSE_MODEL_URL =
  'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task';
const HAND_MODEL_URL =
  'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task';

function distSq(ax: number, ay: number, bx: number, by: number): number {
  return (ax - bx) ** 2 + (ay - by) ** 2;
}

/**
 * Edge case #5: Normalize 4:3 webcam x-coordinates into 16:9 centered coordinates
 * matching AI4Bharat/INCLUDE's 1920x1080 aspect ratio without distorting y.
 */
function normalizeAspectX(x: number, aspect: number): number {
  if (aspect >= 1.6 || aspect <= 0.1) return x;
  const targetAspect = 16 / 9;
  const centered = 0.5 + (x - 0.5) * (aspect / targetAspect);
  return Math.min(1, Math.max(0, centered));
}

export class MediaPipeLandmarkExtractor {
  private poseLandmarker: PoseLandmarker | null = null;
  private handLandmarker: HandLandmarker | null = null;
  private initPromise: Promise<void> | null = null;
  private prevHand1Wrist: { x: number; y: number } | null = null;
  private prevHand2Wrist: { x: number; y: number } | null = null;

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
          minHandDetectionConfidence: 0.35,
          minHandPresenceConfidence: 0.35,
          minTrackingConfidence: 0.35,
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

  extract(video: HTMLVideoElement, timestampMs: number, options: ExtractOptions = {}): ExtractedLandmarks {
    const features = new Float32Array(134);
    features.fill(Number.NaN);

    if (!this.poseLandmarker || !this.handLandmarker) {
      return { features, hasHands: false, poseLandmarks: [], handsLandmarks: [] };
    }

    const poseResult = this.poseLandmarker.detectForVideo(video, timestampMs);
    const handResult = this.handLandmarker.detectForVideo(video, timestampMs);

    const aspect = video.videoWidth && video.videoHeight ? video.videoWidth / video.videoHeight : 16 / 9;
    const mirror = Boolean(options.leftHandedMode);
    const mapX = (rawX: number) => {
      const ax = normalizeAspectX(rawX, aspect);
      return mirror ? 1 - ax : ax;
    };

    const pose = poseResult.landmarks?.[0] ?? [];
    for (let i = 0; i < Math.min(25, pose.length); i++) {
      features[i * 2] = mapX(pose[i].x);
      features[i * 2 + 1] = pose[i].y;
    }

    const hands = handResult.landmarks ?? [];
    let hand1: NormalizedLandmark[] | null = null;
    let hand2: NormalizedLandmark[] | null = null;

    if (hands.length === 1) {
      const h = hands[0];
      if (this.prevHand1Wrist && this.prevHand2Wrist) {
        const d1 = distSq(h[0].x, h[0].y, this.prevHand1Wrist.x, this.prevHand1Wrist.y);
        const d2 = distSq(h[0].x, h[0].y, this.prevHand2Wrist.x, this.prevHand2Wrist.y);
        if (d1 <= d2) hand1 = h;
        else hand2 = h;
      } else if (pose.length > 16) {
        const dLeft = distSq(pose[15].x, pose[15].y, h[0].x, h[0].y);
        const dRight = distSq(pose[16].x, pose[16].y, h[0].x, h[0].y);
        if (dLeft <= dRight) hand1 = h;
        else hand2 = h;
      } else {
        hand1 = h;
      }
    } else if (hands.length >= 2) {
      // Edge case #6: temporal nearest-neighbor tracking prevents hand1/hand2 swapping under occlusion
      if (this.prevHand1Wrist && this.prevHand2Wrist) {
        const costDirect =
          distSq(hands[0][0].x, hands[0][0].y, this.prevHand1Wrist.x, this.prevHand1Wrist.y) +
          distSq(hands[1][0].x, hands[1][0].y, this.prevHand2Wrist.x, this.prevHand2Wrist.y);
        const costSwap =
          distSq(hands[1][0].x, hands[1][0].y, this.prevHand1Wrist.x, this.prevHand1Wrist.y) +
          distSq(hands[0][0].x, hands[0][0].y, this.prevHand2Wrist.x, this.prevHand2Wrist.y);
        if (costDirect <= costSwap) {
          hand1 = hands[0];
          hand2 = hands[1];
        } else {
          hand1 = hands[1];
          hand2 = hands[0];
        }
      } else if (pose.length > 16) {
        const lw = pose[15];
        const d0 = distSq(lw.x, lw.y, hands[0][0].x, hands[0][0].y);
        const d1 = distSq(lw.x, lw.y, hands[1][0].x, hands[1][0].y);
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

    this.prevHand1Wrist = hand1 ? { x: hand1[0].x, y: hand1[0].y } : null;
    this.prevHand2Wrist = hand2 ? { x: hand2[0].x, y: hand2[0].y } : null;

    // Edge case #10: when left-handed mode mirrors x -> 1-x, also swap hand1 <-> hand2
    const slot1 = mirror ? hand2 : hand1;
    const slot2 = mirror ? hand1 : hand2;

    if (slot1) {
      for (let i = 0; i < Math.min(21, slot1.length); i++) {
        features[50 + i * 2] = mapX(slot1[i].x);
        features[50 + i * 2 + 1] = slot1[i].y;
      }
    }
    if (slot2) {
      for (let i = 0; i < Math.min(21, slot2.length); i++) {
        features[92 + i * 2] = mapX(slot2[i].x);
        features[92 + i * 2 + 1] = slot2[i].y;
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
    this.prevHand1Wrist = null;
    this.prevHand2Wrist = null;
  }
}
