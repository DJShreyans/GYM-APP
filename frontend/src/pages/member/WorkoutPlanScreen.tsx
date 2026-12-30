import { useCallback, useEffect, useState } from 'react';
import { Check } from 'lucide-react';
import { api, ApiError, WorkoutTodayOut } from '../../api/client';
import { hinglish } from '../../locales/hinglish';
import {
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
  PrimaryButton,
  StatusPill,
} from '../../components/ui';

export function WorkoutPlanScreen({
  onSubtitleData,
}: {
  onSubtitleData?: (subtitle: string) => void;
}) {
  const [data, setData] = useState<WorkoutTodayOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [toggling, setToggling] = useState(false);

  const loadWorkout = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getWorkoutToday();
      setData(res);
      if (res.has_plan && res.muscle_group) {
        onSubtitleData?.(
          `${res.muscle_group}${res.trainer_name ? ` · Trainer ${res.trainer_name}` : ''}`,
        );
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setLoading(false);
    }
  }, [onSubtitleData]);

  useEffect(() => {
    loadWorkout();
  }, [loadWorkout]);

  const handleToggle = async (itemId: string) => {
    if (toggling) return;
    setToggling(true);
    setError(null);
    try {
      const updated = await api.toggleWorkoutItem(itemId);
      setData(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setToggling(false);
    }
  };

  if (loading && !data) return <LoadingState />;
  if (error && !data) return <ErrorState message={error} onRetry={loadWorkout} />;
  if (!data) return null;

  if (!data.has_plan || data.items.length === 0) {
    return <EmptyState message={hinglish.memberWorkout.noPlanMsg} />;
  }

  const pct =
    data.total_count > 0 ? Math.round((data.completed_count / data.total_count) * 100) : 0;
  const currentItem = data.items.find((i) => i.is_current) ?? null;

  return (
    <div className="px-4 pb-24 space-y-4">
      <Card className="space-y-2.5">
        <div className="flex items-center justify-between text-xs font-bold">
          <span className="text-text">
            {hinglish.memberWorkout.progressPrefix} {data.completed_count}/{data.total_count}
          </span>
          <span className="text-accent">{pct}%</span>
        </div>
        <div className="h-2.5 w-full rounded-full bg-surface-2 overflow-hidden">
          <div
            className="h-full rounded-full bg-accent transition-all duration-300"
            style={{ width: `${pct}%` }}
          />
        </div>
      </Card>

      {error && (
        <Card className="border-danger/40 bg-danger/10 text-xs font-semibold text-danger">
          {error}
        </Card>
      )}

      <div className="space-y-2">
        {data.items.map((item) => (
          <button
            key={item.id}
            type="button"
            disabled={toggling}
            onClick={() => handleToggle(item.id)}
            className={`w-full min-h-[60px] flex items-center justify-between gap-3 rounded-card border px-3.5 py-3 text-left transition ${
              item.is_current
                ? 'bg-surface border-accent'
                : 'bg-surface border-white/[0.08]'
            }`}
          >
            <div className="flex items-center gap-3 min-w-0">
              <div
                className={`h-7 w-7 shrink-0 rounded-full border flex items-center justify-center ${
                  item.completed_today
                    ? 'bg-success border-success text-on-accent'
                    : item.is_current
                    ? 'border-accent text-accent'
                    : 'border-white/20 text-transparent'
                }`}
              >
                <Check className="h-4 w-4" />
              </div>
              <div className="min-w-0">
                <p
                  className={`truncate text-sm font-bold ${
                    item.completed_today ? 'line-through text-muted' : 'text-text'
                  }`}
                >
                  {item.exercise_name}
                </p>
                <p className="text-xs text-muted">{item.prescription_display}</p>
              </div>
            </div>
            {item.is_current && (
              <StatusPill label={hinglish.memberWorkout.abhiTag} tone="accent" />
            )}
          </button>
        ))}
      </div>

      {currentItem ? (
        <PrimaryButton
          type="button"
          disabled={toggling}
          onClick={() => handleToggle(currentItem.id)}
        >
          {hinglish.memberWorkout.setCompleteBtn}
        </PrimaryButton>
      ) : (
        <Card className="border-success/40 bg-success/10 text-center text-sm font-bold text-success">
          {hinglish.memberWorkout.allDoneMsg}
        </Card>
      )}
    </div>
  );
}
