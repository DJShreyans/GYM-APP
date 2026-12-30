import { useEffect, useState } from 'react';
import { LogOut, Users } from 'lucide-react';
import { api, UserSummary } from '../../api/client';
import { hinglish } from '../../locales/hinglish';
import { Card, SecondaryButton, StatusPill } from '../../components/ui';

export function TrainerProfileScreen({
  user,
  onLogout,
}: {
  user: UserSummary;
  onLogout: () => void;
}) {
  const [counts, setCounts] = useState<{ assigned: number; today: number } | null>(null);

  useEffect(() => {
    api
      .getTrainerMembers()
      .then((res) => setCounts({ assigned: res.assigned_count, today: res.attended_today_count }))
      .catch(() => {});
  }, []);

  return (
    <div className="px-4 pb-24 space-y-4">
      <Card className="flex items-center justify-between">
        <div>
          <p className="text-base font-extrabold text-text">{user.full_name}</p>
          <p className="text-xs text-muted">{user.phone_e164}</p>
        </div>
        <StatusPill label={user.active_role_label} tone="accent" />
      </Card>

      {counts && (
        <Card className="flex items-center gap-3">
          <div className="h-11 w-11 rounded-card bg-accent/15 text-accent flex items-center justify-center">
            <Users className="h-5 w-5" />
          </div>
          <div>
            <p className="text-xs text-muted">{hinglish.trainerOps.membersTitle}</p>
            <p className="text-sm font-bold text-text">
              {counts.assigned} assigned · aaj {counts.today} aaye
            </p>
          </div>
        </Card>
      )}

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
