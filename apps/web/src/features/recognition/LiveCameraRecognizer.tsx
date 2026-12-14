import { useEffect, useRef, useState } from 'react';
import { Camera, CameraOff, Eye, EyeOff } from 'lucide-react';
import { MediaPipeLandmarkExtractor } from '../../services/landmarkExtractor';
import { useLoopStore } from '../../stores/useLoopStore';
import { useRecognitionSocket } from '../../hooks/useRecognitionSocket';

interface LiveCameraRecognizerProps {
  onFrameFeatures?: (features: Float32Array, hasHands: boolean) => void;
  enableRecognitionSocket?: boolean;
}

export function LiveCameraRecognizer({
  onFrameFeatures,
  enableRecognitionSocket = true,
}: LiveCameraRecognizerProps) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const extractorRef = useRef<MediaPipeLandmarkExtractor | null>(null);

  const [cameraActive, setCameraActive] = useState(false);
  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [loadingLandmarker, setLoadingLandmarker] = useState(false);

  const selectedCameraId = useLoopStore((s) => s.settings.selectedCameraId);
  const showLandmarks = useLoopStore((s) => s.settings.showLandmarks);
  const leftHandedMode = useLoopStore((s) => s.settings.leftHandedMode);
  const updateSettings = useLoopStore((s) => s.updateSettings);
  const updateMetrics = useLoopStore((s) => s.updateMetrics);

  const showLandmarksRef = useRef(showLandmarks);
  showLandmarksRef.current = showLandmarks;
  const leftHandedRef = useRef(leftHandedMode);
  leftHandedRef.current = leftHandedMode;
  const onFrameFeaturesRef = useRef(onFrameFeatures);
  onFrameFeaturesRef.current = onFrameFeatures;
  const lastVideoTsRef = useRef(0);

  const { sendLandmarks, resetBuffer } = useRecognitionSocket(cameraActive && enableRecognitionSocket);

  // Enumerate cameras
  useEffect(() => {
    navigator.mediaDevices?.enumerateDevices().then((list) => {
      setDevices(list.filter((d) => d.kind === 'videoinput'));
    }).catch(() => {});
  }, [cameraActive]);

  const stopCamera = () => {
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
    setCameraActive(false);
  };

  const startCamera = async () => {
    setErrorMsg(null);
    try {
      const constraints: MediaStreamConstraints = {
        video: selectedCameraId
          ? { deviceId: { exact: selectedCameraId }, width: { ideal: 640 }, height: { ideal: 480 }, frameRate: { ideal: 30 } }
          : { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 480 }, frameRate: { ideal: 30 } },
        audio: false,
      };
      const stream = await navigator.mediaDevices.getUserMedia(constraints);
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
      setLoadingLandmarker(true);
      if (!extractorRef.current) {
        extractorRef.current = new MediaPipeLandmarkExtractor();
      }
      await extractorRef.current.init();
      setLoadingLandmarker(false);
      setCameraActive(true);
    } catch (err) {
      setLoadingLandmarker(false);
      setErrorMsg(err instanceof Error ? err.message : 'Unable to access camera');
      stopCamera();
    }
  };

  // Release camera tracks on unmount
  useEffect(() => {
    return () => {
      streamRef.current?.getTracks().forEach((t) => t.stop());
      extractorRef.current?.close();
    };
  }, []);

  // Continuous landmark extraction loop
  useEffect(() => {
    if (!cameraActive) return;
    let cancelled = false;
    let rafId = 0;
    let lastProcessMs = 0;
    let fpsCounter = 0;
    let landmarkCounter = 0;
    let lastFpsTick = performance.now();

    const loop = (now: number) => {
      if (cancelled) return;
      rafId = requestAnimationFrame(loop);
      fpsCounter += 1;

      const video = videoRef.current;
      const extractor = extractorRef.current;
      if (!video || !extractor || video.readyState < 2) return;

      // Adaptive landmark interval: ~20 FPS locally (48ms), ~9 FPS on high-RTT cloud links (>80ms)
      const rtt = useLoopStore.getState().metrics.wsRttMs;
      const minIntervalMs = rtt > 80 ? 110 : 48;
      if (now - lastProcessMs >= minIntervalMs) {
        lastProcessMs = now;
        landmarkCounter += 1;

        const monotonicTs = Math.max(lastVideoTsRef.current + 1, Math.round(now));
        lastVideoTsRef.current = monotonicTs;
        const res = extractor.extract(video, monotonicTs, { leftHandedMode: leftHandedRef.current });
        if (enableRecognitionSocket) {
          sendLandmarks(res.features, res.hasHands, Math.round(Date.now()));
        }
        onFrameFeaturesRef.current?.(res.features, res.hasHands);

        const canvas = canvasRef.current;
        if (canvas) {
          const ctx = canvas.getContext('2d');
          if (ctx) {
            canvas.width = video.videoWidth || 640;
            canvas.height = video.videoHeight || 480;
            ctx.clearRect(0, 0, canvas.width, canvas.height);
            if (showLandmarksRef.current) {
              // Draw pose points (blue) and hand points (teal)
              ctx.fillStyle = '#38BDF8';
              for (let i = 0; i < Math.min(25, res.poseLandmarks.length); i++) {
                const lm = res.poseLandmarks[i];
                ctx.beginPath();
                ctx.arc(lm.x * canvas.width, lm.y * canvas.height, 3, 0, Math.PI * 2);
                ctx.fill();
              }
              ctx.fillStyle = '#14B8A6';
              for (const hand of res.handsLandmarks) {
                for (const lm of hand) {
                  ctx.beginPath();
                  ctx.arc(lm.x * canvas.width, lm.y * canvas.height, 3.5, 0, Math.PI * 2);
                  ctx.fill();
                }
              }
            }
          }
        }
      }

      if (now - lastFpsTick >= 1000) {
        updateMetrics({ cameraFps: fpsCounter, landmarkFps: landmarkCounter });
        fpsCounter = 0;
        landmarkCounter = 0;
        lastFpsTick = now;
      }
    };

    rafId = requestAnimationFrame(loop);
    return () => {
      cancelled = true;
      cancelAnimationFrame(rafId);
    };
  }, [cameraActive, enableRecognitionSocket, sendLandmarks, updateMetrics]);

  return (
    <div className="flex flex-col gap-3">
      <div className="relative aspect-video w-full overflow-hidden rounded-2xl border border-slate-200 bg-slate-900 dark:border-slate-800">
        {/* Mirrored preview for natural user feedback; raw coordinates sent to model */}
        <video
          ref={videoRef}
          playsInline
          muted
          className="h-full w-full -scale-x-100 object-cover"
        />
        <canvas
          ref={canvasRef}
          className="pointer-events-none absolute inset-0 h-full w-full -scale-x-100 object-cover"
        />

        {cameraActive && (
          <div className="absolute left-3 top-3 inline-flex items-center gap-1.5 rounded-full bg-red-600/90 px-2.5 py-1 text-xs font-medium text-white">
            <span className="h-2 w-2 animate-pulse rounded-full bg-white" />
            Camera Active
          </div>
        )}

        {!cameraActive && (
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-slate-900/90 p-6 text-center text-slate-200">
            <Camera className="h-10 w-10 text-blue-400" />
            <p className="max-w-sm text-sm text-slate-300">
              Activate your camera once for continuous real-time Indian Sign Language recognition. Video stays on your device.
            </p>
            <button
              type="button"
              onClick={startCamera}
              disabled={loadingLandmarker}
              className="rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              {loadingLandmarker ? 'Loading MediaPipe Landmarks...' : 'Start Camera'}
            </button>
          </div>
        )}
      </div>

      {errorMsg && (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 dark:border-red-900/50 dark:bg-red-950/40 dark:text-red-300">
          Camera error: {errorMsg}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          {cameraActive ? (
            <button
              type="button"
              onClick={() => {
                stopCamera();
                resetBuffer();
              }}
              className="inline-flex items-center gap-1.5 rounded-lg bg-red-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-red-700"
            >
              <CameraOff className="h-4 w-4" />
              Stop Camera
            </button>
          ) : (
            <button
              type="button"
              onClick={startCamera}
              disabled={loadingLandmarker}
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-60"
            >
              <Camera className="h-4 w-4" />
              Start Camera
            </button>
          )}

          <button
            type="button"
            onClick={() => updateSettings({ showLandmarks: !showLandmarks })}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            {showLandmarks ? <Eye className="h-4 w-4" /> : <EyeOff className="h-4 w-4" />}
            Landmarks
          </button>
        </div>

        {devices.length > 0 && (
          <select
            aria-label="Select camera"
            value={selectedCameraId}
            onChange={(e) => {
              updateSettings({ selectedCameraId: e.target.value });
              if (cameraActive) {
                stopCamera();
              }
            }}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
          >
            <option value="">Default Camera</option>
            {devices.map((d, i) => (
              <option key={d.deviceId} value={d.deviceId}>
                {d.label || `Camera ${i + 1}`}
              </option>
            ))}
          </select>
        )}
      </div>
    </div>
  );
}
