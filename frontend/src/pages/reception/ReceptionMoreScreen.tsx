import { useState } from 'react';
import { LogOut, UserPlus } from 'lucide-react';
import { api, ApiError, MemberSearchItem } from '../../api/client';
import { hinglish } from '../../locales/hinglish';
import { Card, PrimaryButton, SecondaryButton } from '../../components/ui';

export function ReceptionMoreScreen({
  onOpenFeesForMember,
  onLogout,
}: {
  onOpenFeesForMember: (memberId: string) => void;
  onLogout: () => void;
}) {
  const [fullName, setFullName] = useState('');
  const [phone, setPhone] = useState('');
  const [goal, setGoal] = useState('');
  const [whatsappOptIn, setWhatsappOptIn] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<MemberSearchItem | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSaving(true);
    try {
      const m = await api.createWalkInMember({
        full_name: fullName,
        phone,
        goal: goal || null,
        whatsapp_opt_in: whatsappOptIn,
      });
      setCreated(m);
      setFullName('');
      setPhone('');
      setGoal('');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="px-4 pb-24 space-y-4">
      <Card className="space-y-3.5">
        <h2 className="text-sm font-bold text-text flex items-center gap-2">
          <UserPlus className="h-4 w-4 text-accent" />
          {hinglish.receptionMore.walkInTitle}
        </h2>

        <form onSubmit={handleSubmit} className="space-y-3">
          <div>
            <label className="block text-xs text-muted mb-1">
              {hinglish.receptionMore.nameLabel}
            </label>
            <input
              type="text"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full min-h-[48px] rounded-card bg-surface-2 border border-white/10 px-3 text-sm text-text"
              required
            />
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <div>
              <label className="block text-xs text-muted mb-1">
                {hinglish.receptionMore.phoneLabel}
              </label>
              <input
                type="tel"
                inputMode="numeric"
                maxLength={10}
                value={phone}
                onChange={(e) => setPhone(e.target.value.replace(/\D/g, '').slice(0, 10))}
                placeholder="98XXXXXXXX"
                className="w-full min-h-[48px] rounded-card bg-surface-2 border border-white/10 px-3 text-sm text-text"
                required
              />
            </div>
            <div>
              <label className="block text-xs text-muted mb-1">
                {hinglish.receptionMore.goalLabel}
              </label>
              <select
                value={goal}
                onChange={(e) => setGoal(e.target.value)}
                className="w-full min-h-[48px] rounded-card bg-surface-2 border border-white/10 px-3 text-sm text-text"
              >
                <option value="">{hinglish.receptionMore.goalNone}</option>
                <option value="fat_loss">{hinglish.receptionMore.goalFatLoss}</option>
                <option value="muscle_gain">{hinglish.receptionMore.goalMuscleGain}</option>
                <option value="fitness">{hinglish.receptionMore.goalFitness}</option>
              </select>
            </div>
          </div>

          <label className="flex items-center gap-2.5 min-h-[40px] cursor-pointer text-xs text-muted">
            <input
              type="checkbox"
              checked={whatsappOptIn}
              onChange={(e) => setWhatsappOptIn(e.target.checked)}
              className="h-5 w-5 accent-[var(--accent)]"
            />
            <span>{hinglish.receptionMore.optInLabel}</span>
          </label>

          {error && (
            <div className="rounded-card bg-danger/10 border border-danger/30 px-3 py-2 text-xs font-semibold text-danger">
              {error}
            </div>
          )}

          <PrimaryButton type="submit" disabled={saving || phone.length < 10}>
            {saving ? hinglish.common.saving : hinglish.receptionMore.addMemberCta}
          </PrimaryButton>
        </form>

        {created && (
          <div className="rounded-card bg-success/10 border border-success/30 p-3 space-y-2">
            <p className="text-xs font-bold text-success">
              {hinglish.receptionMore.memberAdded} #{created.member_number} · {created.full_name}
            </p>
            <SecondaryButton
              type="button"
              onClick={() => onOpenFeesForMember(created.member_id)}
              className="w-full text-xs"
            >
              {hinglish.receptionMore.goToFeesCta}
            </SecondaryButton>
          </div>
        )}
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
