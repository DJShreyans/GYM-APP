import { useState } from 'react';
import {
  BarChart3,
  BellRing,
  CalendarCheck,
  ClipboardList,
  Dumbbell,
  Home,
  IndianRupee,
  LogOut,
  MoreHorizontal,
  QrCode,
  Settings,
  User,
  Users,
  Utensils,
} from 'lucide-react';
import { GymPublic, RoleCode, UserSummary } from '../api/client';
import { hinglish } from '../locales/hinglish';
import {
  AppHeader,
  BottomNav,
  Card,
  NavTabItem,
  OfflineBanner,
  SecondaryButton,
  StatusPill,
} from '../components/ui';
import { OwnerSettingsScreen } from '../pages/owner/OwnerSettingsScreen';
import { OwnerMembersScreen } from '../pages/owner/OwnerMembersScreen';
import { OwnerFeesScreen } from '../pages/owner/OwnerFeesScreen';
import { RozKiReportScreen } from '../pages/owner/RozKiReportScreen';
import { AajAttendanceScreen } from '../pages/reception/AajAttendanceScreen';
import { FeesEntryScreen } from '../pages/reception/FeesEntryScreen';
import { RenewalListScreen } from '../pages/reception/RenewalListScreen';
import { ReceptionMoreScreen } from '../pages/reception/ReceptionMoreScreen';
import { MemberHomeScreen } from '../pages/member/MemberHomeScreen';
import { QrAttendanceScreen } from '../pages/member/QrAttendanceScreen';
import { WorkoutPlanScreen } from '../pages/member/WorkoutPlanScreen';
import { MemberProfileScreen } from '../pages/member/MemberProfileScreen';
import { ApneMembersScreen } from '../pages/trainer/ApneMembersScreen';
import { TrainerPlansScreen } from '../pages/trainer/TrainerPlansScreen';
import { TrainerDietScreen } from '../pages/trainer/TrainerDietScreen';
import { TrainerProfileScreen } from '../pages/trainer/TrainerProfileScreen';

export const ROLE_TABS: Record<RoleCode, NavTabItem[]> = {
  member: [
    { id: 'home', label: hinglish.roles.member.tabs.home, icon: Home },
    { id: 'workout', label: hinglish.roles.member.tabs.workout, icon: Dumbbell },
    { id: 'qr', label: hinglish.roles.member.tabs.qr, icon: QrCode },
    { id: 'profile', label: hinglish.roles.member.tabs.profile, icon: User },
  ],
  reception: [
    { id: 'aaj', label: hinglish.roles.reception.tabs.aaj, icon: CalendarCheck },
    { id: 'fees', label: hinglish.roles.reception.tabs.fees, icon: IndianRupee },
    { id: 'renewal', label: hinglish.roles.reception.tabs.renewal, icon: BellRing },
    { id: 'more', label: hinglish.roles.reception.tabs.more, icon: MoreHorizontal },
  ],
  trainer: [
    { id: 'members', label: hinglish.roles.trainer.tabs.members, icon: Users },
    { id: 'plans', label: hinglish.roles.trainer.tabs.plans, icon: ClipboardList },
    { id: 'diet', label: hinglish.roles.trainer.tabs.diet, icon: Utensils },
    { id: 'profile', label: hinglish.roles.trainer.tabs.profile, icon: User },
  ],
  owner: [
    { id: 'report', label: hinglish.roles.owner.tabs.report, icon: BarChart3 },
    { id: 'members', label: hinglish.roles.owner.tabs.members, icon: Users },
    { id: 'fees', label: hinglish.roles.owner.tabs.fees, icon: IndianRupee },
    { id: 'settings', label: hinglish.roles.owner.tabs.settings, icon: Settings },
  ],
};

function getTabMeta(role: RoleCode, tabId: string): { title: string; subtitle: string; body?: string } {
  const p = hinglish.placeholders;
  const key = `${role}:${tabId}`;
  switch (key) {
    case 'member:home':
      return { title: p.memberHomeTitle, subtitle: p.memberHomeSubtitle, body: p.memberHomeBody };
    case 'member:workout':
      return { title: p.workoutTitle, subtitle: p.workoutSubtitle, body: p.workoutBody };
    case 'member:qr':
      return { title: p.qrTitle, subtitle: p.qrSubtitle, body: p.qrBody };
    case 'member:profile':
      return { title: p.profileTitle, subtitle: p.profileSubtitle };
    case 'reception:aaj':
      return { title: p.receptionAajTitle, subtitle: p.receptionAajSubtitle, body: p.receptionAajBody };
    case 'reception:fees':
      return { title: p.receptionFeesTitle, subtitle: p.receptionFeesSubtitle, body: p.receptionFeesBody };
    case 'reception:renewal':
      return { title: p.receptionRenewalTitle, subtitle: p.receptionRenewalSubtitle, body: p.receptionRenewalBody };
    case 'reception:more':
      return { title: p.receptionMoreTitle, subtitle: p.receptionMoreSubtitle };
    case 'trainer:members':
      return { title: p.trainerMembersTitle, subtitle: p.trainerMembersSubtitle, body: p.trainerMembersBody };
    case 'trainer:plans':
      return { title: p.trainerPlansTitle, subtitle: p.trainerPlansSubtitle, body: p.trainerPlansBody };
    case 'trainer:diet':
      return { title: p.trainerDietTitle, subtitle: p.trainerDietSubtitle, body: p.trainerDietBody };
    case 'trainer:profile':
      return { title: p.trainerProfileTitle, subtitle: p.trainerProfileSubtitle };
    case 'owner:report':
      return { title: p.ownerReportTitle, subtitle: p.ownerReportSubtitle, body: p.ownerReportBody };
    case 'owner:members':
      return { title: p.ownerMembersTitle, subtitle: p.ownerMembersSubtitle, body: p.ownerMembersBody };
    case 'owner:fees':
      return { title: p.ownerFeesTitle, subtitle: p.ownerFeesSubtitle, body: p.ownerFeesBody };
    case 'owner:settings':
      return { title: hinglish.ownerSettings.title, subtitle: hinglish.ownerSettings.subtitle };
    default:
      return { title: role, subtitle: '' };
  }
}

