import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { VRM, VRMLoaderPlugin, VRMUtils } from '@pixiv/three-vrm';
import { Pause, Play, RotateCcw, User } from 'lucide-react';
import { api } from '../../services/api';
import type { HandShape, MotionClip } from '../../types/loop';

export type AvatarStyle = 'girl' | 'boy';

interface SignAvatarViewerProps {
  glossSequence: string[];
  vrmUrl?: string;
  compact?: boolean;
  defaultAvatar?: AvatarStyle;
}

// Natural relaxed standing pose (arms down at sides, elbows slightly bent)
// In @pixiv/three-vrm normalizedHumanBones: leftUpperArm +Z = down, rightUpperArm -Z = down
const NORMAL_REST_EULER: Record<string, [number, number, number]> = {
  head: [0, 0, 0],
  leftUpperArm: [0.06, 0.0, 1.35],
  leftLowerArm: [0.0, -0.30, 0.0],
  leftHand: [0, 0, 0],
  rightUpperArm: [0.06, 0.0, -1.35],
  rightLowerArm: [0.0, 0.30, 0.0],
  rightHand: [0, 0, 0],
};

// Finger curl amounts (0 = straight, 1.25 = curled) per [thumb, index, middle, ring, little]
const HAND_SHAPE_CURLS: Record<HandShape, [number, number, number, number, number]> = {
  open: [0.0, 0.0, 0.0, 0.0, 0.0],
  flat: [0.15, 0.0, 0.0, 0.0, 0.0],
  point: [0.85, 0.0, 1.25, 1.25, 1.25],
  fist: [0.95, 1.25, 1.25, 1.25, 1.25],
  pinch: [0.55, 0.65, 0.15, 0.15, 0.15],
  thumbsUp: [0.0, 1.25, 1.25, 1.25, 1.25],
  phone: [0.0, 1.25, 1.25, 1.25, 0.0],
};

function applyHandShape(vrm: VRM, side: 'left' | 'right', shape: HandShape | undefined) {
  const curls = HAND_SHAPE_CURLS[shape || 'open'];
  const s = side === 'left' ? 1 : -1;
  const fingers = ['Thumb', 'Index', 'Middle', 'Ring', 'Little'] as const;
  fingers.forEach((f, idx) => {
    const curl = curls[idx];
    const prox = vrm.humanoid?.getNormalizedBoneNode(`${side}${f}Proximal` as never);
    const inter = vrm.humanoid?.getNormalizedBoneNode(`${side}${f}Intermediate` as never);
    if (prox) {
      if (f === 'Thumb') {
        prox.rotation.set(0, s * curl * 0.6, s * curl * 0.35);
      } else {
        prox.rotation.set(0, 0, s * curl);
      }
    }
    if (inter) {
      inter.rotation.set(0, 0, s * curl * 0.85);
    }
  });
}

