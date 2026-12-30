import { useCallback, useEffect, useState } from 'react';
import { ExternalLink, Send } from 'lucide-react';
import { api, ApiError, ReminderSendOut, RenewalItem, RenewalListOut } from '../../api/client';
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

export function RenewalListScreen({
  onSubtitleData,
}: {
  onSubtitleData?: (subtitle: string) => void;
}) {
  const [tab, setTab] = useState<'upcoming' | 'lapsed'>('upcoming');
  const [data, setData] = useState<RenewalListOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastSent, setLastSent] = useState<ReminderSendOut | null>(null);

  // Tap-through WhatsApp queue state
  const [queue, setQueue] = useState<RenewalItem[]>([]);
  const [queueIndex, setQueueIndex] = useState(0);

  const loadRenewals = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getRenewals(tab);
      setData(res);
      onSubtitleData?.(
        `${hinglish.receptionRenewal.subtitlePrefix} ${res.upcoming_count} ${hinglish.receptionRenewal.membersUnit}`,
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setLoading(false);
    }
  }, [tab, onSubtitleData]);

  useEffect(() => {
    loadRenewals();
  }, [loadRenewals]);

  const handleSendOne = async (item: RenewalItem) => {
    setError(null);
    try {
      const res = await api.sendRenewalReminder(item.member_id);
      setLastSent(res);
      await loadRenewals();
      return res;
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
      return null;
    }
  };

  const startTapThroughQueue = () => {
    if (!data) return;
    const pending = data.items.filter((i) => !i.reminded_today);
    if (pending.length === 0) return;
    setQueue(pending);
    setQueueIndex(0);
  };

  const currentQueueItem = queue[queueIndex] ?? null;

  const advanceQueueWithSend = async () => {
    if (!currentQueueItem) return;
    const res = await handleSendOne(currentQueueItem);
    if (res?.whatsapp_url) {
      window.open(res.whatsapp_url, '_blank', 'noopener,noreferrer');
    }
    if (queueIndex + 1 < queue.length) {
      setQueueIndex((i) => i + 1);
    } else {
      setQueue([]);
      setQueueIndex(0);
    }
  };

  if (loading && !data) return <LoadingState />;
  if (error && !data) return <ErrorState message={error} onRetry={loadRenewals} />;
  if (!data) return null;

  const unremindedCount = data.items.filter((i) => !i.reminded_today).length;

  return (
    <div className="px-4 pb-24 space-y-4">
      {/* Segment Tabs */}
      <div className="grid grid-cols-2 gap-2 rounded-card bg-surface p-1 border border-white/[0.08]">
        <button
          type="button"
          onClick={() => setTab('upcoming')}
          className={`min-h-[44px] rounded-[10px] text-xs font-bold transition ${
            tab === 'upcoming' ? 'bg-accent text-on-accent' : 'text-muted'
          }`}
        >
          {hinglish.receptionRenewal.tabUpcoming} ({data.upcoming_count})
        </button>
        <button
          type="button"
          onClick={() => setTab('lapsed')}
          className={`min-h-[44px] rounded-[10px] text-xs font-bold transition ${
            tab === 'lapsed' ? 'bg-accent text-on-accent' : 'text-muted'
          }`}
        >
          {hinglish.receptionRenewal.tabLapsed} ({data.lapsed_count})
        </button>
      </div>

      {unremindedCount > 0 && (
        <PrimaryButton type="button" onClick={startTapThroughQueue}>
          <span className="flex items-center justify-center gap-2">
            <Send className="h-4 w-4" />
            {hinglish.receptionRenewal.sendAllBtn} ({unremindedCount})
          </span>
        </PrimaryButton>
      )}

      {/* Tap-through WhatsApp Queue Card */}
      {currentQueueItem && (
        <Card className="border-accent/40 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-accent">
              {hinglish.receptionRenewal.queueHeader} ({queueIndex + 1}/{queue.length})
            </span>
            <button
              type="button"
              onClick={() => setQueue([])}
              className="text-xs font-semibold text-muted"
            >
              {hinglish.receptionRenewal.closeQueue}
            </button>
          </div>
          <div>
            <p className="text-sm font-bold text-text">{currentQueueItem.full_name}</p>
            <p className="text-xs text-muted">
              {currentQueueItem.phone_masked} · {currentQueueItem.plan_name} ·{' '}
              {currentQueueItem.pill_label}
            </p>
          </div>
          <div className="flex gap-2">
            <PrimaryButton type="button" onClick={advanceQueueWithSend} className="flex-1">
              {hinglish.receptionRenewal.openWhatsappCta}
            </PrimaryButton>
            <SecondaryButton
              type="button"
              onClick={() => {
                if (queueIndex + 1 < queue.length) setQueueIndex((i) => i + 1);
                else setQueue([]);
              }}
            >
              {hinglish.receptionRenewal.skipBtn}
            </SecondaryButton>
          </div>
        </Card>
      )}

      {lastSent && lastSent.whatsapp_url && !currentQueueItem && (
        <Card className="border-success/30 bg-success/10 space-y-2">
          <p className="text-xs font-semibold text-success">
            {lastSent.member_name} — {hinglish.receptionRenewal.remindedToday}
          </p>
          <a
            href={lastSent.whatsapp_url}
            target="_blank"
            rel="noreferrer"
            className="min-h-[42px] flex items-center justify-center gap-2 rounded-card bg-success text-on-accent text-xs font-bold"
          >
            <ExternalLink className="h-4 w-4" />
            WhatsApp
          </a>
        </Card>
      )}

      {data.items.length === 0 ? (
        <EmptyState
          message={
            tab === 'upcoming'
              ? hinglish.receptionRenewal.emptyUpcoming
              : hinglish.receptionRenewal.emptyLapsed
          }
        />
      ) : (
        <div className="space-y-2">
          {data.items.map((item) => {
            const tone =
              item.pill_tone === 'danger'
                ? 'danger'
                : item.pill_tone === 'warning'
                ? 'warning'
                : item.pill_tone === 'warning_amber'
                ? 'amber'
                : 'neutral';
            return (
              <div
                key={item.membership_id}
                className="rounded-card bg-surface border border-white/[0.08] p-3.5 flex items-center justify-between gap-3"
              >
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-text">
                    {item.full_name}{' '}
                    <span className="text-xs font-normal text-muted">#{item.member_number}</span>
                  </p>
                  <p className="text-xs text-muted">
                    {item.plan_name} · {item.end_date}
                  </p>
                </div>

                <div className="flex flex-col items-end gap-1.5 shrink-0">
                  <StatusPill label={item.pill_label} tone={tone} />
                  {item.reminded_today ? (
                    <span className="text-[11px] font-semibold text-success">
                      {hinglish.receptionRenewal.remindedToday}
                    </span>
                  ) : (
                    <button
                      type="button"
                      onClick={() => handleSendOne(item)}
                      className="min-h-[34px] rounded-card bg-surface-2 border border-white/10 px-2.5 text-[11px] font-bold text-accent"
                    >
                      {hinglish.receptionRenewal.sendOneBtn}
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
