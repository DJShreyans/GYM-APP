import { useEffect, useState } from 'react';
import { Dumbbell, ShieldCheck } from 'lucide-react';
import { api, ApiError, GymPublic, RoleOption, UserSummary } from '../../api/client';
import { hinglish } from '../../locales/hinglish';
import { Card, PrimaryButton, SecondaryButton, StatusPill } from '../../components/ui';

const DEMO_USERS = [
  { label: 'Malik', phone: '9800000001' },
  { label: 'Reception', phone: '9800000002' },
  { label: 'Trainer', phone: '9800000003' },
  { label: 'Member', phone: '9800000004' },
  { label: 'Multi-role', phone: '9800000005' },
];

export function LoginScreen({
  gym,
  onAuthenticated,
  onOpenJoin,
}: {
  gym: GymPublic;
  onAuthenticated: (user: UserSummary) => void;
  onOpenJoin?: () => void;
}) {
  const [step, setStep] = useState<'phone' | 'otp' | 'role'>('phone');
  const [phone, setPhone] = useState('');
  const [otp, setOtp] = useState('');
  const [demoHint, setDemoHint] = useState<string | null>(null);
  const [resendTimer, setResendTimer] = useState(0);
  const [roleToken, setRoleToken] = useState<string | null>(null);
  const [availableRoles, setAvailableRoles] = useState<RoleOption[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (resendTimer <= 0) return;
    const id = window.setInterval(() => setResendTimer((t) => Math.max(0, t - 1)), 1000);
    return () => window.clearInterval(id);
  }, [resendTimer]);

  const handleRequestOtp = async (e?: React.FormEvent) => {
    e?.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await api.requestOtp(phone);
      setDemoHint(res.demo_otp_hint ?? null);
      setResendTimer(res.resend_after_seconds);
      setStep('otp');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await api.verifyOtp(phone, otp);
      if (res.status === 'authenticated' && res.user) {
        onAuthenticated(res.user);
      } else if (res.status === 'select_role' && res.role_selection_token) {
        setRoleToken(res.role_selection_token);
        setAvailableRoles(res.available_roles);
        setStep('role');
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setLoading(false);
    }
  };

  const handleSelectRole = async (roleCode: RoleOption['code']) => {
    if (!roleToken) return;
    setError(null);
    setLoading(true);
    try {
      const res = await api.selectRole(roleToken, roleCode);
      if (res.user) {
        onAuthenticated(res.user);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col justify-between px-4 py-8">
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-12 w-12 rounded-card bg-accent/15 border border-accent/40 flex items-center justify-center text-accent">
              <Dumbbell className="h-6 w-6" />
            </div>
            <div>
              <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-accent">
                {gym.name.toUpperCase()}
              </p>
              <h1 className="text-2xl font-extrabold text-text">{hinglish.login.title}</h1>
            </div>
          </div>
          {gym.demo_mode && <StatusPill label={hinglish.common.demoBadge} tone="warning" />}
        </div>

        <p className="text-sm text-muted flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-accent shrink-0" />
          <span>{hinglish.login.subtitle}</span>
        </p>

        {error && (
          <Card className="border-danger/40 bg-danger/10 text-sm text-danger font-medium">
            {error}
          </Card>
        )}

        {step === 'phone' && (
          <Card className="space-y-4">
            <form onSubmit={handleRequestOtp} className="space-y-4">
              <div>
                <label htmlFor="phone-input" className="block text-xs font-semibold text-muted mb-1.5">
                  {hinglish.login.phoneLabel}
                </label>
                <div className="flex items-center rounded-card bg-surface-2 border border-white/10 focus-within:border-accent overflow-hidden">
                  <span className="px-3.5 text-sm font-bold text-muted border-r border-white/10">
                    +91
                  </span>
                  <input
                    id="phone-input"
                    type="tel"
                    inputMode="numeric"
                    maxLength={10}
                    value={phone}
                    onChange={(e) => setPhone(e.target.value.replace(/\D/g, '').slice(0, 10))}
                    placeholder={hinglish.login.phonePlaceholder}
                    className="w-full min-h-[48px] bg-transparent px-3 text-base font-semibold text-text outline-none placeholder:text-muted/50"
                    required
                  />
                </div>
              </div>
              <PrimaryButton type="submit" disabled={loading || phone.length < 10}>
                {loading ? hinglish.login.sendingOtp : hinglish.login.sendOtp}
              </PrimaryButton>
            </form>

            {onOpenJoin && (
              <SecondaryButton
                type="button"
                onClick={onOpenJoin}
                className="w-full text-xs text-accent border-accent/30"
              >
                {hinglish.login.newMemberJoinCta}
              </SecondaryButton>
            )}

            {gym.demo_mode && (
              <div className="pt-2 border-t border-white/[0.08] space-y-2">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-muted">
                  {hinglish.login.demoQuickFill}
                </p>
                <div className="flex flex-wrap gap-2">
                  {DEMO_USERS.map((u) => (
                    <button
                      key={u.phone}
                      type="button"
                      onClick={() => setPhone(u.phone)}
                      className="min-h-[38px] rounded-full bg-surface-2 border border-white/10 px-3 text-xs font-semibold text-text hover:border-accent/60"
                    >
                      {u.label}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </Card>
        )}

        {step === 'otp' && (
          <Card className="space-y-4">
            <form onSubmit={handleVerifyOtp} className="space-y-4">
              <div className="flex items-center justify-between text-xs text-muted">
                <span>+91 {phone}</span>
                <button
                  type="button"
                  onClick={() => {
                    setStep('phone');
                    setOtp('');
                    setError(null);
                  }}
                  className="text-accent font-semibold min-h-[36px]"
                >
                  {hinglish.login.changeNumber}
                </button>
              </div>

              {demoHint && (
                <div className="rounded-card bg-accent/10 border border-accent/30 px-3 py-2 text-xs text-accent font-semibold">
                  {hinglish.login.demoOtpNote} <span className="font-mono text-sm">{demoHint}</span>
                </div>
              )}

              <div>
                <label htmlFor="otp-input" className="block text-xs font-semibold text-muted mb-1.5">
                  {hinglish.login.otpLabel}
                </label>
                <input
                  id="otp-input"
                  type="text"
                  inputMode="numeric"
                  maxLength={4}
                  value={otp}
                  onChange={(e) => setOtp(e.target.value.replace(/\D/g, '').slice(0, 4))}
                  placeholder={hinglish.login.otpPlaceholder}
                  className="w-full min-h-[52px] rounded-card bg-surface-2 border border-white/10 focus:border-accent px-4 text-center text-2xl font-bold tracking-[0.4em] text-text outline-none placeholder:tracking-normal placeholder:text-sm placeholder:font-normal placeholder:text-muted/50"
                  required
                />
              </div>

              <PrimaryButton type="submit" disabled={loading || otp.length !== 4}>
                {loading ? hinglish.login.verifying : hinglish.login.verifyCta}
              </PrimaryButton>

              <SecondaryButton
                type="button"
                disabled={loading || resendTimer > 0}
                onClick={() => handleRequestOtp()}
                className="w-full"
              >
                {resendTimer > 0
                  ? `${hinglish.login.resendOtp} (${resendTimer}s)`
                  : hinglish.login.resendOtp}
              </SecondaryButton>
            </form>
          </Card>
        )}

        {step === 'role' && (
          <Card className="space-y-4">
            <div>
              <h2 className="text-lg font-bold text-text">{hinglish.login.selectRoleTitle}</h2>
              <p className="mt-1 text-xs text-muted">{hinglish.login.selectRoleSubtitle}</p>
            </div>
            <div className="space-y-2.5">
              {availableRoles.map((r) => (
                <PrimaryButton
                  key={r.code}
                  type="button"
                  disabled={loading}
                  onClick={() => handleSelectRole(r.code)}
                >
                  {r.label}
                </PrimaryButton>
              ))}
            </div>
          </Card>
        )}
      </div>

      <p className="text-center text-xs text-muted/70 pt-6">
        {gym.name} · PWA
      </p>
    </div>
  );
}