export function SignAvatarViewer({
  glossSequence,
  vrmUrl,
  compact = false,
  defaultAvatar = 'girl',
}: SignAvatarViewerProps) {
  const mountRef = useRef<HTMLDivElement | null>(null);
  const [avatarStyle, setAvatarStyle] = useState<AvatarStyle>(defaultAvatar);
  const [isPlaying, setIsPlaying] = useState(true);
  const [speed, setSpeed] = useState(1.0);
  const [progressPct, setProgressPct] = useState(0);
  const [elapsedMsState, setElapsedMsState] = useState(0);
  const [totalDurationMs, setTotalDurationMs] = useState(0);
  const [currentClipMs, setCurrentClipMs] = useState(0);
  const [currentGloss, setCurrentGloss] = useState<string | null>(null);
  const [missingGlosses, setMissingGlosses] = useState<string[]>([]);
  const [loadingClips, setLoadingClips] = useState(false);
  const [loadingAvatar, setLoadingAvatar] = useState(true);
  const [avatarError, setAvatarError] = useState<string | null>(null);
  const [hasClips, setHasClips] = useState(false);

  const clipsRef = useRef<MotionClip[]>([]);
  const isPlayingRef = useRef(isPlaying);
  const speedRef = useRef(speed);
  const elapsedRef = useRef(0);

  isPlayingRef.current = isPlaying;
  speedRef.current = speed;

  const resolvedVrmUrl = vrmUrl || `/avatars/${avatarStyle}.vrm`;
  const glossKey = glossSequence.join('|');

  useEffect(() => {
    let cancelled = false;
    async function loadClips() {
      const seq = glossKey ? glossKey.split('|') : [];
      if (!seq.length) {
        clipsRef.current = [];
        setHasClips(false);
        setCurrentGloss(null);
        setMissingGlosses([]);
        setProgressPct(0);
        setElapsedMsState(0);
        setTotalDurationMs(0);
        setCurrentClipMs(0);
        return;
      }
      setLoadingClips(true);
      const loaded: MotionClip[] = [];
      const missing: string[] = [];
      for (const g of seq) {
        try {
          const clip = await api.getMotion(g);
          loaded.push(clip);
        } catch {
          missing.push(g);
        }
      }
      if (!cancelled) {
        clipsRef.current = loaded;
        setHasClips(loaded.length > 0);
        setMissingGlosses(missing);
        elapsedRef.current = 0;
        setProgressPct(0);
        setElapsedMsState(0);
        setTotalDurationMs(loaded.reduce((acc, c) => acc + c.durationMs, 0));
        setCurrentClipMs(loaded[0]?.durationMs ?? 0);
        setIsPlaying(loaded.length > 0);
        setLoadingClips(false);
      }
    }
    loadClips();
    return () => {
      cancelled = true;
    };
  }, [glossKey]);

  useEffect(() => {
    const container = mountRef.current;
    if (!container) return;

    setLoadingAvatar(true);
    setAvatarError(null);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(
      28,
      container.clientWidth / Math.max(container.clientHeight, 1),
      0.1,
      20
    );
    camera.position.set(0, 1.32, 1.15);
    camera.lookAt(0, 1.24, 0);

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setSize(container.clientWidth, container.clientHeight);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    container.appendChild(renderer.domElement);

    const keyLight = new THREE.DirectionalLight(0xffffff, 1.7);
    keyLight.position.set(1.2, 2.2, 2.5);
    const fillLight = new THREE.DirectionalLight(0xf1f5f9, 0.85);
    fillLight.position.set(-1.5, 1.5, 1.5);
    scene.add(keyLight, fillLight, new THREE.AmbientLight(0xffffff, 0.9));

    let vrmInstance: VRM | null = null;
    let baseYaw = 0;
    let disposed = false;

    const loader = new GLTFLoader();
    loader.register((parser) => new VRMLoaderPlugin(parser));
    loader.load(
      resolvedVrmUrl,
      (gltf) => {
        if (disposed) return;
        const vrm = gltf.userData.vrm as VRM | undefined;
        if (!vrm) {
          setAvatarError('Invalid VRM model file');
          setLoadingAvatar(false);
          return;
        }

        VRMUtils.rotateVRM0(vrm);
        baseYaw = vrm.scene.rotation.y;
        if (vrm.humanoid) {
          vrm.humanoid.autoUpdateHumanBones = true;
        }

        // Put character into natural standing rest pose (never T-pose)
        for (const [boneName, rest] of Object.entries(NORMAL_REST_EULER)) {
          const bone = vrm.humanoid?.getNormalizedBoneNode(boneName as never);
          if (bone) bone.rotation.set(rest[0], rest[1], rest[2]);
        }

        scene.add(vrm.scene);
        vrm.update(0);
        vrm.scene.updateMatrixWorld(true);

        // Frame upper body (waist-up) cleanly inside container
        const box = new THREE.Box3().setFromObject(vrm.scene);
        const height = Math.max(box.max.y - box.min.y, 0.5);
        const targetY = box.min.y + height * 0.78;
        const fitHeight = height * 0.55;
        const dist = (fitHeight * 0.5) / Math.tan(THREE.MathUtils.degToRad(camera.fov * 0.5));
        camera.position.set(0, targetY + 0.02, dist * 1.1);
        camera.lookAt(0, targetY, 0);

        vrmInstance = vrm;
        setLoadingAvatar(false);
      },
      undefined,
      (err) => {
        if (disposed) return;
        setAvatarError(err instanceof Error ? err.message : 'Unable to load VRM avatar');
        setLoadingAvatar(false);
      }
    );

    let dragging = false;
    let lastX = 0;
    let dragYaw = 0;
    const onPointerDown = (e: PointerEvent) => {
      dragging = true;
      lastX = e.clientX;
    };
    const onPointerMove = (e: PointerEvent) => {
      if (!dragging || !vrmInstance) return;
      dragYaw += (e.clientX - lastX) * 0.01;
      lastX = e.clientX;
      vrmInstance.scene.rotation.y = baseYaw + dragYaw;
    };
    const onPointerUp = () => {
      dragging = false;
    };
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      camera.position.z = THREE.MathUtils.clamp(camera.position.z + e.deltaY * 0.001, 0.65, 2.5);
    };

    const dom = renderer.domElement;
    dom.addEventListener('pointerdown', onPointerDown);
    window.addEventListener('pointermove', onPointerMove);
    window.addEventListener('pointerup', onPointerUp);
    dom.addEventListener('wheel', onWheel, { passive: false });

    const onResize = () => {
      if (!container) return;
      const w = Math.max(container.clientWidth, 1);
      const h = Math.max(container.clientHeight, 1);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    const resizeObserver = new ResizeObserver(onResize);
    resizeObserver.observe(container);
    window.addEventListener('resize', onResize);

    const qA = new THREE.Quaternion();
    const qB = new THREE.Quaternion();
    const qOut = new THREE.Quaternion();
    const eA = new THREE.Euler();
    const eB = new THREE.Euler();

    let lastTime = performance.now();
    let rafId = 0;
    let uiTick = 0;

    const animate = (now: number) => {
      rafId = requestAnimationFrame(animate);
      const dt = Math.min((now - lastTime) / 1000, 0.1);
      lastTime = now;

      if (vrmInstance) {
        // Natural blinking
        const blinkCycle = (now / 1000) % 4.2;
        vrmInstance.expressionManager?.setValue('blink', blinkCycle > 4.05 ? 1.0 : 0.0);

        const clips = clipsRef.current;
        if (clips.length > 0) {
          const totalMs = Math.max(
            clips.reduce((acc, c) => acc + c.durationMs, 0),
            1
          );
          if (isPlayingRef.current) {
            elapsedRef.current += dt * 1000 * speedRef.current;
            if (elapsedRef.current >= totalMs) {
              elapsedRef.current = 0;
            }
          }

          if (now - uiTick > 80) {
            uiTick = now;
            setProgressPct(Math.round((elapsedRef.current / totalMs) * 100));
            setElapsedMsState(elapsedRef.current);
          }

          let acc = 0;
          let activeClip = clips[0];
          let localT = 0;
          for (const c of clips) {
            if (elapsedRef.current <= acc + c.durationMs) {
              activeClip = c;
              localT = (elapsedRef.current - acc) / c.durationMs;
              break;
            }
            acc += c.durationMs;
          }
          setCurrentGloss(activeClip.gloss);
          setCurrentClipMs(activeClip.durationMs);

          const kfs = activeClip.keyframes;
          let k0 = kfs[0];
          let k1 = kfs[kfs.length - 1];
          for (let i = 0; i < kfs.length - 1; i++) {
            if (localT >= kfs[i].t && localT <= kfs[i + 1].t) {
              k0 = kfs[i];
              k1 = kfs[i + 1];
              break;
            }
          }
          const span = Math.max(k1.t - k0.t, 0.0001);
          const alpha = THREE.MathUtils.smoothstep((localT - k0.t) / span, 0, 1);

          for (const [boneName, rest] of Object.entries(NORMAL_REST_EULER)) {
            const rA = k0.bones[boneName] ?? rest;
            const rB = k1.bones[boneName] ?? rest;
            eA.set(rA[0], rA[1], rA[2]);
            eB.set(rB[0], rB[1], rB[2]);
            qA.setFromEuler(eA);
            qB.setFromEuler(eB);
            qOut.slerpQuaternions(qA, qB, alpha);

            const vrmBone = vrmInstance.humanoid?.getNormalizedBoneNode(boneName as never);
            if (vrmBone) vrmBone.quaternion.copy(qOut);
          }
          applyHandShape(vrmInstance, 'left', k1.leftHandShape || k0.leftHandShape);
          applyHandShape(vrmInstance, 'right', k1.rightHandShape || k0.rightHandShape);
        } else {
          // Normal relaxed standing idle with gentle breathing
          const breath = Math.sin(now * 0.002) * 0.015;
          for (const [boneName, rest] of Object.entries(NORMAL_REST_EULER)) {
            const vrmBone = vrmInstance.humanoid?.getNormalizedBoneNode(boneName as never);
            if (vrmBone) {
              vrmBone.rotation.set(rest[0] + breath, rest[1], rest[2]);
            }
          }
          applyHandShape(vrmInstance, 'left', 'open');
          applyHandShape(vrmInstance, 'right', 'open');
        }

        vrmInstance.update(dt);
      }

      renderer.render(scene, camera);
    };

    rafId = requestAnimationFrame(animate);

    return () => {
      disposed = true;
      cancelAnimationFrame(rafId);
      dom.removeEventListener('pointerdown', onPointerDown);
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerup', onPointerUp);
      dom.removeEventListener('wheel', onWheel);
      resizeObserver.disconnect();
      window.removeEventListener('resize', onResize);
      if (vrmInstance) VRMUtils.deepDispose(vrmInstance.scene);
      renderer.dispose();
      dom.remove();
    };
  }, [resolvedVrmUrl]);

  const handleStart = () => {
    if (!hasClips) return;
    setIsPlaying(true);
  };

  const handlePause = () => {
    setIsPlaying(false);
  };

  const handleReplay = () => {
    if (!hasClips) return;
    elapsedRef.current = 0;
    setProgressPct(0);
    setElapsedMsState(0);
    setIsPlaying(true);
  };

  const formatSec = (ms: number) => `${(ms / 1000).toFixed(1)}s`;

  return (
    <div className="flex flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <div className="flex items-center justify-between border-b border-slate-200 px-3 py-2 text-xs dark:border-slate-800">
        <span className="font-semibold text-slate-800 dark:text-slate-100">
          3D ISL Avatar{' '}
          {currentGloss
            ? `• ${currentGloss.toUpperCase()} (${formatSec(currentClipMs / speed)})`
            : '• Ready'}
        </span>
        <div className="flex items-center gap-1">
          {(['girl', 'boy'] as const).map((g) => (
            <button
              key={g}
              type="button"
              onClick={() => setAvatarStyle(g)}
              className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] font-medium capitalize ${
                avatarStyle === g
                  ? 'bg-blue-600 text-white'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300'
              }`}
            >
              <User className="h-3 w-3" />
              {g === 'girl' ? 'Girl' : 'Boy'}
            </button>
          ))}
        </div>
      </div>

      <div
        className={`relative w-full cursor-grab bg-white active:cursor-grabbing dark:bg-slate-900 ${
          compact ? 'h-64' : 'h-72'
        }`}
      >
        <div ref={mountRef} className="h-full w-full" />
        {loadingAvatar && (
          <div className="pointer-events-none absolute inset-0 flex items-center justify-center bg-white/80 text-xs font-medium text-slate-600 dark:bg-slate-900/80 dark:text-slate-300">
            Loading {avatarStyle} 3D VRM avatar...
          </div>
        )}
        {avatarError && (
          <div className="pointer-events-none absolute inset-0 flex items-center justify-center p-4 text-center text-xs text-red-600">
            {avatarError}
          </div>
        )}
      </div>

      {/* Progress bar & duration readout */}
      <div className="h-1 w-full bg-slate-100 dark:bg-slate-800">
        <div
          className="h-full bg-blue-600 transition-all duration-75"
          style={{ width: `${progressPct}%` }}
        />
      </div>
      {hasClips && (
        <div className="flex items-center justify-between bg-slate-50/80 px-3 py-1 text-[11px] text-slate-600 dark:bg-slate-900 dark:text-slate-400">
          <span>
            Time: <strong>{formatSec(elapsedMsState / speed)}</strong> / <strong>{formatSec(totalDurationMs / speed)}</strong>
          </span>
          <span>
            Sign duration: <strong>{formatSec(currentClipMs)}</strong> (at 1.0x)
          </span>
        </div>
      )}

      {loadingClips && (
        <div className="border-t border-slate-100 px-3 py-1 text-center text-[11px] text-blue-600 dark:border-slate-800 dark:text-blue-400">
          Loading motion clip...
        </div>
      )}

      {missingGlosses.length > 0 && (
        <div className="border-t border-amber-200 bg-amber-50 px-3 py-1.5 text-xs text-amber-800 dark:border-amber-900/50 dark:bg-amber-950/40 dark:text-amber-300">
          No verified 3D motion clip yet for: {missingGlosses.join(', ')} (not fabricated).
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 px-3 py-2 dark:border-slate-800">
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={handleStart}
            disabled={!hasClips || isPlaying}
            className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-45"
          >
            <Play className="h-3.5 w-3.5" />
            Start
          </button>
          <button
            type="button"
            onClick={handlePause}
            disabled={!hasClips || !isPlaying}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-45 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <Pause className="h-3.5 w-3.5" />
            Pause
          </button>
          <button
            type="button"
            onClick={handleReplay}
            disabled={!hasClips}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-45 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Replay
          </button>
        </div>

        <div className="flex items-center gap-1 text-xs">
          {[0.5, 1.0, 1.5].map((r) => (
            <button
              key={r}
              type="button"
              onClick={() => setSpeed(r)}
              className={`rounded px-2 py-0.5 font-medium ${
                speed === r
                  ? 'bg-teal-600 text-white'
                  : 'text-slate-600 hover:bg-slate-200 dark:text-slate-300 dark:hover:bg-slate-800'
              }`}
            >
              {r}x
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
