import { useCallback, useEffect, useState } from 'react';
import { RotateCcw } from 'lucide-react';
import { api, ApiError, OwnerFeesLedgerOut } from '../../api/client';
import { hinglish } from '../../locales/hinglish';
import {
  Card,
  ErrorState,
  ListRow,
  LoadingState,
  SecondaryButton,
  StatusPill,
} from '../../components/ui';

export function OwnerFeesScreen() {
  const [ledger, setLedger] = useState<OwnerFeesLedgerOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reversingId, setReversingId] = useState<string | null>(null);
  const [reason, setReason] = useState('');

  const loadLedger = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getOwnerFeesLedger();
      setLedger(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadLedger();
  }, [loadLedger]);

  const handleReverse = async (paymentId: string) => {
    if (!reason.trim()) return;
    setError(null);
    try {
      await api.reversePayment(paymentId, reason.trim());
      setReversingId(null);
      setReason('');
      await loadLedger();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    }
  };

  if (loading && !ledger) return <LoadingState />;
  if (error && !ledger) return <ErrorState message={error} onRetry={loadLedger} />;
  if (!ledger) return null;

  return (
    <div className="px-4 pb-24 space-y-4">
      <div className="grid grid-cols-2 gap-3">
        <Card>
          <p className="text-[11px] font-bold uppercase tracking-wider text-muted">
            {hinglish.ownerOps.feesCollectedToday}
          </p>
          <p className="mt-1 text-2xl font-extrabold text-accent">
            {ledger.total_collected_display}
          </p>
        </Card>
        <Card>
          <p className="text-[11px] font-bold uppercase tracking-wider text-muted">
            {hinglish.ownerOps.feesPendingTotal}
          </p>
          <p className="mt-1 text-2xl font-extrabold text-warning">
            {ledger.total_pending_display}
          </p>
        </Card>
      </div>

      {error && (
        <Card className="border-danger/30 bg-danger/10 text-xs text-danger font-semibold">
          {error}
        </Card>
      )}

      {ledger.pending_members.length > 0 && (
        <Card className="space-y-2.5">
          <h2 className="text-xs font-bold uppercase tracking-wider text-muted">
            {hinglish.ownerOps.pendingMembersTitle} ({ledger.pending_members.length})
          </h2>
          <div className="space-y-2">
            {ledger.pending_members.map((m) => (
              <ListRow
                key={m.member_id}
                name={`${m.full_name} #${m.member_number}`}
                detail={`${m.current_plan_name ?? ''} · ${m.phone_masked}`}
                pill={{ label: `Due ${m.pending_display}`, tone: 'warning' }}
              />
            ))}
          </div>
        </Card>
      )}

      <Card className="space-y-2.5">
        <h2 className="text-xs font-bold uppercase tracking-wider text-muted">
          {hinglish.ownerOps.ledgerTitle}
        </h2>
        <div className="space-y-2">
          {ledger.payments.map((p) => (
            <div
              key={p.id}
              className="rounded-card bg-surface-2 p-3 space-y-2 border border-white/[0.06]"
            >
              <div className="flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-text">
                    {p.member_name} #{p.member_number}
                  </p>
                  <p className="text-xs text-muted">
                    {p.plan_name} · {p.mode} · {p.paid_date_ist}
                    {p.reversal_reason ? ` · ${p.reversal_reason}` : ''}
                  </p>
                </div>
                <div className="flex flex-col items-end gap-1 shrink-0">
                  <span
                    className={`text-sm font-bold ${
                      p.is_reversal ? 'text-danger' : 'text-accent'
                    }`}
                  >
                    {p.amount_display}
                  </span>
                  {p.is_reversal ? (
                    <StatusPill label={hinglish.receptionFees.reversedLabel} tone="danger" />
                  ) : p.already_reversed ? (
                    <StatusPill label={hinglish.receptionFees.reversedLabel} tone="neutral" />
                  ) : (
                    <button
                      type="button"
                      onClick={() => setReversingId(p.id)}
                      className="min-h-[30px] flex items-center gap-1 rounded-card border border-danger/30 px-2 text-[11px] font-semibold text-danger"
                    >
                      <RotateCcw className="h-3 w-3" />
                      {hinglish.receptionFees.reverseBtn}
                    </button>
                  )}
                </div>
              </div>

              {reversingId === p.id && (
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    placeholder={hinglish.receptionFees.reverseReasonPlaceholder}
                    className="flex-1 min-h-[42px] rounded-card bg-bg border border-white/10 px-2.5 text-xs text-text"
                  />
                  <SecondaryButton
                    type="button"
                    onClick={() => handleReverse(p.id)}
                    className="!min-h-[42px] px-3 text-xs text-danger border-danger/40"
                  >
                    {hinglish.receptionFees.reverseConfirm}
                  </SecondaryButton>
                </div>
              )}
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
