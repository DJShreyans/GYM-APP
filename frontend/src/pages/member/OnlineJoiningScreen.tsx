import { useState } from 'react';
import { CheckCircle2, Sparkles, ShieldAlert } from 'lucide-react';
import {
  api,
  ApiError,
  GymPublic,
  JoiningOrderOut,
  JoiningOrderStatusOut,
  PlanPublic,
  UserSummary,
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

function todayIstIso(): string {
  const fmt = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  });
  return fmt.format(new Date());
}

export function OnlineJoiningScreen({
  gym,
  user,
  nextStartDate,
  onAuthenticated,
  onCompleted,
  onBackToLogin,
}: {
  gym: GymPublic;
  user: UserSummary | null;
  nextStartDate?: string;
  onAuthenticated?: (user: UserSummary) => void;
  onCompleted: () => void;
  onBackToLogin?: () => void;
}) {
  const defaultPlan =
    gym.plans.find((p) => p.is_default_selected) ?? gym.plans[0] ?? null;
  const [selectedPlanId, setSelectedPlanId] = useState<string>(defaultPlan?.id ?? '');
  const selectedPlan: PlanPublic | null =
    gym.plans.find((p) => p.id === selectedPlanId) ?? defaultPlan;

  const [step, setStep] = useState<'plans' | 'otp' | 'checkout' | 'done'>('plans');
  const [phone, setPhone] = useState('');
  const [otp, setOtp] = useState('');
  const [fullName, setFullName] = useState(user?.full_name ?? '');
  const [demoHint, setDemoHint] = useState<string | null>(null);
  const [otpSent, setOtpSent] = useState(false);

  const [order, setOrder] = useState<JoiningOrderOut | null>(null);
  const [orderStatus, setOrderStatus] = useState<JoiningOrderStatusOut | null>(null);
  const [paymentMessage, setPaymentMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const startIso = nextStartDate || todayIstIso();
  const endIso = selectedPlan
    ? addMonthsClampedIso(startIso, selectedPlan.duration_months)
    : startIso;

  const handleStartJoin = async () => {
    if (!selectedPlan) return;
    setError(null);
    setPaymentMessage(null);
    if (!user) {
      setStep('otp');
      return;
    }
    setBusy(true);
    try {
      const ord = await api.createJoiningOrder(selectedPlan.id, fullName || undefined);
      setOrder(ord);
      setStep('checkout');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setBusy(false);
    }
  };

  const handleSendOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const res = await api.requestOtp(phone, fullName || undefined);
      setDemoHint(res.demo_otp_hint ?? null);
      setOtpSent(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setBusy(false);
    }
  };

  const handleVerifyAndCreateOrder = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedPlan) return;
    setError(null);
    setBusy(true);
    try {
      const authRes = await api.verifyOtp(phone, otp, fullName);
      if (authRes.status === 'authenticated' && authRes.user) {
        onAuthenticated?.(authRes.user);
        const ord = await api.createJoiningOrder(selectedPlan.id, fullName);
        setOrder(ord);
        setStep('checkout');
      } else {
        setError('Staff account hai — kripya Login screen se login karein.');
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setBusy(false);
    }
  };

  const handleSimulateGateway = async (outcome: 'paid' | 'failed' | 'cancelled') => {
    if (!order) return;
    setError(null);
    setPaymentMessage(null);
    setBusy(true);
    try {
      await api.simulateMockGateway(order.order_id, outcome);
      const statusRes = await api.getJoiningOrderStatus(order.order_id);
      setOrderStatus(statusRes);
      if (statusRes.membership_status === 'active' && statusRes.payment_recorded) {
        setStep('done');
      } else if (outcome === 'failed') {
        setPaymentMessage(hinglish.memberJoin.failedBanner);
      } else {
        setPaymentMessage(hinglish.memberJoin.cancelledBanner);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="px-4 pb-24 space-y-4">
      {onBackToLogin && (
        <button
          type="button"
          onClick={onBackToLogin}
          className="text-xs font-semibold text-accent min-h-[36px]"
        >
          {hinglish.login.backToLogin}
        </button>
      )}

      {error && (
        <Card className="border-danger/40 bg-danger/10 text-xs font-semibold text-danger">
          {error}
        </Card>
      )}

      {step === 'plans' && selectedPlan && (
        <>
          <div className="space-y-2.5">
            {gym.plans.map((p) => {
              const active = p.id === selectedPlan.id;
              return (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => setSelectedPlanId(p.id)}
                  className={`w-full rounded-card border p-4 text-left transition ${
                    active
                      ? 'bg-accent/10 border-accent'
                      : 'bg-surface border-white/[0.08]'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-base font-extrabold text-text">{p.name}</span>
                        {p.badge_text && (
                          <StatusPill
                            label={p.badge_text}
                            tone={active ? 'accent' : 'info'}
                          />
                        )}
                      </div>
                      <p className="mt-1 text-xs text-muted">{p.includes_text}</p>
                    </div>
                    <span className="text-xl font-extrabold text-accent">
                      {p.price_display}
                    </span>
                  </div>
                </button>
              );
            })}
          </div>

          {/* Inclusion Chips: show ONLY what the selected plan includes */}
          <div className="flex flex-wrap gap-2">
            {selectedPlan.includes_diet_plan && (
              <StatusPill label={hinglish.memberJoin.chipDiet} tone="success" />
            )}
            {selectedPlan.includes_trainer_support && (
              <StatusPill label={hinglish.memberJoin.chipTrainer} tone="info" />
            )}
            {selectedPlan.includes_qr_entry && (
              <StatusPill label={hinglish.memberJoin.chipQr} tone="accent" />
            )}
          </div>

          {/* Summary Card */}
          <Card className="space-y-2.5">
            <p className="text-[11px] font-bold uppercase tracking-wider text-muted">
              {hinglish.memberJoin.summaryTitle}
            </p>
            <div className="flex items-center justify-between text-sm">
              <span className="text-muted">Plan</span>
              <span className="font-bold text-text">{selectedPlan.name}</span>
            </div>
            <div className="flex items-center justify-between text-sm">
              <span className="text-muted">{hinglish.memberJoin.validityLabel}</span>
              <span className="font-semibold text-text">
                {startIso} → {endIso}
              </span>
            </div>
            <div className="flex items-center justify-between pt-2 border-t border-white/[0.08]">
              <span className="text-sm font-bold text-text">{hinglish.memberJoin.totalLabel}</span>
              <span className="text-xl font-extrabold text-accent">
                {selectedPlan.price_display}
              </span>
            </div>
          </Card>

          <PrimaryButton type="button" disabled={busy} onClick={handleStartJoin}>
            {hinglish.memberJoin.joinCta}
          </PrimaryButton>
        </>
      )}

      {step === 'otp' && selectedPlan && (
        <Card className="space-y-4">
          <div className="flex items-center justify-between">
            <span className="text-sm font-bold text-text">
              {selectedPlan.name} · {selectedPlan.price_display}
            </span>
            <button
              type="button"
              onClick={() => setStep('plans')}
              className="text-xs font-semibold text-accent"
            >
              Badlein
            </button>
          </div>

          {!otpSent ? (
            <form onSubmit={handleSendOtp} className="space-y-3">
              <div>
                <label className="block text-xs text-muted mb-1">
                  {hinglish.memberJoin.nameLabel}
                </label>
                <input
                  type="text"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder={hinglish.memberJoin.namePlaceholder}
                  className="w-full min-h-[48px] rounded-card bg-surface-2 border border-white/10 px-3 text-sm text-text"
                  required
                />
              </div>
              <div>
                <label className="block text-xs text-muted mb-1">
                  {hinglish.login.phoneLabel}
                </label>
                <div className="flex items-center rounded-card bg-surface-2 border border-white/10 overflow-hidden">
                  <span className="px-3 text-sm font-bold text-muted border-r border-white/10">
                    +91
                  </span>
                  <input
                    type="tel"
                    inputMode="numeric"
                    maxLength={10}
                    value={phone}
                    onChange={(e) => setPhone(e.target.value.replace(/\D/g, '').slice(0, 10))}
                    placeholder={hinglish.login.phonePlaceholder}
                    className="w-full min-h-[48px] bg-transparent px-3 text-sm text-text outline-none"
                    required
                  />
                </div>
              </div>
              <PrimaryButton type="submit" disabled={busy || phone.length < 10 || !fullName.trim()}>
                {hinglish.login.sendOtp}
              </PrimaryButton>
            </form>
          ) : (
            <form onSubmit={handleVerifyAndCreateOrder} className="space-y-3">
              {demoHint && (
                <div className="rounded-card bg-accent/10 border border-accent/30 px-3 py-2 text-xs font-semibold text-accent">
                  {hinglish.login.demoOtpNote} <span className="font-mono">{demoHint}</span>
                </div>
              )}
              <input
                type="text"
                inputMode="numeric"
                maxLength={4}
                value={otp}
                onChange={(e) => setOtp(e.target.value.replace(/\D/g, '').slice(0, 4))}
                placeholder={hinglish.login.otpPlaceholder}
                className="w-full min-h-[52px] rounded-card bg-surface-2 border border-white/10 px-3 text-center text-2xl font-bold tracking-[0.4em] text-text"
                required
              />
              <PrimaryButton type="submit" disabled={busy || otp.length !== 4}>
                {hinglish.memberJoin.joinCta}
              </PrimaryButton>
            </form>
          )}
        </Card>
      )}

      {step === 'checkout' && order && (
        <Card className="space-y-4 border-accent/30">
          <div>
            <h2 className="text-base font-bold text-text">{hinglish.memberJoin.checkoutTitle}</h2>
            <p className="text-xs text-muted mt-0.5">{hinglish.memberJoin.checkoutSubtitle}</p>
          </div>

          <div className="rounded-card bg-surface-2 p-3 space-y-1 text-xs">
            <div className="flex justify-between">
              <span className="text-muted">Order ID</span>
              <span className="font-mono text-text">{order.order_id}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted">Plan</span>
              <span className="font-semibold text-text">
                {order.plan_name} ({order.start_date} → {order.end_date})
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted">Amount</span>
              <span className="font-bold text-accent">{order.amount_display}</span>
            </div>
          </div>

          {paymentMessage && (
            <div className="rounded-card bg-danger/10 border border-danger/30 p-3 flex items-start gap-2 text-xs text-danger font-semibold">
              <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5" />
              <span>{paymentMessage}</span>
            </div>
          )}

          {orderStatus && orderStatus.membership_status !== 'active' ? (
            <PrimaryButton type="button" onClick={() => setStep('plans')}>
              {hinglish.common.retry}
            </PrimaryButton>
          ) : (
            <div className="space-y-2">
              <PrimaryButton
                type="button"
                disabled={busy}
                onClick={() => handleSimulateGateway('paid')}
              >
                {hinglish.memberJoin.paySuccessBtn} · {order.amount_display}
              </PrimaryButton>
              <div className="grid grid-cols-2 gap-2">
                <SecondaryButton
                  type="button"
                  disabled={busy}
                  onClick={() => handleSimulateGateway('failed')}
                  className="text-xs text-danger border-danger/30"
                >
                  {hinglish.memberJoin.payFailBtn}
                </SecondaryButton>
                <SecondaryButton
                  type="button"
                  disabled={busy}
                  onClick={() => handleSimulateGateway('cancelled')}
                  className="text-xs"
                >
                  {hinglish.memberJoin.payCancelBtn}
                </SecondaryButton>
              </div>
            </div>
          )}
        </Card>
      )}

      {step === 'done' && orderStatus && (
        <Card className="border-success/40 bg-success/10 space-y-4">
          <div className="flex items-center gap-2 text-success">
            <CheckCircle2 className="h-6 w-6 shrink-0" />
            <h2 className="text-lg font-extrabold">{hinglish.memberJoin.welcomeTitle}</h2>
          </div>
          <p className="text-sm text-text flex items-start gap-2">
            <Sparkles className="h-4 w-4 text-accent shrink-0 mt-0.5" />
            <span>{orderStatus.welcome_message}</span>
          </p>
          <PrimaryButton type="button" onClick={onCompleted}>
            {hinglish.memberJoin.continueHome}
          </PrimaryButton>
        </Card>
      )}
    </div>
  );
}
