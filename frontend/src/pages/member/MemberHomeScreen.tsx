import { useCallback, useEffect, useState } from 'react';
import { Flame, QrCode, RefreshCw } from 'lucide-react';
import { api, ApiError, GymPublic, MemberHomeOut, UserSummary } from '../../api/client';
import { hinglish } from '../../locales/hinglish';
import {
  Card,
  ErrorState,
  LoadingState,
  PrimaryButton,
  SecondaryButton,
  StatusPill,
} from '../../components/ui';
import { OnlineJoiningScreen } from './OnlineJoiningScreen';

export function MemberHomeScreen({
  gym,
  user,
  onGoToQr,
  onSubtitleData,
}: {
  gym: GymPublic;
  user: UserSummary;
  onGoToQr: () => void;
  onSubtitleData?: (subtitle: string) => void;
}) {
  const [home, setHome] = useState<MemberHomeOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [renewMode, setRenewMode] = useState(false);

  const loadHome = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getMemberHome();
      setHome(data);
      if (!data.has_active_plan) {
        onSubtitleData?.(hinglish.memberJoin.subtitle);
      } else {
        onSubtitleData?.(
          data.active_membership?.status === 'expiring_soon'
            ? hinglish.memberHome.subtitleExpiring
            : hinglish.memberHome.subtitleActive,
        );
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setLoading(false);
    }
  }, [onSubtitleData]);

  useEffect(() => {
    loadHome();
  }, [loadHome]);

  if (loading && !home) return <LoadingState />;
  if (error && !home) return <ErrorState message={error} onRetry={loadHome} />;
  if (!home) return null;

  // Screen 1 IS Home for non-members / expired members (or when Renew is tapped)
  if (!home.has_active_plan || renewMode) {
    return (
      <OnlineJoiningScreen
        gym={gym}
        user={user}
        nextStartDate={home.next_start_date}
        onCompleted={() => {
          setRenewMode(false);
          loadHome();
        }}
        onBackToLogin={renewMode ? () => setRenewMode(false) : undefined}
      />
    );
  }

  const ms = home.active_membership!;
  const pillLabel =
    ms.days_left === 0
      ? hinglish.memberHome.expiresToday
      : `${ms.days_left} ${hinglish.memberHome.daysLeftSuffix}`;

  return (
    <div className="px-4 pb-24 space-y-4">
      <Card className="space-y-3">
        <div className="flex items-start justify-between gap-2">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-wider text-muted">
              Member #{home.member_number}
            </p>
            <h2 className="text-xl font-extrabold text-text mt-0.5">{ms.plan_name}</h2>
          </div>
          <StatusPill
            label={pillLabel}
            tone={ms.status === 'expiring_soon' ? 'warning' : 'success'}
          />
        </div>

        <div className="text-xs text-muted">
          Validity:{' '}
          <span className="font-semibold text-text">
            {ms.start_date} → {ms.end_date}
          </span>
        </div>

        {ms.pending_paise > 0 && (
          <div className="rounded-card bg-warning/15 border border-warning/30 px-3 py-2 text-xs font-semibold text-warning">
            Pending due: {ms.pending_display}
          </div>
        )}
      </Card>

      <Card className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="h-11 w-11 rounded-card bg-accent/15 text-accent flex items-center justify-center">
            <Flame className="h-6 w-6" />
          </div>
          <div>
            <p className="text-xs text-muted">{hinglish.memberHome.streakLabel}</p>
            <p className="text-lg font-extrabold text-text">
              {home.streak_days} {hinglish.memberHome.streakUnit}
            </p>
          </div>
        </div>
        <StatusPill
          label={home.attended_today ? 'Aaj aaye ✓' : 'Aaj scan baaki'}
          tone={home.attended_today ? 'success' : 'neutral'}
        />
      </Card>

      <PrimaryButton
        type="button"
        onClick={onGoToQr}
        className="flex items-center justify-center gap-2"
      >
        <QrCode className="h-5 w-5" />
        {hinglish.memberHome.scanQrBtn}
      </PrimaryButton>

      <SecondaryButton
        type="button"
        onClick={() => setRenewMode(true)}
        className="w-full flex items-center justify-center gap-2"
      >
        <RefreshCw className="h-4 w-4 text-accent" />
        {hinglish.memberHome.renewBtn}
      </SecondaryButton>
    </div>
  );
}
