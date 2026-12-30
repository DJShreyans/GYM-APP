import { useCallback, useEffect, useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import {
  api,
  ApiError,
  ExerciseOut,
  TrainerMemberListItem,
} from '../../api/client';
import { hinglish } from '../../locales/hinglish';
import {
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
  PrimaryButton,
  SecondaryButton,
} from '../../components/ui';

interface DraftItem {
  exercise_id: string | null;
  exercise_name: string;
  sets: string;
  unit: 'reps' | 'seconds';
  value: string;
}

export function TrainerPlansScreen({
  initialMemberId,
}: {
  initialMemberId?: string | null;
}) {
  const [members, setMembers] = useState<TrainerMemberListItem[]>([]);
  const [exercises, setExercises] = useState<ExerciseOut[]>([]);
  const [memberId, setMemberId] = useState<string>(initialMemberId ?? '');
  const [muscleGroup, setMuscleGroup] = useState('Chest & Triceps');
  const [items, setItems] = useState<DraftItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  const loadMemberWorkout = useCallback(async (id: string) => {
    if (!id) return;
    try {
      const detail = await api.getTrainerMemberDetail(id);
      if (detail.workout.has_plan && detail.workout.items.length > 0) {
        setMuscleGroup(detail.workout.muscle_group || 'Full Body');
        setItems(
          detail.workout.items.map((it) => ({
            exercise_id: null,
            exercise_name: it.exercise_name,
            sets: String(it.sets),
            unit: it.duration_seconds !== null ? 'seconds' : 'reps',
            value: String(it.duration_seconds ?? it.reps ?? 10),
          })),
        );
      } else {
        setMuscleGroup('Chest & Triceps');
        setItems([
          { exercise_id: null, exercise_name: 'Bench press', sets: '4', unit: 'reps', value: '10' },
        ]);
      }
    } catch {
      // keep current draft
    }
  }, []);

  const bootstrap = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [mRes, exRes] = await Promise.all([
        api.getTrainerMembers(),
        api.getTrainerExercises(),
      ]);
      setMembers(mRes.members);
      setExercises(exRes);
      const targetId =
        initialMemberId && mRes.members.some((m) => m.id === initialMemberId)
          ? initialMemberId
          : mRes.members[0]?.id ?? '';
      setMemberId(targetId);
      if (targetId) {
        await loadMemberWorkout(targetId);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setLoading(false);
    }
  }, [initialMemberId, loadMemberWorkout]);

  useEffect(() => {
    bootstrap();
  }, [bootstrap]);

  const handleSelectMember = async (id: string) => {
    setMemberId(id);
    setSavedMsg(null);
    await loadMemberWorkout(id);
  };

  const addFromCatalog = (ex: ExerciseOut) => {
    setSavedMsg(null);
    setItems((prev) => [
      ...prev,
      {
        exercise_id: ex.id,
        exercise_name: ex.name,
        sets: '3',
        unit: ex.default_unit,
        value: ex.default_unit === 'seconds' ? '45' : '12',
      },
    ]);
  };

  const addCustomRow = () => {
    setSavedMsg(null);
    setItems((prev) => [
      ...prev,
      { exercise_id: null, exercise_name: '', sets: '3', unit: 'reps', value: '12' },
    ]);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!memberId || items.length === 0) return;
    setSaving(true);
    setError(null);
    setSavedMsg(null);
    try {
      await api.saveMemberWorkout(memberId, {
        muscle_group: muscleGroup,
        items: items.map((it) => ({
          exercise_id: it.exercise_id,
          exercise_name: it.exercise_name,
          sets: Math.max(1, Number(it.sets) || 3),
          reps: it.unit === 'reps' ? Math.max(1, Number(it.value) || 10) : null,
          duration_seconds: it.unit === 'seconds' ? Math.max(5, Number(it.value) || 30) : null,
        })),
      });
      setSavedMsg(hinglish.trainerOps.workoutSaved);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <LoadingState />;
  if (error && members.length === 0) return <ErrorState message={error} onRetry={bootstrap} />;
  if (members.length === 0) return <EmptyState message={hinglish.trainerOps.noMembersAssigned} />;

  return (
    <div className="px-4 pb-24 space-y-4">
      <form onSubmit={handleSave} className="space-y-4">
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

          <div>
            <label className="block text-xs text-muted mb-1">
              {hinglish.trainerOps.muscleGroupLabel}
            </label>
            <input
              type="text"
              value={muscleGroup}
              onChange={(e) => setMuscleGroup(e.target.value)}
              className="w-full min-h-[48px] rounded-card bg-surface-2 border border-white/10 px-3 text-sm text-text"
              required
            />
          </div>
        </Card>

        {/* Exercise Catalog Chips */}
        <Card className="space-y-2">
          <p className="text-xs font-semibold text-muted">{hinglish.trainerOps.addExerciseCatalog}</p>
          <div className="flex flex-wrap gap-1.5">
            {exercises.map((ex) => (
              <button
                key={ex.id}
                type="button"
                onClick={() => addFromCatalog(ex)}
                className="min-h-[36px] rounded-full bg-surface-2 border border-white/10 px-3 text-xs font-semibold text-text hover:border-accent/60"
              >
                + {ex.name}
              </button>
            ))}
          </div>
        </Card>

        {/* Draft Exercise Rows */}
        <div className="space-y-2.5">
          {items.map((it, idx) => (
            <Card key={idx} className="space-y-2.5">
              <div className="flex items-center gap-2">
                <input
                  type="text"
                  value={it.exercise_name}
                  onChange={(e) =>
                    setItems((prev) =>
                      prev.map((row, i) =>
                        i === idx ? { ...row, exercise_name: e.target.value } : row,
                      ),
                    )
                  }
                  placeholder="Exercise naam"
                  className="flex-1 min-h-[44px] rounded-card bg-surface-2 border border-white/10 px-3 text-sm font-semibold text-text"
                  required
                />
                <button
                  type="button"
                  onClick={() => setItems((prev) => prev.filter((_, i) => i !== idx))}
                  className="min-h-[44px] min-w-[44px] flex items-center justify-center rounded-card bg-danger/10 text-danger"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>

              <div className="grid grid-cols-3 gap-2">
                <div>
                  <label className="block text-[10px] text-muted mb-0.5">
                    {hinglish.trainerOps.setsLabel}
                  </label>
                  <input
                    type="number"
                    min={1}
                    max={20}
                    value={it.sets}
                    onChange={(e) =>
                      setItems((prev) =>
                        prev.map((row, i) => (i === idx ? { ...row, sets: e.target.value } : row)),
                      )
                    }
                    className="w-full min-h-[42px] rounded-card bg-surface-2 border border-white/10 px-2.5 text-sm text-text"
                  />
                </div>
                <div>
                  <label className="block text-[10px] text-muted mb-0.5">Unit</label>
                  <select
                    value={it.unit}
                    onChange={(e) =>
                      setItems((prev) =>
                        prev.map((row, i) =>
                          i === idx
                            ? { ...row, unit: e.target.value as 'reps' | 'seconds' }
                            : row,
                        ),
                      )
                    }
                    className="w-full min-h-[42px] rounded-card bg-surface-2 border border-white/10 px-2 text-xs text-text"
                  >
                    <option value="reps">{hinglish.trainerOps.repsLabel}</option>
                    <option value="seconds">{hinglish.trainerOps.secLabel}</option>
                  </select>
                </div>
                <div>
                  <label className="block text-[10px] text-muted mb-0.5">
                    {it.unit === 'reps' ? hinglish.trainerOps.repsLabel : hinglish.trainerOps.secLabel}
                  </label>
                  <input
                    type="number"
                    min={1}
                    value={it.value}
                    onChange={(e) =>
                      setItems((prev) =>
                        prev.map((row, i) => (i === idx ? { ...row, value: e.target.value } : row)),
                      )
                    }
                    className="w-full min-h-[42px] rounded-card bg-surface-2 border border-white/10 px-2.5 text-sm text-text"
                  />
                </div>
              </div>
            </Card>
          ))}
        </div>

        <SecondaryButton
          type="button"
          onClick={addCustomRow}
          className="w-full flex items-center justify-center gap-1.5 text-xs"
        >
          <Plus className="h-4 w-4 text-accent" />
          {hinglish.trainerOps.addCustomExercise}
        </SecondaryButton>

        {error && (
          <Card className="border-danger/40 bg-danger/10 text-xs font-semibold text-danger">
            {error}
          </Card>
        )}
        {savedMsg && (
          <Card className="border-success/40 bg-success/10 text-xs font-semibold text-success">
            {savedMsg}
          </Card>
        )}

        <PrimaryButton type="submit" disabled={saving || items.length === 0}>
          {saving ? hinglish.common.saving : hinglish.trainerOps.saveWorkoutBtn}
        </PrimaryButton>
      </form>
    </div>
  );
}
