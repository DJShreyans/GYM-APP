import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { RoleShell, ROLE_TABS } from './RoleShell';
import { GymPublic, RoleCode, UserSummary } from '../api/client';

const mockGym: GymPublic = {
  id: 'gym-1',
  name: 'Aapka Gym',
  logo_url: null,
  accent_color: '#C6F432',
  opening_time: '05:30:00',
  demo_mode: true,
  plans: [],
};

function makeUser(role: RoleCode, label: string): UserSummary {
  return {
    id: 'user-1',
    gym_id: 'gym-1',
    phone_e164: '+919800000001',
    full_name: 'Test User',
    active_role: role,
    active_role_label: label,
    assigned_roles: [{ code: role, label }],
  };
}

describe('RoleShell tab isolation', () => {
  it('defines exact 4 tabs for every role', () => {
    expect(ROLE_TABS.member.map((t) => t.label)).toEqual(['Home', 'Workout', 'QR', 'Profile']);
    expect(ROLE_TABS.reception.map((t) => t.label)).toEqual(['Aaj', 'Fees', 'Renewal', 'More']);
    expect(ROLE_TABS.trainer.map((t) => t.label)).toEqual(['Members', 'Plans', 'Diet', 'Profile']);
    expect(ROLE_TABS.owner.map((t) => t.label)).toEqual(['Report', 'Members', 'Fees', 'Settings']);
  });

  it('renders only Member tabs and header for Member role', () => {
    const html = renderToStaticMarkup(
      <RoleShell
        user={makeUser('member', 'Member')}
        gym={mockGym}
        offline={false}
        onGymUpdated={() => {}}
        onLogout={() => {}}
      />,
    );
    expect(html).toContain('AAPKA GYM · MEMBER');
    expect(html).toContain('Home');
    expect(html).toContain('Workout');
    expect(html).toContain('QR');
    expect(html).toContain('Profile');
    expect(html).not.toContain('>Renewal<');
    expect(html).not.toContain('>Settings<');
    expect(html).not.toContain('>Report<');
  });

  it('renders only Trainer tabs and zero money tabs for Trainer role', () => {
    const html = renderToStaticMarkup(
      <RoleShell
        user={makeUser('trainer', 'Trainer')}
        gym={mockGym}
        offline={false}
        onGymUpdated={() => {}}
        onLogout={() => {}}
      />,
    );
    expect(html).toContain('AAPKA GYM · TRAINER');
    expect(html).toContain('Members');
    expect(html).toContain('Plans');
    expect(html).toContain('Diet');
    expect(html).toContain('Profile');
    expect(html).not.toContain('>Fees<');
    expect(html).not.toContain('>Settings<');
    expect(html).not.toContain('>Report<');
  });

  it('renders Malik header and Owner tabs for Owner role', () => {
    const html = renderToStaticMarkup(
      <RoleShell
        user={makeUser('owner', 'Malik')}
        gym={mockGym}
        offline={false}
        onGymUpdated={() => {}}
        onLogout={() => {}}
      />,
    );
    expect(html).toContain('AAPKA GYM · MALIK');
    expect(html).toContain('Report');
    expect(html).toContain('Members');
    expect(html).toContain('Fees');
    expect(html).toContain('Settings');
  });
});
