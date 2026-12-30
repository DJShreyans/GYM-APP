import { useCallback, useEffect, useState } from 'react';
import { ClipboardList, Scale, Utensils } from 'lucide-react';
import {
  api,
  ApiError,
  TrainerMemberDetailOut,
  TrainerMembersOut,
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

export function ApneMembersScreen({
  onOpenPlansForMember,
  onOpenDietForMember,
  onSubtitleData,
}: {
  onOpenPlansForMember: (memberId: string) => void;
  onOpenDietForMember: (memberId: string) => void;
  onSubtitleData?: (subtitle: string) => void;
}) {
  const [listData, setListData] = useState<TrainerMembersOut | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<TrainerMemberDetailOut | null>(null);
  const [weightInput, setWeightInput] = useState('');
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [savingWeight, setSavingWeight] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadList = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getTrainerMembers();
      setListData(res);
      onSubtitleData?.(
        `${res.assigned_count} ${hinglish.trainerOps.membersUnit} · ${hinglish.trainerOps.aajAayePrefix} ${res.attended_today_count} ${hinglish.trainerOps.aajAayeSuffix}`,
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setLoading(false);
    }
  }, [onSubtitleData]);

  const loadDetail = useCallback(async (memberId: string) => {
    setDetailLoading(true);
    setError(null);
    try {
      const res = await api.getTrainerMemberDetail(memberId);
      setDetail(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setDetailLoading(false);
    }
  }, []);

  useEffect(() => {
    loadList();
  }, [loadList]);

  const handleOpenMember = (memberId: string) => {
    setSelectedId(memberId);
    setWeightInput('');
    loadDetail(memberId);
  };

  const handleAddWeight = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedId || !weightInput) return;
    setSavingWeight(true);
    setError(null);
    try {
      await api.addMemberWeight(selectedId, Number(weightInput));
      setWeightInput('');
      await Promise.all([loadDetail(selectedId), loadList()]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setSavingWeight(false);
    }
  };

  if (loading && !listData) return <LoadingState />;
  if (error && !listData) return <ErrorState message={error} onRetry={loadList} />;
  if (!listData) return null;

  if (selectedId) {
    if (detailLoading && !detail) return <LoadingState />;
    if (!detail) return <ErrorState message={error ?? undefined} onRetry={() => loadDetail(selectedId)} />;

    return (
      <div className="px-4 pb-24 space-y-4">
        <button
          type="button"
          onClick={() => {
            setSelectedId(null);
            setDetail(null);
          }}
          className="text-xs font-semibold text-accent min-h-[36px]"
        >
          {hinglish.trainerOps.backToMembers}
        </button>

        <Card className="space-y-3">
          <div className="flex items-start justify-between gap-2">
            <div>
              <h2 className="text-lg font-extrabold text-text">{detail.full_name}</h2>
              <p className="text-xs text-muted">
                Member #{detail.member_number} · {detail.goal_label}
              </p>
            </div>
            {detail.weight_delta_display && (
              <StatusPill label={detail.weight_delta_display} tone={detail.weight_delta_tone} />
            )}
          </div>

          <div className="grid grid-cols-7 gap-1.5">
            {detail.week_boxes.map((b) => (
              <div
                key={b.date_ist}
                className={`rounded-card py-1.5 text-center text-[11px] font-bold border ${
                  b.attended
                    ? 'bg-accent text-on-accent border-accent'
                    : 'bg-surface-2 text-muted border-white/10'
                }`}
              >
                {b.label}
              </div>
            ))}
          </div>
        </Card>

        {error && (
          <Card className="border-danger/40 bg-danger/10 text-xs font-semibold text-danger">
            {error}
          </Card>
        )}

        {/* Weight Log History + Add Form */}
        <Card className="space-y-3">
          <h3 className="text-sm font-bold text-text flex items-center gap-2">
            <Scale className="h-4 w-4 text-accent" />
            {hinglish.trainerOps.weighInTitle}
          </h3>

          <form onSubmit={handleAddWeight} className="flex gap-2">
            <input
              type="number"
              step="0.1"
              min={20}
              max={300}
              value={weightInput}
              onChange={(e) => setWeightInput(e.target.value)}
              placeholder={hinglish.trainerOps.addWeightPlaceholder}
              className="flex-1 min-h-[48px] rounded-card bg-surface-2 border border-white/10 px-3 text-sm text-text"
              required
            />
            <PrimaryButton
              type="submit"
              disabled={savingWeight || !weightInput}
              className="!w-auto px-4 text-xs"
            >
              {hinglish.trainerOps.addWeightBtn}
            </PrimaryButton>
          </form>

          {detail.weight_logs.length === 0 ? (
            <p className="text-xs text-muted">{hinglish.trainerOps.noWeights}</p>
          ) : (
            <div className="space-y-1.5">
              {detail.weight_logs.map((w) => (
                <div
                  key={w.id}
                  className="flex items-center justify-between rounded-card bg-surface-2 px-3 py-2 text-xs"
                >
                  <span className="text-muted">{w.date_display}</span>
                  <span className="font-bold text-text">{w.weight_kg} kg</span>
                </div>
              ))}
            </div>
          )}
        </Card>

        {/* Quick Actions for Workout & Diet */}
        <div className="grid grid-cols-1 gap-2.5">
          <SecondaryButton
            type="button"
            onClick={() => onOpenPlansForMember(detail.id)}
            className="w-full flex items-center justify-between px-4"
          >
            <span className="flex items-center gap-2 text-xs">
              <ClipboardList className="h-4 w-4 text-accent" />
              {hinglish.trainerOps.editWorkoutBtn}
            </span>
            <span className="text-[11px] text-muted">
              {detail.workout.has_plan ? detail.workout.muscle_group : 'Empty'}
            </span>
          </SecondaryButton>

          <SecondaryButton
            type="button"
            onClick={() => onOpenDietForMember(detail.id)}
            className="w-full flex items-center justify-between px-4"
          >
            <span className="flex items-center gap-2 text-xs">
              <Utensils className="h-4 w-4 text-accent" />
              {hinglish.trainerOps.editDietBtn}
            </span>
            <span className="text-[11px] text-muted">
              {detail.diet.has_diet ? `${detail.diet.computed_kcal} kcal` : 'Empty'}
            </span>
          </SecondaryButton>
        </div>
      </div>
    );
  }

  if (listData.members.length === 0) {
    return <EmptyState message={hinglish.trainerOps.noMembersAssigned} />;
  }

  return (
    <div className="px-4 pb-24 space-y-2.5">
      {listData.members.map((m) => (
        <button
          key={m.id}
          type="button"
          onClick={() => handleOpenMember(m.id)}
          className="w-full rounded-card bg-surface border border-white/[0.08] p-3.5 text-left space-y-2.5 active:bg-surface-2 transition"
        >
          <div className="flex items-start justify-between gap-2">
            <div className="min-w-0">
              <p className="truncate text-sm font-bold text-text">
                {m.full_name}{' '}
                <span className="text-xs font-normal text-muted">#{m.member_number}</span>
              </p>
              <p className="text-xs text-muted">{m.goal_label}</p>
            </div>
            <div className="flex items-center gap-1.5 shrink-0">
              {m.weight_delta_display && (
                <StatusPill label={m.weight_delta_display} tone={m.weight_delta_tone} />
              )}
              {m.attended_today && <StatusPill label="Aaj" tone="accent" />}
            </div>
          </div>

          {/* 7-segment weekly attendance */}
          <div className="grid grid-cols-7 gap-1">
            {m.week_boxes.map((b) => (
              <div
                key={b.date_ist}
                className={`rounded py-1 text-center text-[10px] font-bold ${
                  b.attended ? 'bg-accent text-on-accent' : 'bg-surface-2 text-muted'
                }`}
              >
                {b.label}
              </div>
            ))}
          </div>
        </button>
      ))}
    </div>
  );
}
