import { useCallback, useEffect, useState } from 'react';
import { api, ApiError, TrainerMemberListItem } from '../../api/client';
import { hinglish } from '../../locales/hinglish';
import {
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
  PrimaryButton,
  StatusPill,
} from '../../components/ui';

type MealSlot = 'breakfast' | 'lunch' | 'snack' | 'dinner';

const SLOT_LABELS: Record<MealSlot, string> = {
  breakfast: hinglish.trainerOps.slotBreakfast,
  lunch: hinglish.trainerOps.slotLunch,
  snack: hinglish.trainerOps.slotSnack,
  dinner: hinglish.trainerOps.slotDinner,
};

const DEFAULT_MEALS: Record<MealSlot, { items: string; kcal: string }> = {
  breakfast: { items: 'Oats + 3 egg white', kcal: '420' },
  lunch: { items: 'Dal, 2 roti, sabzi, salad', kcal: '560' },
  snack: { items: 'Fruit + bhuna chana', kcal: '230' },
  dinner: { items: 'Paneer / chicken + salad', kcal: '520' },
};

export function TrainerDietScreen({
  initialMemberId,
  onSubtitleData,
}: {
  initialMemberId?: string | null;
  onSubtitleData?: (subtitle: string) => void;
}) {
  const [members, setMembers] = useState<TrainerMemberListItem[]>([]);
  const [memberId, setMemberId] = useState<string>(initialMemberId ?? '');
  const [protein, setProtein] = useState('140');
  const [carbs, setCarbs] = useState('180');
  const [fat, setFat] = useState('50');
  const [targetKcal, setTargetKcal] = useState('');
  const [meals, setMeals] = useState<Record<MealSlot, { items: string; kcal: string }>>(DEFAULT_MEALS);

  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sentMsg, setSentMsg] = useState<string | null>(null);

  const computedKcal = (['breakfast', 'lunch', 'snack', 'dinner'] as MealSlot[]).reduce(
    (sum, slot) => sum + (Number(meals[slot].kcal) || 0),
    0,
  );

  const selectedMember = members.find((m) => m.id === memberId) ?? null;

  useEffect(() => {
    if (selectedMember) {
      onSubtitleData?.(`${selectedMember.full_name} · ${selectedMember.goal_label} · ${computedKcal} kcal`);
    }
  }, [selectedMember, computedKcal, onSubtitleData]);

  const loadMemberDiet = useCallback(async (id: string) => {
    if (!id) return;
    try {
      const detail = await api.getTrainerMemberDetail(id);
      if (detail.diet.has_diet) {
        setProtein(String(detail.diet.protein_g));
        setCarbs(String(detail.diet.carbs_g));
        setFat(String(detail.diet.fat_g));
        setTargetKcal(detail.diet.target_kcal != null ? String(detail.diet.target_kcal) : '');
        const nextMeals: Record<MealSlot, { items: string; kcal: string }> = { ...DEFAULT_MEALS };
        detail.diet.meals.forEach((m) => {
          nextMeals[m.slot] = { items: m.items_text, kcal: String(m.kcal) };
        });
        setMeals(nextMeals);
      } else {
        setProtein('140');
        setCarbs('180');
        setFat('50');
        setTargetKcal('');
        setMeals(DEFAULT_MEALS);
      }
    } catch {
      // keep current draft
    }
  }, []);

  const bootstrap = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const mRes = await api.getTrainerMembers();
      setMembers(mRes.members);
      const targetId =
        initialMemberId && mRes.members.some((m) => m.id === initialMemberId)
          ? initialMemberId
          : mRes.members[0]?.id ?? '';
      setMemberId(targetId);
      if (targetId) await loadMemberDiet(targetId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setLoading(false);
    }
  }, [initialMemberId, loadMemberDiet]);

  useEffect(() => {
    bootstrap();
  }, [bootstrap]);

  const handleSelectMember = async (id: string) => {
    setMemberId(id);
    setSentMsg(null);
    await loadMemberDiet(id);
  };

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!memberId) return;
    setSending(true);
    setError(null);
    setSentMsg(null);
    try {
      const parsedTarget = targetKcal.trim() ? Number(targetKcal) : null;
      await api.sendMemberDiet(memberId, {
        target_kcal: parsedTarget,
        protein_g: Number(protein) || 0,
        carbs_g: Number(carbs) || 0,
        fat_g: Number(fat) || 0,
        meals: (['breakfast', 'lunch', 'snack', 'dinner'] as MealSlot[]).map((slot) => ({
          slot,
          items_text: meals[slot].items,
          kcal: Number(meals[slot].kcal) || 0,
        })),
      });
      setSentMsg(hinglish.trainerOps.dietSent);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setSending(false);
    }
  };

  if (loading) return <LoadingState />;
  if (error && members.length === 0) return <ErrorState message={error} onRetry={bootstrap} />;
  if (members.length === 0) return <EmptyState message={hinglish.trainerOps.noMembersAssigned} />;

  const pVal = Number(protein) || 0;
  const cVal = Number(carbs) || 0;
  const fVal = Number(fat) || 0;
  const macroTotal = Math.max(1, pVal + cVal + fVal);
  const parsedTarget = targetKcal.trim() ? Number(targetKcal) : null;

  return (
    <div className="px-4 pb-24 space-y-4">
      <form onSubmit={handleSend} className="space-y-4">
        <Card className="space-y-3">
          <div>
            <label className="block text-xs text-muted mb-1">
              {hinglish.trainerOps.selectMemberLabel}
            </label>
            <select
              value={memberId}
              onChange={(e) => handleSelectMember(e.target.value)}
              className="w-full min-h-[48px] rounded-card bg-surface-2 border border-white/10 px-3 text-sm text-text"
            >
              {members.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.full_name} #{m.member_number} ({m.goal_label})
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-center justify-between pt-2 border-t border-white/[0.08]">
            <div>
              <p className="text-xs text-muted">{hinglish.trainerOps.computedKcalLabel}</p>
              <p className="text-2xl font-extrabold text-accent">{computedKcal} kcal</p>
            </div>
            {parsedTarget != null && parsedTarget !== computedKcal && (
              <StatusPill label={`Target: ${parsedTarget} kcal`} tone="info" />
            )}
          </div>
        </Card>

        {/* Macros + Coloured Bars */}
        <Card className="space-y-3">
          <h2 className="text-xs font-bold uppercase tracking-wider text-muted">
            {hinglish.trainerOps.macrosTitle}
          </h2>
          <div className="grid grid-cols-3 gap-2">
            <div>
              <label className="block text-[11px] text-info font-semibold mb-1">
                {hinglish.trainerOps.proteinLabel}
              </label>
              <input
                type="number"
                min={0}
                value={protein}
                onChange={(e) => setProtein(e.target.value)}
                className="w-full min-h-[44px] rounded-card bg-surface-2 border border-white/10 px-2.5 text-sm font-bold text-text"
              />
              <div className="mt-1.5 h-2 rounded-full bg-surface-2 overflow-hidden">
                <div
                  className="h-full bg-info"
                  style={{ width: `${Math.round((pVal / macroTotal) * 100)}%` }}
                />
              </div>
            </div>
            <div>
              <label className="block text-[11px] text-warning font-semibold mb-1">
                {hinglish.trainerOps.carbsLabel}
              </label>
              <input
                type="number"
                min={0}
                value={carbs}
                onChange={(e) => setCarbs(e.target.value)}
                className="w-full min-h-[44px] rounded-card bg-surface-2 border border-white/10 px-2.5 text-sm font-bold text-text"
              />
              <div className="mt-1.5 h-2 rounded-full bg-surface-2 overflow-hidden">
                <div
                  className="h-full bg-warning"
                  style={{ width: `${Math.round((cVal / macroTotal) * 100)}%` }}
                />
              </div>
            </div>
            <div>
              <label className="block text-[11px] text-success font-semibold mb-1">
                {hinglish.trainerOps.fatLabel}
              </label>
              <input
                type="number"
                min={0}
                value={fat}
                onChange={(e) => setFat(e.target.value)}
                className="w-full min-h-[44px] rounded-card bg-surface-2 border border-white/10 px-2.5 text-sm font-bold text-text"
              />
              <div className="mt-1.5 h-2 rounded-full bg-surface-2 overflow-hidden">
                <div
                  className="h-full bg-success"
                  style={{ width: `${Math.round((fVal / macroTotal) * 100)}%` }}
                />
              </div>
            </div>
          </div>

          <div>
            <label className="block text-xs text-muted mb-1">
              {hinglish.trainerOps.trainerTargetLabel}
            </label>
            <input
              type="number"
              min={500}
              max={8000}
              value={targetKcal}
              onChange={(e) => setTargetKcal(e.target.value)}
              placeholder="e.g. 1800"
              className="w-full min-h-[44px] rounded-card bg-surface-2 border border-white/10 px-3 text-sm text-text"
            />
          </div>
        </Card>

        {/* 4 Meals */}
        <Card className="space-y-3">
          <h2 className="text-xs font-bold uppercase tracking-wider text-muted">
            {hinglish.trainerOps.mealsTitle}
          </h2>
          {(['breakfast', 'lunch', 'snack', 'dinner'] as MealSlot[]).map((slot) => (
            <div key={slot} className="rounded-card bg-surface-2 p-3 space-y-2 border border-white/[0.06]">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-bold uppercase text-accent">{SLOT_LABELS[slot]}</span>
                <div className="flex items-center gap-1.5">
                  <input
                    type="number"
                    min={0}
                    value={meals[slot].kcal}
                    onChange={(e) =>
                      setMeals((prev) => ({
                        ...prev,
                        [slot]: { ...prev[slot], kcal: e.target.value },
                      }))
                    }
                    className="w-20 min-h-[38px] rounded-card bg-bg border border-white/10 px-2 text-right text-xs font-bold text-text"
                    required
                  />
                  <span className="text-[11px] text-muted">{hinglish.trainerOps.kcalPlaceholder}</span>
                </div>
              </div>
              <input
                type="text"
                value={meals[slot].items}
                onChange={(e) =>
                  setMeals((prev) => ({
                    ...prev,
                    [slot]: { ...prev[slot], items: e.target.value },
                  }))
                }
                placeholder={hinglish.trainerOps.itemsPlaceholder}
                className="w-full min-h-[44px] rounded-card bg-bg border border-white/10 px-3 text-xs text-text"
                required
              />
            </div>
          ))}
        </Card>

        {error && (
          <Card className="border-danger/40 bg-danger/10 text-xs font-semibold text-danger">
            {error}
          </Card>
        )}
        {sentMsg && (
          <Card className="border-success/40 bg-success/10 text-xs font-semibold text-success">
            {sentMsg}
          </Card>
        )}

        <PrimaryButton type="submit" disabled={sending}>
          {sending ? hinglish.common.saving : hinglish.trainerOps.sendDietBtn}
        </PrimaryButton>
      </form>
    </div>
  );
}
