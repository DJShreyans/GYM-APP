import { useCallback, useEffect, useState } from 'react';
import { TrendingUp, UserCheck, UserPlus, RefreshCw } from 'lucide-react';
import { api, ApiError, OwnerDailyReportOut } from '../../api/client';
import { hinglish } from '../../locales/hinglish';
import { Card, ErrorState, LoadingState } from '../../components/ui';

export function RozKiReportScreen({
  onOpenFees,
  onSubtitleData,
}: {
  onOpenFees: () => void;
  onSubtitleData?: (subtitle: string) => void;
}) {
  const [report, setReport] = useState<OwnerDailyReportOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadReport = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getOwnerDailyReport();
      setReport(data);
      onSubtitleData?.(data.date_display);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setLoading(false);
    }
  }, [onSubtitleData]);

  useEffect(() => {
    loadReport();
  }, [loadReport]);

  if (loading && !report) return <LoadingState />;
  if (error && !report) return <ErrorState message={error} onRetry={loadReport} />;
  if (!report) return null;

  const maxCount = Math.max(1, ...report.week_bars.map((b) => b.count));

  return (
    <div className="px-4 pb-24 space-y-4">
      {/* Accent Gradient Hero Card */}
      <div
        className="rounded-card p-5 text-on-accent accent-glow space-y-4"
        style={{
          background:
            'linear-gradient(135deg, var(--accent) 0%, color-mix(in srgb, var(--accent) 72%, #2ED37A) 100%)',
        }}
      >
        <div className="flex items-start justify-between gap-2">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-[0.14em] opacity-80">
              {hinglish.ownerOps.reportAajKiFees}
            </p>
            <p className="mt-1 text-4xl font-extrabold tracking-tight">
              {report.total_fees_display}
            </p>
          </div>
          <button
            type="button"
            onClick={onOpenFees}
            className="rounded-full bg-on-accent/15 px-3 py-1.5 text-xs font-extrabold whitespace-nowrap border border-on-accent/20"
          >
            {hinglish.ownerOps.reportPendingPrefix} {report.pending_display}
          </button>
        </div>

        <div className="grid grid-cols-2 gap-2.5 pt-2 border-t border-on-accent/15">
          <div>
            <p className="text-[11px] font-semibold opacity-75">{hinglish.ownerOps.reportCash}</p>
            <p className="text-lg font-extrabold">{report.cash_display}</p>
          </div>
          <div>
            <p className="text-[11px] font-semibold opacity-75">{hinglish.ownerOps.reportUpi}</p>
            <p className="text-lg font-extrabold">{report.upi_display}</p>
          </div>
        </div>
      </div>

      {/* Three Metric Tiles */}
      <div className="grid grid-cols-3 gap-2.5">
        <Card className="p-3 text-center space-y-1">
          <UserCheck className="h-4 w-4 text-accent mx-auto" />
          <p className="text-2xl font-extrabold text-text">{report.aaj_aaye}</p>
          <p className="text-[11px] text-muted">{hinglish.ownerOps.reportAajAaye}</p>
        </Card>
        <Card className="p-3 text-center space-y-1">
          <UserPlus className="h-4 w-4 text-success mx-auto" />
          <p className="text-2xl font-extrabold text-text">{report.naye_member}</p>
          <p className="text-[11px] text-muted">{hinglish.ownerOps.reportNayeMember}</p>
        </Card>
        <Card className="p-3 text-center space-y-1">
          <RefreshCw className="h-4 w-4 text-info mx-auto" />
          <p className="text-2xl font-extrabold text-text">{report.renewals}</p>
          <p className="text-[11px] text-muted">{hinglish.ownerOps.reportRenewals}</p>
        </Card>
      </div>

      {/* Weekly Attendance Bar Chart */}
      <Card className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-text">{hinglish.ownerOps.reportWeekTitle}</h2>
          <TrendingUp className="h-4 w-4 text-accent" />
        </div>

        <div className="grid grid-cols-7 gap-2 items-end h-36 pt-4">
          {report.week_bars.map((b) => {
            const pct = b.count > 0 ? Math.max(12, Math.round((b.count / maxCount) * 100)) : 4;
            return (
              <div key={b.date_ist} className="flex flex-col items-center justify-end h-full gap-1.5">
                <span
                  className={`text-[10px] font-bold ${
                    b.is_today ? 'text-accent' : 'text-muted'
                  }`}
                >
                  {b.count > 0 ? b.count : b.is_weekly_off ? 'OFF' : '0'}
                </span>
                <div className="w-full flex-1 flex items-end">
                  <div
                    className={`w-full rounded-t-md transition-all ${
                      b.is_today
                        ? 'bg-accent'
                        : b.is_weekly_off
                        ? 'bg-surface-2/40'
                        : 'bg-surface-2'
                    }`}
                    style={{ height: `${pct}%` }}
                  />
                </div>
                <span
                  className={`text-[11px] font-bold ${
                    b.is_today ? 'text-accent' : 'text-muted'
                  }`}
                >
                  {b.label}
                </span>
              </div>
            );
          })}
        </div>

        <p className="text-xs font-semibold text-muted border-t border-white/[0.08] pt-3">
          {report.trend_caption}
        </p>
      </Card>
    </div>
  );
}
