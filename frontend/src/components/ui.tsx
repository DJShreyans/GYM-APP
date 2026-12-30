import React from 'react';
import { WifiOff, AlertTriangle, Inbox } from 'lucide-react';
import { hinglish } from '../locales/hinglish';

interface HeaderProps {
  gymName: string;
  roleLabel: string;
  title: string;
  subtitle?: string;
  demoMode?: boolean;
}

export function AppHeader({ gymName, roleLabel, title, subtitle, demoMode }: HeaderProps) {
  return (
    <header className="px-4 pt-5 pb-3">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-accent">
          {gymName.toUpperCase()} · {roleLabel.toUpperCase()}
        </span>
        {demoMode && (
          <span className="rounded-full bg-surface-2 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-warning border border-warning/30">
            {hinglish.common.demoBadge}
          </span>
        )}
      </div>
      <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-text leading-tight">
        {title}
      </h1>
      {subtitle && <p className="mt-1 text-sm text-muted">{subtitle}</p>}
    </header>
  );
}

export function Card({
  children,
  className = '',
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={`rounded-card bg-surface border border-white/[0.08] p-4 ${className}`}>
      {children}
    </div>
  );
}

export function PrimaryButton({
  children,
  className = '',
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      {...props}
      className={`w-full min-h-[48px] rounded-card bg-accent px-4 py-3 text-sm font-bold text-on-accent accent-glow transition active:scale-[0.99] disabled:opacity-50 disabled:cursor-not-allowed ${className}`}
    >
      {children}
    </button>
  );
}

export function SecondaryButton({
  children,
  className = '',
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      {...props}
      className={`min-h-[48px] rounded-card bg-surface-2 border border-white/10 px-4 py-3 text-sm font-semibold text-text transition active:scale-[0.99] disabled:opacity-50 ${className}`}
    >
      {children}
    </button>
  );
}

export type PillTone = 'neutral' | 'success' | 'warning' | 'amber' | 'danger' | 'info' | 'accent';

const PILL_CLASSES: Record<PillTone, string> = {
  neutral: 'bg-surface-2 text-muted border-white/10',
  success: 'bg-success/15 text-success border-success/30',
  warning: 'bg-warning/15 text-warning border-warning/30',
  amber: 'bg-warning-amber/15 text-warning-amber border-warning-amber/30',
  danger: 'bg-danger/15 text-danger border-danger/30',
  info: 'bg-info/15 text-info border-info/30',
  accent: 'bg-accent/15 text-accent border-accent/30',
};

export function StatusPill({
  label,
  tone = 'neutral',
}: {
  label: string;
  tone?: PillTone;
}) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap ${PILL_CLASSES[tone]}`}
    >
      {label}
    </span>
  );
}

const AVATAR_TONES = [
  'bg-accent/20 text-accent',
  'bg-info/20 text-info',
  'bg-success/20 text-success',
  'bg-warning/20 text-warning',
];

function getInitials(name: string): string {
  const parts = name.trim().split(/\s+/);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

export function ListRow({
  name,
  detail,
  pill,
  onClick,
}: {
  name: string;
  detail: string;
  pill?: { label: string; tone?: PillTone };
  onClick?: () => void;
}) {
  const toneIndex = name.split('').reduce((acc, ch) => acc + ch.charCodeAt(0), 0) % AVATAR_TONES.length;
  const Wrapper = onClick ? 'button' : 'div';
  return (
    <Wrapper
      type={onClick ? 'button' : undefined}
      onClick={onClick}
      className={`w-full min-h-[56px] flex items-center justify-between gap-3 rounded-card bg-surface border border-white/[0.08] px-3.5 py-2.5 text-left ${
        onClick ? 'active:bg-surface-2 transition' : ''
      }`}
    >
      <div className="flex items-center gap-3 min-w-0">
        <div
          className={`h-10 w-10 shrink-0 rounded-full flex items-center justify-center text-xs font-bold ${AVATAR_TONES[toneIndex]}`}
        >
          {getInitials(name)}
        </div>
        <div className="min-w-0">
          <div className="truncate text-sm font-semibold text-text">{name}</div>
          <div className="truncate text-xs text-muted">{detail}</div>
        </div>
      </div>
      {pill && <StatusPill label={pill.label} tone={pill.tone} />}
    </Wrapper>
  );
}

export interface NavTabItem {
  id: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

export function BottomNav({
  items,
  activeId,
  onSelect,
}: {
  items: NavTabItem[];
  activeId: string;
  onSelect: (id: string) => void;
}) {
  return (
    <nav
      aria-label="Primary navigation"
      className="fixed bottom-0 left-1/2 z-30 w-full max-w-[430px] -translate-x-1/2 border-t border-white/10 bg-bg/95 backdrop-blur-md px-2 pb-[env(safe-area-inset-bottom)]"
    >
      <div className="grid grid-cols-4">
        {items.map((item) => {
          const Icon = item.icon;
          const active = item.id === activeId;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onSelect(item.id)}
              className={`min-h-[56px] flex flex-col items-center justify-center gap-1 text-[11px] font-semibold transition ${
                active ? 'text-accent' : 'text-muted'
              }`}
            >
              <Icon className="h-5 w-5" />
              <span>{item.label}</span>
            </button>
          );
        })}
      </div>
    </nav>
  );
}

export function OfflineBanner({ offline }: { offline: boolean }) {
  if (!offline) return null;
  return (
    <div className="mx-4 mt-2 flex items-center gap-2 rounded-card border border-warning/30 bg-warning/15 px-3 py-2 text-xs font-medium text-warning">
      <WifiOff className="h-4 w-4 shrink-0" />
      <span>{hinglish.common.offlineNotice}</span>
    </div>
  );
}

export function LoadingState({ label = hinglish.common.loading }: { label?: string }) {
  return (
    <div className="px-4 space-y-3" role="status" aria-live="polite">
      <div className="h-24 animate-pulse rounded-card bg-surface" />
      <div className="h-16 animate-pulse rounded-card bg-surface" />
      <p className="text-center text-xs text-muted">{label}</p>
    </div>
  );
}

export function EmptyState({ message = hinglish.common.emptyDefault }: { message?: string }) {
  return (
    <Card className="mx-4 flex flex-col items-center justify-center py-8 text-center">
      <Inbox className="h-8 w-8 text-muted mb-2" />
      <p className="text-sm text-muted">{message}</p>
    </Card>
  );
}

export function ErrorState({
  message = hinglish.common.errorDefault,
  onRetry,
}: {
  message?: string;
  onRetry?: () => void;
}) {
  return (
    <Card className="mx-4 border-danger/30 bg-danger/10 space-y-3">
      <div className="flex items-start gap-2 text-danger">
        <AlertTriangle className="h-5 w-5 shrink-0 mt-0.5" />
        <p className="text-sm font-medium">{message}</p>
      </div>
      {onRetry && (
        <SecondaryButton onClick={onRetry} className="w-full">
          {hinglish.common.retry}
        </SecondaryButton>
      )}
    </Card>
  );
}
