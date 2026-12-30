import { useCallback, useEffect, useState } from 'react';
import { LogOut, Utensils, Receipt } from 'lucide-react';
import { api, ApiError, MemberProfileOut } from '../../api/client';
import { hinglish } from '../../locales/hinglish';
import {
  Card,
  ErrorState,
  LoadingState,
  SecondaryButton,
  StatusPill,
} from '../../components/ui';

export function MemberProfileScreen({ onLogout }: { onLogout: () => void }) {
  const [profile, setProfile] = useState<MemberProfileOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadProfile = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getMemberProfile();
      setProfile(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadProfile();
  }, [loadProfile]);

  if (loading && !profile) return <LoadingState />;
  if (error && !profile) return <ErrorState message={error} onRetry={loadProfile} />;
  if (!profile) return null;

  return (
    <div className="px-4 pb-24 space-y-4">
      <Card className="flex items-center justify-between">
        <div>
          <p className="text-base font-extrabold text-text">{profile.full_name}</p>
          <p className="text-xs text-muted">
            {profile.phone_e164} · Member #{profile.member_number}
          </p>
        </div>
        {profile.goal && <StatusPill label={profile.goal.replace('_', ' ')} tone="info" />}
      </Card>

      {/* Diet Plan */}
      <Card className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-text flex items-center gap-2">
            <Utensils className="h-4 w-4 text-accent" />
            {hinglish.memberProfile.dietTitle}
          </h2>
          {profile.diet.has_diet && (
            <div className="flex items-center gap-1.5">
              <StatusPill label={`${profile.diet.computed_kcal} kcal`} tone="accent" />
              {profile.diet.target_kcal != null &&
                profile.diet.target_kcal !== profile.diet.computed_kcal && (
                  <StatusPill label={`Target ${profile.diet.target_kcal}`} tone="info" />
                )}
            </div>
          )}
        </div>

        {!profile.diet.has_diet ? (
          <p className="text-xs text-muted">{hinglish.memberProfile.noDietMsg}</p>
        ) : (
          <div className="space-y-2.5">
            <div className="grid grid-cols-3 gap-2 text-center">
              <div className="rounded-card bg-surface-2 p-2">
                <p className="text-[10px] text-muted">Protein</p>
                <p className="text-sm font-bold text-info">{profile.diet.protein_g}g</p>
              </div>
              <div className="rounded-card bg-surface-2 p-2">
                <p className="text-[10px] text-muted">Carbs</p>
                <p className="text-sm font-bold text-warning">{profile.diet.carbs_g}g</p>
              </div>
              <div className="rounded-card bg-surface-2 p-2">
                <p className="text-[10px] text-muted">Fat</p>
                <p className="text-sm font-bold text-success">{profile.diet.fat_g}g</p>
              </div>
            </div>

            {profile.diet.meals.map((m) => (
              <div
                key={m.slot}
                className="rounded-card bg-surface-2 px-3 py-2 flex items-center justify-between gap-2"
              >
                <div className="min-w-0">
                  <p className="text-[11px] font-bold uppercase text-accent">{m.slot}</p>
                  <p className="text-xs text-text">{m.items_text}</p>
                </div>
                <span className="text-xs font-bold text-muted shrink-0">{m.kcal} kcal</span>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Payment History */}
      <Card className="space-y-2.5">
        <h2 className="text-sm font-bold text-text flex items-center gap-2">
          <Receipt className="h-4 w-4 text-accent" />
          {hinglish.memberProfile.paymentsTitle}
        </h2>
        {profile.payments.length === 0 ? (
          <p className="text-xs text-muted">{hinglish.memberProfile.noPaymentsMsg}</p>
        ) : (
          <div className="space-y-2">
            {profile.payments.map((p) => (
              <div
                key={p.id}
                className="rounded-card bg-surface-2 px-3 py-2.5 flex items-center justify-between gap-2"
              >
                <div>
                  <p className="text-xs font-bold text-text">{p.plan_name}</p>
                  <p className="text-[11px] text-muted">
                    {p.paid_date_ist} · {p.mode}
                  </p>
                </div>
                <span className={`text-sm font-bold ${p.is_reversal ? 'text-danger' : 'text-accent'}`}>
                  {p.amount_display}
                </span>
              </div>
            ))}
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
