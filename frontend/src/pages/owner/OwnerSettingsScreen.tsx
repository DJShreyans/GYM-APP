import { useCallback, useEffect, useState } from 'react';
import { Printer, QrCode, RefreshCw, LogOut, UserPlus } from 'lucide-react';
import { api, ApiError, RoleCode, SettingsBundle } from '../../api/client';
import { hinglish } from '../../locales/hinglish';
import {
  Card,
  ErrorState,
  ListRow,
  LoadingState,
  PrimaryButton,
  SecondaryButton,
  StatusPill,
} from '../../components/ui';

const WEEKDAYS = [
  { value: -1, label: hinglish.ownerSettings.weeklyOffNone },
  { value: 0, label: 'Monday' },
  { value: 1, label: 'Tuesday' },
  { value: 2, label: 'Wednesday' },
  { value: 3, label: 'Thursday' },
  { value: 4, label: 'Friday' },
  { value: 5, label: 'Saturday' },
  { value: 6, label: 'Sunday' },
];

export function OwnerSettingsScreen({
  onGymUpdated,
  onLogout,
}: {
  onGymUpdated: () => void;
  onLogout: () => void;
}) {
  const [bundle, setBundle] = useState<SettingsBundle | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [savingMsg, setSavingMsg] = useState<string | null>(null);

  const [gymName, setGymName] = useState('');
  const [accentColor, setAccentColor] = useState('#C6F432');
  const [openingTime, setOpeningTime] = useState('05:30');
  const [cutoffTime, setCutoffTime] = useState('12:00');
  const [weeklyOff, setWeeklyOff] = useState<number>(6);
  const [radiusM, setRadiusM] = useState('150');

  const [planPrices, setPlanPrices] = useState<Record<string, string>>({});
  const [staffName, setStaffName] = useState('');
  const [staffPhone, setStaffPhone] = useState('');
  const [staffRole, setStaffRole] = useState<RoleCode>('reception');

  const loadSettings = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getOwnerSettings();
      setBundle(data);
      setGymName(data.gym.name);
      setAccentColor(data.gym.accent_color);
      setOpeningTime(data.gym.opening_time.slice(0, 5));
      setCutoffTime(data.gym.morning_cutoff_time.slice(0, 5));
      setWeeklyOff(data.gym.weekly_off_weekday ?? -1);
      setRadiusM(String(data.gym.checkin_radius_m));
      const priceMap: Record<string, string> = {};
      data.plans.forEach((p) => {
        priceMap[p.id] = String(Math.round(p.price_paise / 100));
      });
      setPlanPrices(priceMap);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSettings();
  }, [loadSettings]);

  const handleSaveGym = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingMsg(null);
    setError(null);
    try {
      await api.updateGymSettings({
        name: gymName,
        accent_color: accentColor,
        opening_time: `${openingTime}:00`,
        morning_cutoff_time: `${cutoffTime}:00`,
        weekly_off_weekday: weeklyOff >= 0 ? weeklyOff : null,
        clear_weekly_off: weeklyOff < 0,
        checkin_radius_m: Number(radiusM) || 150,
      });
      setSavingMsg(hinglish.common.saved);
      onGymUpdated();
      await loadSettings();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    }
  };

  const handleRotateQr = async () => {
    setError(null);
    try {
      const updated = await api.rotateGateQr();
      setBundle((prev) => (prev ? { ...prev, gym: updated } : prev));
      setSavingMsg(hinglish.common.saved);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    }
  };

  const handleUpdatePlanPrice = async (planId: string) => {
    const rs = Number(planPrices[planId]);
    if (!rs || rs <= 0) return;
    setError(null);
    try {
      await api.updatePlan(planId, { price_paise: Math.round(rs * 100) });
      setSavingMsg(hinglish.common.saved);
      onGymUpdated();
      await loadSettings();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    }
  };

  const handleAddStaff = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.upsertStaff({ phone: staffPhone, full_name: staffName, roles: [staffRole] });
      setStaffName('');
      setStaffPhone('');
      setSavingMsg(hinglish.common.saved);
      await loadSettings();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    }
  };

  const handleToggleStaff = async (userId: string, currentActive: boolean) => {
    setError(null);
    try {
      await api.updateStaff(userId, { is_active: !currentActive });
      await loadSettings();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    }
  };

  if (loading) return <LoadingState />;
  if (error && !bundle) return <ErrorState message={error} onRetry={loadSettings} />;
  if (!bundle) return null;

  return (
    <div className="px-4 pb-24 space-y-4">
      {error && (
        <Card className="border-danger/30 bg-danger/10 text-xs text-danger font-semibold">
          {error}
        </Card>
      )}
      {savingMsg && (
        <Card className="border-success/30 bg-success/10 text-xs text-success font-semibold">
          {savingMsg}
        </Card>
      )}

      {/* Gym Settings */}
      <Card>
        <h2 className="text-sm font-bold text-text mb-3">{hinglish.ownerSettings.gymSection}</h2>
        <form onSubmit={handleSaveGym} className="space-y-3">
          <div>
            <label className="block text-xs text-muted mb-1">{hinglish.ownerSettings.gymName}</label>
            <input
              type="text"
              value={gymName}
              onChange={(e) => setGymName(e.target.value)}
              className="w-full min-h-[48px] rounded-card bg-surface-2 border border-white/10 px-3 text-sm text-text"
              required
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-muted mb-1">{hinglish.ownerSettings.accentColor}</label>
              <div className="flex items-center gap-2 min-h-[48px] rounded-card bg-surface-2 border border-white/10 px-3">
                <input
                  type="color"
                  value={accentColor}
                  onChange={(e) => setAccentColor(e.target.value)}
                  className="h-7 w-7 rounded cursor-pointer bg-transparent border-0"
                />
                <span className="text-xs font-mono text-text">{accentColor.toUpperCase()}</span>
              </div>
            </div>
            <div>
              <label className="block text-xs text-muted mb-1">{hinglish.ownerSettings.radiusMeters}</label>
              <input
                type="number"
                min={20}
                max={2000}
                value={radiusM}
                onChange={(e) => setRadiusM(e.target.value)}
                className="w-full min-h-[48px] rounded-card bg-surface-2 border border-white/10 px-3 text-sm text-text"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-muted mb-1">{hinglish.ownerSettings.openingTime}</label>
              <input
                type="time"
                value={openingTime}
                onChange={(e) => setOpeningTime(e.target.value)}
                className="w-full min-h-[48px] rounded-card bg-surface-2 border border-white/10 px-3 text-sm text-text"
              />
            </div>
            <div>
              <label className="block text-xs text-muted mb-1">{hinglish.ownerSettings.morningCutoff}</label>
              <input
                type="time"
                value={cutoffTime}
                onChange={(e) => setCutoffTime(e.target.value)}
                className="w-full min-h-[48px] rounded-card bg-surface-2 border border-white/10 px-3 text-sm text-text"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs text-muted mb-1">{hinglish.ownerSettings.weeklyOff}</label>
            <select
              value={weeklyOff}
              onChange={(e) => setWeeklyOff(Number(e.target.value))}
              className="w-full min-h-[48px] rounded-card bg-surface-2 border border-white/10 px-3 text-sm text-text"
            >
              {WEEKDAYS.map((w) => (
                <option key={w.value} value={w.value}>
                  {w.label}
                </option>
              ))}
            </select>
          </div>

          <PrimaryButton type="submit">{hinglish.ownerSettings.saveGym}</PrimaryButton>
        </form>
      </Card>

      {/* Printable Gate QR */}
      <Card className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-text flex items-center gap-2">
            <QrCode className="h-4 w-4 text-accent" />
            {hinglish.ownerSettings.qrSection}
          </h2>
          <StatusPill label="Gate" tone="accent" />
        </div>
        <p className="text-xs text-muted">{hinglish.ownerSettings.qrHint}</p>
        <div className="gate-qr-print-area flex flex-col items-center rounded-card bg-white p-5 text-black">
          <p className="text-sm font-extrabold uppercase tracking-widest mb-2">{bundle.gym.name}</p>
          <img
            src={bundle.gym.gate_qr_svg_data_url}
            alt="Gate QR Code"
            className="h-48 w-48"
          />
          <p className="mt-2 text-xs font-bold">Gate par QR scan karein · Attendance apne aap</p>
        </div>
        <p className="text-center font-mono text-[11px] text-muted break-all">
          {bundle.gym.gate_qr_token}
        </p>
        <div className="grid grid-cols-2 gap-2">
          <SecondaryButton
            type="button"
            onClick={() => window.print()}
            className="flex items-center justify-center gap-1.5 text-xs"
          >
            <Printer className="h-4 w-4" />
            {hinglish.ownerSettings.printQr}
          </SecondaryButton>
          <SecondaryButton
            type="button"
            onClick={handleRotateQr}
            className="flex items-center justify-center gap-1.5 text-xs"
          >
            <RefreshCw className="h-4 w-4" />
            {hinglish.ownerSettings.rotateQr}
          </SecondaryButton>
        </div>
      </Card>

      {/* Plans & Prices */}
      <Card className="space-y-3">
        <h2 className="text-sm font-bold text-text">{hinglish.ownerSettings.plansSection}</h2>
        <div className="space-y-2.5">
          {bundle.plans.map((p) => (
            <div
              key={p.id}
              className="rounded-card bg-surface-2 border border-white/[0.06] p-3 flex items-center justify-between gap-3"
            >
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className="text-sm font-bold text-text">{p.name}</span>
                  {p.badge_text && <StatusPill label={p.badge_text} tone="accent" />}
                </div>
                <div className="text-xs text-muted truncate">{p.includes_text}</div>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <input
                  type="number"
                  aria-label={`${p.name} price`}
                  value={planPrices[p.id] ?? ''}
                  onChange={(e) =>
                    setPlanPrices((prev) => ({ ...prev, [p.id]: e.target.value }))
                  }
                  className="w-24 min-h-[42px] rounded-card bg-bg border border-white/10 px-2.5 text-sm font-semibold text-text text-right"
                />
                <button
                  type="button"
                  onClick={() => handleUpdatePlanPrice(p.id)}
                  className="min-h-[42px] rounded-card bg-accent px-3 text-xs font-bold text-on-accent"
                >
                  {hinglish.ownerSettings.updatePrice}
                </button>
              </div>
            </div>
          ))}
        </div>
      </Card>

      {/* Staff Accounts */}
      <Card className="space-y-3">
        <h2 className="text-sm font-bold text-text">{hinglish.ownerSettings.staffSection}</h2>
        <div className="space-y-2">
          {bundle.staff.map((s) => (
            <ListRow
              key={s.id}
              name={s.full_name}
              detail={`${s.phone_e164} · ${s.roles.map((r) => r.label).join(', ')}`}
              pill={{
                label: s.is_active
                  ? hinglish.ownerSettings.activeBadge
                  : hinglish.ownerSettings.inactiveBadge,
                tone: s.is_active ? 'success' : 'danger',
              }}
              onClick={() => handleToggleStaff(s.id, s.is_active)}
            />
          ))}
        </div>

        <form onSubmit={handleAddStaff} className="pt-3 border-t border-white/[0.08] space-y-2.5">
          <p className="text-xs font-semibold text-muted flex items-center gap-1.5">
            <UserPlus className="h-3.5 w-3.5 text-accent" />
            {hinglish.ownerSettings.addStaffTitle}
          </p>
          <input
            type="text"
            placeholder={hinglish.ownerSettings.staffNamePlaceholder}
            value={staffName}
            onChange={(e) => setStaffName(e.target.value)}
            className="w-full min-h-[48px] rounded-card bg-surface-2 border border-white/10 px-3 text-sm text-text"
            required
          />
          <div className="grid grid-cols-2 gap-2.5">
            <input
              type="tel"
              inputMode="numeric"
              maxLength={10}
              placeholder={hinglish.ownerSettings.staffPhonePlaceholder}
              value={staffPhone}
              onChange={(e) => setStaffPhone(e.target.value.replace(/\D/g, '').slice(0, 10))}
              className="w-full min-h-[48px] rounded-card bg-surface-2 border border-white/10 px-3 text-sm text-text"
              required
            />
            <select
              value={staffRole}
              onChange={(e) => setStaffRole(e.target.value as RoleCode)}
              className="w-full min-h-[48px] rounded-card bg-surface-2 border border-white/10 px-3 text-sm text-text"
            >
              <option value="reception">{hinglish.common.reception}</option>
              <option value="trainer">{hinglish.common.trainer}</option>
              <option value="owner">{hinglish.common.owner}</option>
            </select>
          </div>
          <PrimaryButton type="submit">{hinglish.ownerSettings.addStaffCta}</PrimaryButton>
        </form>
      </Card>

      <SecondaryButton
        type="button"
        onClick={onLogout}
        className="w-full flex items-center justify-center gap-2 text-danger border-danger/30"
      >
        <LogOut className="h-4 w-4" />
        {hinglish.common.logout}
      </SecondaryButton>
    </div>
  );
}
