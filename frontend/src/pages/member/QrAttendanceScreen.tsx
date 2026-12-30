import { useCallback, useEffect, useRef, useState } from 'react';
import jsQR from 'jsqr';
import { AlertTriangle, CheckCircle2, Flame, MapPin } from 'lucide-react';
import { api, ApiError, QrScanOut, StreakOut } from '../../api/client';
import { hinglish } from '../../locales/hinglish';
import {
  Card,
  LoadingState,
  PrimaryButton,
  SecondaryButton,
  StatusPill,
} from '../../components/ui';

export function QrAttendanceScreen() {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const scanningRef = useRef(false);

  const [cameraError, setCameraError] = useState<string | null>(null);
  const [manualToken, setManualToken] = useState('');
  const [streak, setStreak] = useState<StreakOut | null>(null);
  const [scanResult, setScanResult] = useState<QrScanOut | null>(null);
  const [loadingStreak, setLoadingStreak] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadStreak = useCallback(async () => {
    try {
      const s = await api.getMemberStreak();
      setStreak(s);
    } catch {
      // ignore initial streak failure
    } finally {
      setLoadingStreak(false);
    }
  }, []);

  useEffect(() => {
    loadStreak();
  }, [loadStreak]);

  const getCoordinates = (forceDenied = false): Promise<{ lat?: number; lng?: number; denied: boolean }> => {
    if (forceDenied || !navigator.geolocation) {
      return Promise.resolve({ denied: true });
    }
    return new Promise((resolve) => {
      navigator.geolocation.getCurrentPosition(
        (pos) =>
          resolve({
            lat: pos.coords.latitude,
            lng: pos.coords.longitude,
            denied: false,
          }),
        () => resolve({ denied: true }),
        { enableHighAccuracy: true, timeout: 6000, maximumAge: 15000 },
      );
    });
  };

  const submitQr = useCallback(async (qrToken: string, forceLocationDenied = false) => {
    if (!qrToken.trim() || submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      const loc = await getCoordinates(forceLocationDenied);
      const res = await api.scanGateQr({
        qr_token: qrToken.trim(),
        latitude: loc.lat ?? null,
        longitude: loc.lng ?? null,
        location_denied: loc.denied,
      });
      setScanResult(res);
      setStreak(res.streak);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setSubmitting(false);
    }
  }, [submitting]);

  useEffect(() => {
    let stream: MediaStream | null = null;
    let rafId = 0;
    let active = true;

    async function startCamera() {
      if (!navigator.mediaDevices?.getUserMedia) {
        setCameraError(hinglish.memberQr.cameraUnavailable);
        return;
      }
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: 'environment' },
          audio: false,
        });
        if (!active || !videoRef.current) return;
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
        scanningRef.current = true;

        const tick = () => {
          if (!active || !scanningRef.current) return;
          const video = videoRef.current;
          const canvas = canvasRef.current;
          if (video && canvas && video.readyState === video.HAVE_ENOUGH_DATA) {
            canvas.width = video.videoWidth;
            canvas.height = video.videoHeight;
            const ctx = canvas.getContext('2d');
            if (ctx) {
              ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
              const imgData = ctx.getImageData(0, 0, canvas.width, canvas.height);
              const code = jsQR(imgData.data, imgData.width, imgData.height);
              if (code?.data) {
                scanningRef.current = false;
                submitQr(code.data);
                return;
              }
            }
          }
          rafId = window.requestAnimationFrame(tick);
        };
        rafId = window.requestAnimationFrame(tick);
      } catch {
        if (active) setCameraError(hinglish.memberQr.cameraUnavailable);
      }
    }

    startCamera();
    return () => {
      active = false;
      scanningRef.current = false;
      if (rafId) window.cancelAnimationFrame(rafId);
      stream?.getTracks().forEach((t) => t.stop());
    };
  }, [submitQr]);

  const activeStreak = scanResult?.streak ?? streak;

  return (
    <div className="px-4 pb-24 space-y-4">
      {/* Camera Scanner inside Accent Corner Brackets */}
      <Card className="p-3 space-y-3">
        <div className="relative aspect-square w-full overflow-hidden rounded-card bg-bg flex items-center justify-center">
          {!cameraError ? (
            <video
              ref={videoRef}
              playsInline
              muted
              className="h-full w-full object-cover"
            />
          ) : (
            <p className="px-6 text-center text-xs text-muted">{cameraError}</p>
          )}
          <canvas ref={canvasRef} className="hidden" />

          {/* Accent Corner Brackets */}
          <div className="pointer-events-none absolute inset-6">
            <div className="absolute top-0 left-0 h-8 w-8 border-t-4 border-l-4 border-accent rounded-tl-md" />
            <div className="absolute top-0 right-0 h-8 w-8 border-t-4 border-r-4 border-accent rounded-tr-md" />
            <div className="absolute bottom-0 left-0 h-8 w-8 border-b-4 border-l-4 border-accent rounded-bl-md" />
            <div className="absolute bottom-0 right-0 h-8 w-8 border-b-4 border-r-4 border-accent rounded-br-md" />
          </div>
        </div>
        <p className="text-center text-xs text-muted">{hinglish.memberQr.scannerHint}</p>
      </Card>

      {/* Result Banner */}
      {error && (
        <Card className="border-danger/40 bg-danger/10 text-xs font-semibold text-danger">
          {error}
        </Card>
      )}

      {scanResult && (
        <Card
          className={
            scanResult.outcome === 'checked_in' || scanResult.outcome === 'already_checked_in'
              ? 'border-success/40 bg-success/10 space-y-2'
              : 'border-danger/40 bg-danger/10 space-y-2'
          }
        >
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              {scanResult.outcome === 'checked_in' || scanResult.outcome === 'already_checked_in' ? (
                <CheckCircle2 className="h-5 w-5 text-success shrink-0" />
              ) : (
                <AlertTriangle className="h-5 w-5 text-danger shrink-0" />
              )}
              <span className="text-sm font-extrabold text-text">{scanResult.message}</span>
            </div>
            {scanResult.batch && <StatusPill label={scanResult.batch} tone="accent" />}
          </div>
          {scanResult.time_display && (
            <p className="text-xs text-muted">
              Time: <span className="font-semibold text-text">{scanResult.time_display}</span>
            </p>
          )}
        </Card>
      )}

      {/* Streak Card */}
      {loadingStreak && !activeStreak ? (
        <LoadingState />
      ) : (
        activeStreak && (
          <Card className="space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Flame className="h-5 w-5 text-accent" />
                <span className="text-lg font-extrabold text-text">
                  {activeStreak.streak_days} {hinglish.memberQr.streakTitle}
                </span>
              </div>
              {activeStreak.attended_today && activeStreak.today_time_display && (
                <StatusPill
                  label={`${activeStreak.today_time_display} · ${
                    activeStreak.today_batch === 'morning' ? 'Morning' : 'Evening'
                  }`}
                  tone="success"
                />
              )}
            </div>

            <div className="grid grid-cols-7 gap-1.5">
              {activeStreak.week_boxes.map((b) => (
                <div
                  key={b.date_ist}
                  className={`flex flex-col items-center justify-center rounded-card py-2 text-xs font-bold border ${
                    b.attended
                      ? 'bg-accent text-on-accent border-accent'
                      : b.is_weekly_off
                      ? 'bg-surface-2/60 text-muted/60 border-white/5'
                      : b.is_today
                      ? 'bg-surface-2 text-text border-accent/60'
                      : 'bg-surface-2 text-muted border-white/10'
                  }`}
                >
                  <span>{b.label}</span>
                </div>
              ))}
            </div>
          </Card>
        )
      )}

      {/* Manual / Fallback Token Input (for desktop/HTTP camera-less testing) */}
      <Card className="space-y-2.5">
        <label className="block text-xs font-semibold text-muted">
          {hinglish.memberQr.manualFallbackLabel}
        </label>
        <input
          type="text"
          value={manualToken}
          onChange={(e) => setManualToken(e.target.value)}
          placeholder="AGY-GATE-..."
          className="w-full min-h-[48px] rounded-card bg-surface-2 border border-white/10 px-3 font-mono text-xs text-text"
        />
        <div className="grid grid-cols-2 gap-2">
          <PrimaryButton
            type="button"
            disabled={submitting || !manualToken.trim()}
            onClick={() => submitQr(manualToken, false)}
            className="text-xs"
          >
            {hinglish.memberQr.scanNowBtn}
          </PrimaryButton>
          <SecondaryButton
            type="button"
            disabled={submitting || !manualToken.trim()}
            onClick={() => submitQr(manualToken, true)}
            className="text-xs flex items-center justify-center gap-1"
          >
            <MapPin className="h-3.5 w-3.5" />
            {hinglish.memberQr.simulateDeniedBtn}
          </SecondaryButton>
        </div>
      </Card>
    </div>
  );
}
