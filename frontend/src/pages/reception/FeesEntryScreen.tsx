import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, ExternalLink, RotateCcw, Search } from 'lucide-react';
import {
  api,
  ApiError,
  MemberSearchItem,
  PaymentRecord,
  PlanPublic,
} from '../../api/client';
import { hinglish } from '../../locales/hinglish';
import {
  Card,
  PrimaryButton,
  SecondaryButton,
  StatusPill,
} from '../../components/ui';

function addMonthsClampedIso(startIso: string, months: number): string {
  const [y, m, d] = startIso.split('-').map(Number);
  const totalMonths = y * 12 + (m - 1) + months;
  const targetYear = Math.floor(totalMonths / 12);
  const targetMonth = (totalMonths % 12) + 1;
  const lastDay = new Date(targetYear, targetMonth, 0).getDate();
  const clampedDay = Math.min(d, lastDay);
  const end = new Date(targetYear, targetMonth - 1, clampedDay - 1);
  const yyyy = end.getFullYear();
  const mm = String(end.getMonth() + 1).padStart(2, '0');
  const dd = String(end.getDate()).padStart(2, '0');
  return `${yyyy}-${mm}-${dd}`;
}

function makeIdempotencyKey(): string {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return crypto.randomUUID();
  }
  return `pay-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export function FeesEntryScreen({
  plans,
  initialMemberId,
}: {
  plans: PlanPublic[];
  initialMemberId?: string | null;
}) {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<MemberSearchItem[]>([]);
  const [selected, setSelected] = useState<MemberSearchItem | null>(null);
  const [payTarget, setPayTarget] = useState<'new_plan' | 'dues'>('new_plan');

  const defaultPlan = plans.find((p) => p.is_default_selected) ?? plans[0] ?? null;
  const [selectedPlanId, setSelectedPlanId] = useState<string>(defaultPlan?.id ?? '');
  const [amountRupees, setAmountRupees] = useState<string>(
    defaultPlan ? String(Math.round(defaultPlan.price_paise / 100)) : '',
  );
  const [mode, setMode] = useState<'cash' | 'upi_counter'>('cash');
  const [upiConfirmed, setUpiConfirmed] = useState(false);
  const [upiRef, setUpiRef] = useState('');
  const [idempotencyKey, setIdempotencyKey] = useState<string>(makeIdempotencyKey);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [lastPayment, setLastPayment] = useState<PaymentRecord | null>(null);
  const [recentPayments, setRecentPayments] = useState<PaymentRecord[]>([]);

  const [reversingId, setReversingId] = useState<string | null>(null);
  const [reverseReason, setReverseReason] = useState('');

  const loadRecentPayments = useCallback(async () => {
    try {
      const list = await api.getRecentPayments();
      setRecentPayments(list);
    } catch {
      // ignore if offline
    }
  }, []);

  useEffect(() => {
    loadRecentPayments();
  }, [loadRecentPayments]);

  const runSearch = useCallback(async (q: string) => {
    setSearchError(null);
    try {
      const list = await api.searchMembers(q);
      setResults(list);
      if (initialMemberId && !q) {
        const hit = list.find((m) => m.member_id === initialMemberId);
        if (hit) selectMember(hit);
      }
    } catch (err) {
      setSearchError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    }
  }, [initialMemberId]);

  useEffect(() => {
    const t = window.setTimeout(() => {
      runSearch(query);
    }, 180);
    return () => window.clearTimeout(t);
  }, [query, runSearch]);

  const selectMember = (m: MemberSearchItem) => {
    setSelected(m);
    setLastPayment(null);
    setError(null);
    setIdempotencyKey(makeIdempotencyKey());
    if (m.pending_paise > 0 && m.active_membership_id) {
      setPayTarget('dues');
      setAmountRupees(String(Math.round(m.pending_paise / 100)));
    } else {
      setPayTarget('new_plan');
      const p = plans.find((x) => x.id === selectedPlanId) ?? defaultPlan;
      if (p) {
        setSelectedPlanId(p.id);
        setAmountRupees(String(Math.round(p.price_paise / 100)));
      }
    }
  };

  const handlePlanChange = (p: PlanPublic) => {
    setPayTarget('new_plan');
    setSelectedPlanId(p.id);
    setAmountRupees(String(Math.round(p.price_paise / 100)));
    setIdempotencyKey(makeIdempotencyKey());
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || submitting) return;
    setError(null);
    setSubmitting(true);
    try {
      const amountPaise = Math.round(Number(amountRupees) * 100);
      const res = await api.recordFeePayment({
        member_id: selected.member_id,
        plan_id: payTarget === 'new_plan' ? selectedPlanId : null,
        membership_id: payTarget === 'dues' ? selected.active_membership_id : null,
        amount_paise: amountPaise,
        mode,
        upi_confirmed: mode === 'upi_counter' ? upiConfirmed : false,
        upi_ref: mode === 'upi_counter' && upiRef.trim() ? upiRef.trim() : undefined,
        idempotency_key: idempotencyKey,
      });
      setLastPayment(res);
      setRecentPayments((prev) => [res, ...prev.filter((p) => p.id !== res.id)]);
      // Refresh member card & prepare fresh key for next payment
      const refreshed = await api.searchMembers(String(selected.member_number));
      const updated = refreshed.find((m) => m.member_id === selected.member_id);
      if (updated) setSelected(updated);
      setUpiRef('');
      setUpiConfirmed(false);
      setIdempotencyKey(makeIdempotencyKey());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setSubmitting(false);
    }
  };

  const handleReverse = async (paymentId: string) => {
    if (!reverseReason.trim()) return;
    setError(null);
    try {
      const rev = await api.reversePayment(paymentId, reverseReason.trim());
      setRecentPayments((prev) => [
        rev,
        ...prev.map((p) => (p.id === paymentId ? { ...p, already_reversed: true } : p)),
      ]);
      setReversingId(null);
      setReverseReason('');
      if (selected) {
        const refreshed = await api.searchMembers(String(selected.member_number));
        const updated = refreshed.find((m) => m.member_id === selected.member_id);
        if (updated) setSelected(updated);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    }
  };

  const chosenPlan = plans.find((p) => p.id === selectedPlanId) ?? defaultPlan;
  const computedValidity =
    selected && chosenPlan && payTarget === 'new_plan'
      ? `${selected.next_start_date} → ${addMonthsClampedIso(selected.next_start_date, chosenPlan.duration_months)}`
      : null;

  return (
    <div className="px-4 pb-24 space-y-4">
      {/* Member Search */}
      <div className="flex items-center rounded-card bg-surface border border-white/10 focus-within:border-accent px-3">
        <Search className="h-4 w-4 text-muted shrink-0" />
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={hinglish.receptionFees.searchPlaceholder}
          className="w-full min-h-[48px] bg-transparent px-2.5 text-sm text-text outline-none placeholder:text-muted/60"
        />
      </div>

      {/* Quick Search Matches */}
      {searchError && (
        <Card className="border-danger/30 bg-danger/10 text-xs text-danger font-semibold">
          {searchError}
        </Card>
      )}
      {query.trim().length > 0 && results.length === 0 && !searchError && (
        <Card className="text-xs text-muted text-center py-4">
          Koi member nahi mila. Naya walk-in jodne ke liye More tab kholein.
        </Card>
      )}
      {(!selected || query.trim().length > 0) && results.length > 0 && (
        <div className="space-y-1.5 max-h-56 overflow-y-auto">
          {results.slice(0, 6).map((m) => (
            <button
              key={m.member_id}
              type="button"
              onClick={() => {
                selectMember(m);
                setQuery('');
              }}
              className="w-full min-h-[52px] flex items-center justify-between gap-2 rounded-card bg-surface border border-white/[0.08] px-3.5 py-2 text-left active:bg-surface-2"
            >
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold text-text">{m.full_name}</p>
                <p className="text-xs text-muted">
                  {m.phone_masked} · {hinglish.receptionFees.memberPrefix}
                  {m.member_number}
                </p>
              </div>
              <StatusPill
                label={
                  m.pending_paise > 0
                    ? `Due ${m.pending_display}`
                    : m.status_label
                }
                tone={
                  m.pending_paise > 0 || m.status_code === 'expired'
                    ? 'danger'
                    : m.status_code === 'expiring_soon'
                    ? 'warning'
                    : 'success'
                }
              />
            </button>
          ))}
        </div>
      )}

      {/* Selected Member Card + Payment Form */}
      {selected && (
        <Card className="space-y-4">
          <div className="flex items-start justify-between gap-2">
            <div>
              <h2 className="text-base font-bold text-text">{selected.full_name}</h2>
              <p className="text-xs text-muted">
                {selected.phone_masked} · {hinglish.receptionFees.memberPrefix}
                {selected.member_number}
              </p>
            </div>
            <StatusPill
              label={selected.status_label}
              tone={
                selected.status_code === 'expired'
                  ? 'danger'
                  : selected.status_code === 'expiring_soon'
                  ? 'warning'
                  : 'success'
              }
            />
          </div>

          {selected.pending_paise > 0 && selected.active_membership_id && (
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => {
                  setPayTarget('dues');
                  setAmountRupees(String(Math.round(selected.pending_paise / 100)));
                }}
                className={`flex-1 min-h-[44px] rounded-card px-3 text-xs font-bold border ${
                  payTarget === 'dues'
                    ? 'bg-accent text-on-accent border-accent'
                    : 'bg-surface-2 text-text border-white/10'
                }`}
              >
                {hinglish.receptionFees.payDuesMode} ({selected.pending_display})
              </button>
              <button
                type="button"
                onClick={() => {
                  setPayTarget('new_plan');
                  if (chosenPlan) {
                    setAmountRupees(String(Math.round(chosenPlan.price_paise / 100)));
                  }
                }}
                className={`flex-1 min-h-[44px] rounded-card px-3 text-xs font-bold border ${
                  payTarget === 'new_plan'
                    ? 'bg-accent text-on-accent border-accent'
                    : 'bg-surface-2 text-text border-white/10'
                }`}
              >
                {hinglish.receptionFees.newPlanMode}
              </button>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-3.5">
            {payTarget === 'new_plan' && (
              <>
                <div className="grid grid-cols-3 gap-2">
                  {plans.map((p) => {
                    const active = p.id === selectedPlanId;
                    return (
                      <button
                        key={p.id}
                        type="button"
                        onClick={() => handlePlanChange(p)}
                        className={`min-h-[56px] rounded-card border p-2 text-center transition ${
                          active
                            ? 'bg-accent/15 border-accent text-accent'
                            : 'bg-surface-2 border-white/10 text-text'
                        }`}
                      >
                        <div className="text-xs font-bold">{p.name}</div>
                        <div className="text-xs font-semibold mt-0.5">{p.price_display}</div>
                      </button>
                    );
                  })}
                </div>
                {computedValidity && (
                  <p className="text-xs text-muted">
                    {hinglish.receptionFees.validityLabel}:{' '}
                    <span className="font-semibold text-text">{computedValidity}</span>
                  </p>
                )}
              </>
            )}

            <div>
              <label className="block text-xs text-muted mb-1">
                {hinglish.receptionFees.amountLabel}
              </label>
              <input
                type="number"
                min={1}
                step={1}
                value={amountRupees}
                onChange={(e) => setAmountRupees(e.target.value)}
                className="w-full min-h-[48px] rounded-card bg-surface-2 border border-white/10 px-3 text-base font-bold text-text"
                required
              />
            </div>

            <div>
              <span className="block text-xs text-muted mb-1.5">
                {hinglish.receptionFees.paymentMode}
              </span>
              <div className="grid grid-cols-2 gap-2">
                {(['cash', 'upi_counter'] as const).map((mKey) => (
                  <button
                    key={mKey}
                    type="button"
                    onClick={() => setMode(mKey)}
                    className={`min-h-[48px] rounded-card border text-sm font-bold ${
                      mode === mKey
                        ? 'bg-accent text-on-accent border-accent'
                        : 'bg-surface-2 text-text border-white/10'
                    }`}
                  >
                    {mKey === 'cash' ? hinglish.receptionFees.cash : hinglish.receptionFees.upi}
                  </button>
                ))}
              </div>
            </div>

            {mode === 'upi_counter' && (
              <div className="space-y-2.5 rounded-card bg-surface-2 p-3 border border-white/[0.06]">
                <label className="flex items-center gap-2.5 min-h-[40px] cursor-pointer text-xs font-semibold text-text">
                  <input
                    type="checkbox"
                    checked={upiConfirmed}
                    onChange={(e) => setUpiConfirmed(e.target.checked)}
                    className="h-5 w-5 accent-[var(--accent)]"
                  />
                  <span>{hinglish.receptionFees.upiConfirmedLabel}</span>
                </label>
                <input
                  type="text"
                  value={upiRef}
                  onChange={(e) => setUpiRef(e.target.value)}
                  placeholder={hinglish.receptionFees.upiRefPlaceholder}
                  className="w-full min-h-[44px] rounded-card bg-bg border border-white/10 px-3 text-xs text-text"
                />
              </div>
            )}

            {error && (
              <div className="rounded-card bg-danger/10 border border-danger/30 px-3 py-2 text-xs font-semibold text-danger">
                {error}
              </div>
            )}

            <PrimaryButton
              type="submit"
              disabled={submitting || (mode === 'upi_counter' && !upiConfirmed)}
            >
              {submitting ? hinglish.receptionFees.savingCta : hinglish.receptionFees.submitCta}
            </PrimaryButton>
          </form>
        </Card>
      )}

      {/* Last Payment Success + WhatsApp Receipt */}
      {lastPayment && (
        <Card className="border-success/40 bg-success/10 space-y-2.5">
          <div className="flex items-center gap-2 text-success font-bold text-sm">
            <CheckCircle2 className="h-5 w-5" />
            <span>
              {hinglish.receptionFees.savedBanner} ({lastPayment.amount_display})
            </span>
          </div>
          {lastPayment.pending_paise > 0 && (
            <p className="text-xs text-text">
              {hinglish.receptionFees.pendingDueLabel} {lastPayment.pending_display}
            </p>
          )}
          {lastPayment.whatsapp_receipt_url && (
            <a
              href={lastPayment.whatsapp_receipt_url}
              target="_blank"
              rel="noreferrer"
              className="min-h-[44px] w-full flex items-center justify-center gap-2 rounded-card bg-success text-on-accent text-xs font-bold"
            >
              <ExternalLink className="h-4 w-4" />
              {hinglish.receptionFees.whatsappReceiptBtn}
            </a>
          )}
        </Card>
      )}

      {/* Recent Payments in Session with Reversal */}
      {recentPayments.length > 0 && (
        <Card className="space-y-2.5">
          <h3 className="text-xs font-bold uppercase tracking-wider text-muted">
            {hinglish.receptionFees.recentPayments}
          </h3>
          {recentPayments.map((p) => (
            <div
              key={p.id}
              className="rounded-card bg-surface-2 p-3 space-y-2 border border-white/[0.06]"
            >
              <div className="flex items-center justify-between gap-2">
                <div>
                  <p className="text-sm font-semibold text-text">
                    {p.member_name} #{p.member_number}
                  </p>
                  <p className="text-xs text-muted">
                    {p.plan_name} · {p.mode.toUpperCase()} · {p.amount_display}
                  </p>
                </div>
                {p.is_reversal ? (
                  <StatusPill label={hinglish.receptionFees.reversedLabel} tone="danger" />
                ) : p.already_reversed ? (
                  <StatusPill label={hinglish.receptionFees.reversedLabel} tone="neutral" />
                ) : (
                  <button
                    type="button"
                    onClick={() => setReversingId(p.id)}
                    className="min-h-[36px] flex items-center gap-1 rounded-card border border-danger/30 px-2.5 text-xs font-semibold text-danger"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    {hinglish.receptionFees.reverseBtn}
                  </button>
                )}
              </div>

              {reversingId === p.id && (
                <div className="flex gap-2 pt-1">
                  <input
                    type="text"
                    value={reverseReason}
                    onChange={(e) => setReverseReason(e.target.value)}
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
        </Card>
      )}
    </div>
  );
}
