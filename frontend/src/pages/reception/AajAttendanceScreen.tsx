import { useCallback, useEffect, useState } from 'react';
import { Check, Search, UserCheck } from 'lucide-react';
import {
  api,
  ApiError,
  MemberSearchItem,
  TodayAttendanceOut,
} from '../../api/client';
import { hinglish } from '../../locales/hinglish';
import {
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
  PrimaryButton,
  SecondaryButton,
  StatusPill,
} from '../../components/ui';

type FilterMode = 'all' | 'morning' | 'evening' | 'trainer';

export function AajAttendanceScreen({
  onSubtitleData,
}: {
  onSubtitleData?: (subtitle: string) => void;
}) {
  const [filter, setFilter] = useState<FilterMode>('all');
  const [data, setData] = useState<TodayAttendanceOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [manualOpen, setManualOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [searchResults, setSearchResults] = useState<MemberSearchItem[]>([]);
  const [searching, setSearching] = useState(false);
  const [manualFeedback, setManualFeedback] = useState<string | null>(null);

  const loadAttendance = useCallback(
    async (silent = false) => {
      if (!silent) setLoading(true);
      try {
        const res = await api.getReceptionAttendanceToday({
          batch: filter === 'morning' || filter === 'evening' ? filter : undefined,
          trainerOnly: filter === 'trainer',
        });
        setData(res);
        setError(null);
        onSubtitleData?.(`${res.date_display} · ${hinglish.receptionAaj.opensAt} ${res.opening_time_display}`);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
      } finally {
        if (!silent) setLoading(false);
      }
    },
    [filter, onSubtitleData],
  );

  useEffect(() => {
    loadAttendance(false);
    // Auto-refresh every 5 seconds so new gate QR scans appear without manual reload
    const id = window.setInterval(() => {
      if (document.visibilityState === 'visible') {
        loadAttendance(true);
      }
    }, 5000);
    return () => window.clearInterval(id);
  }, [loadAttendance]);

  useEffect(() => {
    if (!manualOpen) return;
    const t = window.setTimeout(async () => {
      setSearching(true);
      try {
        const list = await api.searchMembers(query);
        setSearchResults(list);
      } catch {
        setSearchResults([]);
      } finally {
        setSearching(false);
      }
    }, 200);
    return () => window.clearTimeout(t);
  }, [query, manualOpen]);

  const handleManualMark = async (member: MemberSearchItem) => {
    setManualFeedback(null);
    try {
      const res = await api.markManualAttendance(member.member_id);
      setManualFeedback(
        res.already_marked
          ? `${member.full_name}: ${hinglish.receptionAaj.alreadyMarked}`
          : `${member.full_name}: ${hinglish.receptionAaj.markedSuccess}`,
      );
      await loadAttendance(true);
    } catch (err) {
      setManualFeedback(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    }
  };

  if (loading && !data) return <LoadingState />;
  if (error && !data) return <ErrorState message={error} onRetry={() => loadAttendance(false)} />;
  if (!data) return null;

  return (
    <div className="px-4 pb-24 space-y-4">
      {/* Summary Hero Card */}
      <Card className="space-y-3">
        <div className="flex items-start justify-between gap-2">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-muted">
              {hinglish.receptionAaj.aajAaye}
            </p>
            <p className="text-4xl font-extrabold tracking-tight text-accent mt-0.5">
              {data.total_count}
            </p>
          </div>
          <SecondaryButton
            type="button"
            onClick={() => {
              setManualOpen((v) => !v);
              setManualFeedback(null);
            }}
            className="flex items-center gap-1.5 text-xs px-3"
          >
            <UserCheck className="h-4 w-4 text-accent" />
            {hinglish.receptionAaj.markManualBtn}
          </SecondaryButton>
        </div>

        <div className="grid grid-cols-2 gap-2.5 pt-2 border-t border-white/[0.08]">
          <div className="rounded-card bg-surface-2 px-3 py-2">
            <span className="text-[11px] text-muted">{hinglish.receptionAaj.morning}</span>
            <p className="text-lg font-bold text-text">{data.morning_count}</p>
          </div>
          <div className="rounded-card bg-surface-2 px-3 py-2">
            <span className="text-[11px] text-muted">{hinglish.receptionAaj.evening}</span>
            <p className="text-lg font-bold text-text">{data.evening_count}</p>
          </div>
        </div>
      </Card>

      {/* Manual Attendance Panel */}
      {manualOpen && (
        <Card className="space-y-3 border-accent/30">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-text">{hinglish.receptionAaj.manualTitle}</h2>
            <button
              type="button"
              onClick={() => setManualOpen(false)}
              className="text-xs font-semibold text-muted min-h-[36px] px-2"
            >
              ✕
            </button>
          </div>

          <div className="flex items-center rounded-card bg-surface-2 border border-white/10 px-3">
            <Search className="h-4 w-4 text-muted shrink-0" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={hinglish.receptionAaj.searchPlaceholder}
              className="w-full min-h-[48px] bg-transparent px-2.5 text-sm text-text outline-none placeholder:text-muted/60"
            />
          </div>

          {manualFeedback && (
            <div className="rounded-card bg-accent/15 border border-accent/30 px-3 py-2 text-xs font-semibold text-accent">
              {manualFeedback}
            </div>
          )}

          {searching ? (
            <p className="text-xs text-muted">{hinglish.common.loading}</p>
          ) : (
            <div className="space-y-2 max-h-60 overflow-y-auto">
              {searchResults.slice(0, 8).map((m) => (
                <div
                  key={m.member_id}
                  className="flex items-center justify-between gap-2 rounded-card bg-surface-2 px-3 py-2"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-text">{m.full_name}</p>
                    <p className="text-xs text-muted">
                      #{m.member_number} · {m.status_label}
                    </p>
                  </div>
                  <PrimaryButton
                    type="button"
                    onClick={() => handleManualMark(m)}
                    className="!w-auto px-3 py-2 text-xs shrink-0"
                  >
                    <span className="flex items-center gap-1">
                      <Check className="h-3.5 w-3.5" />
                      {hinglish.receptionAaj.markCta}
                    </span>
                  </PrimaryButton>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}

      {/* Expired Member Gate Scan Alerts */}
      {data.expired_alerts && data.expired_alerts.length > 0 && (
        <Card className="border-danger/40 bg-danger/10 space-y-2">
          <p className="text-xs font-bold uppercase tracking-wider text-danger">
            {hinglish.receptionAaj.expiredAlertTitle} ({data.expired_alerts.length})
          </p>
          {data.expired_alerts.map((al) => (
            <div
              key={al.id}
              className="flex items-center justify-between text-xs text-text bg-bg/50 rounded-card px-3 py-2"
            >
              <span className="font-semibold">
                {al.member_name} #{al.member_number}
              </span>
              <span className="text-danger font-semibold">
                {hinglish.receptionAaj.expiredAlertDetail} {al.time_display}
              </span>
            </div>
          ))}
        </Card>
      )}

      {/* Filter Chips */}
      <div className="flex gap-2 overflow-x-auto pb-1">
        {(
          [
            ['all', hinglish.receptionAaj.allFilter],
            ['morning', hinglish.receptionAaj.morning],
            ['evening', hinglish.receptionAaj.evening],
            ['trainer', hinglish.receptionAaj.trainerFilter],
          ] as [FilterMode, string][]
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setFilter(key)}
            className={`min-h-[40px] shrink-0 rounded-full px-3.5 text-xs font-bold transition ${
              filter === key
                ? 'bg-accent text-on-accent'
                : 'bg-surface-2 text-muted border border-white/10'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* Attendance List */}
      {data.rows.length === 0 ? (
        <EmptyState message={hinglish.receptionAaj.empty} />
      ) : (
        <div className="space-y-2">
          {data.rows.map((r) => {
            const sourceStr =
              r.source === 'manual'
                ? `${hinglish.receptionAaj.manualPrefix} · ${r.time_display}${
                    r.marked_by_name ? ` · ${r.marked_by_name}` : ''
                  }`
                : `${hinglish.receptionAaj.qrPrefix} · ${r.time_display}`;
            return (
              <div
                key={r.id}
                className="flex items-center justify-between gap-2 rounded-card bg-surface border border-white/[0.08] px-3.5 py-3"
              >
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-text">
                    {r.member_name}{' '}
                    <span className="text-xs font-normal text-muted">#{r.member_number}</span>
                  </p>
                  <p className="truncate text-xs text-muted">{sourceStr}</p>
                </div>
                <div className="flex items-center gap-1.5 shrink-0">
                  {r.has_personal_trainer && (
                    <StatusPill label={hinglish.receptionAaj.trainerPill} tone="info" />
                  )}
                  <StatusPill
                    label={
                      r.batch === 'morning'
                        ? hinglish.receptionAaj.morning
                        : hinglish.receptionAaj.evening
                    }
                    tone={r.batch === 'morning' ? 'accent' : 'neutral'}
                  />
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