export function RoleShell({
  user,
  gym,
  offline,
  onGymUpdated,
  onLogout,
}: {
  user: UserSummary;
  gym: GymPublic;
  offline: boolean;
  onGymUpdated: () => void;
  onLogout: () => void;
}) {
  const tabs = ROLE_TABS[user.active_role];
  const [activeTab, setActiveTab] = useState<string>(tabs[0].id);
  const [dynamicSubtitle, setDynamicSubtitle] = useState<string | null>(null);
  const [feesInitialMemberId, setFeesInitialMemberId] = useState<string | null>(null);
  const [trainerTargetMemberId, setTrainerTargetMemberId] = useState<string | null>(null);

  const safeTab = tabs.some((t) => t.id === activeTab) ? activeTab : tabs[0].id;
  const meta = getTabMeta(user.active_role, safeTab);

  const handleSelectTab = (id: string) => {
    setDynamicSubtitle(null);
    setActiveTab(id);
  };

  const renderBody = () => {
    if (user.active_role === 'member') {
      if (safeTab === 'home') {
        return (
          <MemberHomeScreen
            gym={gym}
            user={user}
            onGoToQr={() => handleSelectTab('qr')}
            onSubtitleData={setDynamicSubtitle}
          />
        );
      }
      if (safeTab === 'workout') {
        return <WorkoutPlanScreen onSubtitleData={setDynamicSubtitle} />;
      }
      if (safeTab === 'qr') {
        return <QrAttendanceScreen />;
      }
      if (safeTab === 'profile') {
        return <MemberProfileScreen onLogout={onLogout} />;
      }
    }

    if (user.active_role === 'trainer') {
      if (safeTab === 'members') {
        return (
          <ApneMembersScreen
            onOpenPlansForMember={(id) => {
              setTrainerTargetMemberId(id);
              setDynamicSubtitle(null);
              setActiveTab('plans');
            }}
            onOpenDietForMember={(id) => {
              setTrainerTargetMemberId(id);
              setDynamicSubtitle(null);
              setActiveTab('diet');
            }}
            onSubtitleData={setDynamicSubtitle}
          />
        );
      }
      if (safeTab === 'plans') {
        return <TrainerPlansScreen initialMemberId={trainerTargetMemberId} />;
      }
      if (safeTab === 'diet') {
        return (
          <TrainerDietScreen
            initialMemberId={trainerTargetMemberId}
            onSubtitleData={setDynamicSubtitle}
          />
        );
      }
      if (safeTab === 'profile') {
        return <TrainerProfileScreen user={user} onLogout={onLogout} />;
      }
    }

    if (user.active_role === 'owner') {
      if (safeTab === 'report') {
        return (
          <RozKiReportScreen
            onOpenFees={() => handleSelectTab('fees')}
            onSubtitleData={setDynamicSubtitle}
          />
        );
      }
      if (safeTab === 'settings') {
        return <OwnerSettingsScreen onGymUpdated={onGymUpdated} onLogout={onLogout} />;
      }
      if (safeTab === 'members') {
        return <OwnerMembersScreen />;
      }
      if (safeTab === 'fees') {
        return <OwnerFeesScreen />;
      }
    }

    if (user.active_role === 'reception') {
      if (safeTab === 'aaj') {
        return <AajAttendanceScreen onSubtitleData={setDynamicSubtitle} />;
      }
      if (safeTab === 'fees') {
        return <FeesEntryScreen plans={gym.plans} initialMemberId={feesInitialMemberId} />;
      }
      if (safeTab === 'renewal') {
        return <RenewalListScreen onSubtitleData={setDynamicSubtitle} />;
      }
      if (safeTab === 'more') {
        return (
          <ReceptionMoreScreen
            onOpenFeesForMember={(memberId) => {
              setFeesInitialMemberId(memberId);
              setDynamicSubtitle(null);
              setActiveTab('fees');
            }}
            onLogout={onLogout}
          />
        );
      }
    }

    return (
      <div className="px-4 space-y-4">
        <Card className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div>
              <p className="text-sm font-bold text-text">{user.full_name}</p>
              <p className="text-xs text-muted">{user.phone_e164}</p>
            </div>
            <StatusPill label={user.active_role_label} tone="accent" />
          </div>
          {meta.body && (
            <p className="text-xs leading-relaxed text-muted border-t border-white/[0.08] pt-3">
              {meta.body}
            </p>
          )}
        </Card>

        {safeTab === 'profile' && (
          <SecondaryButton
            type="button"
            onClick={onLogout}
            className="w-full flex items-center justify-center gap-2 text-danger border-danger/30"
          >
            <LogOut className="h-4 w-4" />
            {hinglish.common.logout}
          </SecondaryButton>
        )}
      </div>
    );
  };

  return (
    <div className="min-h-screen pb-20">
      <OfflineBanner offline={offline} />
      <AppHeader
        gymName={gym.name}
        roleLabel={user.active_role_label}
        title={meta.title}
        subtitle={dynamicSubtitle ?? meta.subtitle}
        demoMode={gym.demo_mode}
      />

      {renderBody()}

      <BottomNav items={tabs} activeId={safeTab} onSelect={handleSelectTab} />
    </div>
  );
}
