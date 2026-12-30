export type RoleCode = 'member' | 'reception' | 'trainer' | 'owner';

export interface RoleOption {
  code: RoleCode;
  label: string;
}

export interface PlanPublic {
  id: string;
  name: string;
  duration_months: number;
  price_paise: number;
  price_display: string;
  includes_text: string;
  badge_text: string | null;
  includes_diet_plan: boolean;
  includes_trainer_support: boolean;
  includes_qr_entry: boolean;
  is_default_selected: boolean;
}

export interface GymPublic {
  id: string;
  name: string;
  logo_url: string | null;
  accent_color: string;
  opening_time: string;
  demo_mode: boolean;
  plans: PlanPublic[];
}

export interface UserSummary {
  id: string;
  gym_id: string;
  phone_e164: string;
  full_name: string;
  active_role: RoleCode;
  active_role_label: string;
  assigned_roles: RoleOption[];
}

export interface OtpRequestOut {
  message: string;
  expires_in_seconds: number;
  resend_after_seconds: number;
  demo_otp_hint?: string | null;
}

export interface OtpVerifyOut {
  status: 'authenticated' | 'select_role';
  user?: UserSummary | null;
  role_selection_token?: string | null;
  available_roles: RoleOption[];
}

export interface GymSettings {
  id: string;
  name: string;
  logo_url: string | null;
  accent_color: string;
  opening_time: string;
  weekly_off_weekday: number | null;
  morning_cutoff_time: string;
  latitude: number | null;
  longitude: number | null;
  checkin_radius_m: number;
  gate_qr_token: string;
  gate_qr_svg_data_url: string;
}

export interface PlanAdmin extends PlanPublic {
  is_active: boolean;
  sort_order: number;
}

export interface StaffMember {
  id: string;
  phone_e164: string;
  full_name: string;
  is_active: boolean;
  roles: RoleOption[];
}

export interface TrainerAssignment {
  member_id: string;
  member_number: number;
  member_name: string;
  trainer_user_id: string | null;
  trainer_name: string | null;
}

export interface SettingsBundle {
  gym: GymSettings;
  plans: PlanAdmin[];
  staff: StaffMember[];
  trainer_assignments: TrainerAssignment[];
}

export interface TodayAttendanceRow {
  id: string;
  member_id: string;
  member_number: number;
  member_name: string;
  checked_in_at: string;
  time_display: string;
  batch: 'morning' | 'evening';
  source: 'qr' | 'manual';
  marked_by_name: string | null;
  has_personal_trainer: boolean;
}

export interface ExpiredScanAlert {
  id: string;
  member_id: string;
  member_number: number;
  member_name: string;
  time_display: string;
  scanned_at: string;
}

export interface TodayAttendanceOut {
  date_ist: string;
  date_display: string;
  opening_time_display: string;
  total_count: number;
  morning_count: number;
  evening_count: number;
  rows: TodayAttendanceRow[];
  expired_alerts: ExpiredScanAlert[];
}

export interface MemberSearchItem {
  member_id: string;
  member_number: number;
  full_name: string;
  phone_e164: string;
  phone_masked: string;
  goal: string | null;
  has_personal_trainer: boolean;
  status_code: 'active' | 'expiring_soon' | 'expired' | 'none';
  status_label: string;
  current_plan_name: string | null;
  current_start_date: string | null;
  current_end_date: string | null;
  active_membership_id: string | null;
  pending_paise: number;
  pending_display: string;
  next_start_date: string;
}

export interface PaymentRecord {
  id: string;
  membership_id: string;
  member_id: string;
  member_number: number;
  member_name: string;
  plan_name: string;
  amount_paise: number;
  amount_display: string;
  mode: string;
  upi_ref: string | null;
  is_reversal: boolean;
  reversed_payment_id: string | null;
  reversal_reason: string | null;
  already_reversed: boolean;
  recorded_by_name: string | null;
  paid_at: string;
  paid_date_ist: string;
  pending_paise: number;
  pending_display: string;
  whatsapp_receipt_url: string | null;
  deduplicated: boolean;
}

export interface RenewalItem {
  member_id: string;
  member_number: number;
  full_name: string;
  phone_e164: string;
  phone_masked: string;
  membership_id: string;
  plan_name: string;
  end_date: string;
  days_left: number;
  pill_label: string;
  pill_tone: 'danger' | 'warning' | 'warning_amber' | 'neutral';
  reminded_today: boolean;
  whatsapp_opt_in: boolean;
}

export interface RenewalListOut {
  tab: 'upcoming' | 'lapsed';
  upcoming_count: number;
  lapsed_count: number;
  items: RenewalItem[];
}

export interface ReminderSendOut {
  member_id: string;
  member_name: string;
  sent: boolean;
  already_reminded_today: boolean;
  message_preview: string;
  whatsapp_url: string | null;
}

export interface OwnerMemberRow {
  member_id: string;
  member_number: number;
  full_name: string;
  phone_e164: string;
  goal: string | null;
  status_label: string;
  status_tone: 'success' | 'warning' | 'danger' | 'neutral';
  plan_name: string | null;
  end_date: string | null;
  pending_paise: number;
  pending_display: string;
  trainer_name: string | null;
}

export interface OwnerFeesLedgerOut {
  total_collected_paise: number;
  total_collected_display: string;
  total_pending_paise: number;
  total_pending_display: string;
  payments: PaymentRecord[];
  pending_members: MemberSearchItem[];
}

export interface CsvPreviewRow {
  row_number: number;
  full_name: string;
  phone_raw: string;
  phone_e164: string | null;
  member_number: number | null;
  plan_name: string | null;
  start_date: string | null;
  end_date: string | null;
  paid_paise: number;
  pending_paise: number;
  valid: boolean;
  errors: string[];
  warnings: string[];
}

export interface CsvPreviewOut {
  total_rows: number;
  valid_rows: number;
  invalid_rows: number;
  rows: CsvPreviewRow[];
}

export interface CsvCommitOut {
  imported_members: number;
  imported_memberships: number;
  skipped_rows: number;
}

export interface MemberMembershipSummary {
  membership_id: string;
  plan_name: string;
  start_date: string;
  end_date: string;
  days_left: number;
  status: 'active' | 'expiring_soon' | 'expired';
  price_paise: number;
  paid_paise: number;
  pending_paise: number;
  pending_display: string;
}

export interface MemberHomeOut {
  member_id: string;
  member_number: number;
  full_name: string;
  phone_e164: string;
  goal: string | null;
  has_active_plan: boolean;
  active_membership: MemberMembershipSummary | null;
  streak_days: number;
  attended_today: boolean;
  next_start_date: string;
}

export interface JoiningOrderOut {
  order_id: string;
  membership_id: string;
  plan_name: string;
  start_date: string;
  end_date: string;
  amount_paise: number;
  amount_display: string;
  provider: string;
  status: string;
}

export interface JoiningOrderStatusOut {
  order_id: string;
  membership_id: string;
  membership_status: 'pending_payment' | 'active' | 'payment_failed' | 'cancelled';
  payment_recorded: boolean;
  welcome_message: string | null;
}

export interface WeekDayBox {
  label: string;
  date_ist: string;
  attended: boolean;
  is_today: boolean;
  is_weekly_off: boolean;
}

export interface StreakOut {
  streak_days: number;
  attended_today: boolean;
  today_time_display: string | null;
  today_batch: string | null;
  week_boxes: WeekDayBox[];
}

export interface QrScanOut {
  outcome: 'checked_in' | 'already_checked_in' | 'expired' | 'location_required' | 'out_of_range' | 'invalid_qr';
  message: string;
  time_display: string | null;
  batch: string | null;
  distance_meters: number | null;
  streak: StreakOut;
}

export interface WorkoutItemOut {
  id: string;
  exercise_name: string;
  sets: number;
  reps: number | null;
  duration_seconds: number | null;
  prescription_display: string;
  completed_today: boolean;
  is_current: boolean;
}

export interface WorkoutTodayOut {
  has_plan: boolean;
  muscle_group: string | null;
  trainer_name: string | null;
  completed_count: number;
  total_count: number;
  items: WorkoutItemOut[];
}

export interface MemberProfileOut {
  member_id: string;
  member_number: number;
  full_name: string;
  phone_e164: string;
  goal: string | null;
  payments: {
    id: string;
    plan_name: string;
    amount_paise: number;
    amount_display: string;
    mode: string;
    is_reversal: boolean;
    paid_date_ist: string;
  }[];
  diet: {
    has_diet: boolean;
    trainer_name: string | null;
    target_kcal: number | null;
    computed_kcal: number;
    protein_g: number;
    carbs_g: number;
    fat_g: number;
    meals: { slot: string; items_text: string; kcal: number }[];
  };
}

export interface TrainerWeekBox {
  label: string;
  date_ist: string;
  attended: boolean;
}

export interface TrainerMemberListItem {
  id: string;
  member_number: number;
  full_name: string;
  goal: string | null;
  goal_label: string;
  attended_today: boolean;
  week_boxes: TrainerWeekBox[];
  latest_weight_kg: number | null;
  weight_delta_kg: number | null;
  weight_delta_display: string | null;
  weight_delta_tone: 'success' | 'warning' | 'danger' | 'info' | 'neutral';
}

export interface TrainerMembersOut {
  assigned_count: number;
  attended_today_count: number;
  members: TrainerMemberListItem[];
}

export interface WeightLogOut {
  id: string;
  weight_kg: number;
  recorded_at: string;
  date_display: string;
}

export interface ExerciseOut {
  id: string;
  name: string;
  muscle_group: string;
  default_unit: 'reps' | 'seconds';
}

export interface TrainerWorkoutItemOut {
  id: string;
  exercise_name: string;
  sets: number;
  reps: number | null;
  duration_seconds: number | null;
  prescription_display: string;
}

export interface TrainerWorkoutPlanOut {
  has_plan: boolean;
  muscle_group: string | null;
  items: TrainerWorkoutItemOut[];
}

export interface TrainerMealOut {
  slot: 'breakfast' | 'lunch' | 'snack' | 'dinner';
  items_text: string;
  kcal: number;
}

export interface TrainerDietPlanOut {
  has_diet: boolean;
  target_kcal: number | null;
  computed_kcal: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  sent_to_member_at: string | null;
  meals: TrainerMealOut[];
}

export interface TrainerMemberDetailOut {
  id: string;
  member_number: number;
  full_name: string;
  goal: string | null;
  goal_label: string;
  attended_today: boolean;
  week_boxes: TrainerWeekBox[];
  latest_weight_kg: number | null;
  weight_delta_kg: number | null;
  weight_delta_display: string | null;
  weight_delta_tone: 'success' | 'warning' | 'danger' | 'info' | 'neutral';
  weight_logs: WeightLogOut[];
  workout: TrainerWorkoutPlanOut;
  diet: TrainerDietPlanOut;
}

export interface WeekBarOut {
  label: string;
  date_ist: string;
  count: number;
  is_today: boolean;
  is_weekly_off: boolean;
}

export interface OwnerDailyReportOut {
  date_ist: string;
  date_display: string;
  total_fees_paise: number;
  total_fees_display: string;
  cash_paise: number;
  cash_display: string;
  upi_paise: number;
  upi_display: string;
  pending_paise: number;
  pending_display: string;
  aaj_aaye: number;
  naye_member: number;
  renewals: number;
  week_bars: WeekBarOut[];
  trend_caption: string;
}

export interface GayabMemberOut {
  member_id: string;
  member_number: number;
  full_name: string;
  phone_e164: string;
  phone_masked: string;
  plan_name: string;
  end_date: string;
  last_visit_date: string | null;
  days_absent: number;
  last_visit_label: string;
  pill_label: string;
  contacted_today: boolean;
  whatsapp_opt_in: boolean;
}

export interface GayabListOut {
  count: number;
  default_message: string;
  items: GayabMemberOut[];
}

export interface GayabSendOut {
  logged_count: number;
  items: {
    member_id: string;
    member_name: string;
    phone_masked: string;
    whatsapp_url: string | null;
    already_contacted_today: boolean;
  }[];
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === 'string') {
        message = data.detail;
      }
    } catch {
      // ignore non-json body
    }
    throw new ApiError(res.status, message);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getPublicGym: () => request<GymPublic>('/api/v1/public/gym'),
  requestOtp: (phone: string, fullName?: string) =>
    request<OtpRequestOut>('/api/v1/auth/otp/request', {
      method: 'POST',
      body: JSON.stringify({ phone, full_name: fullName || undefined }),
    }),
  verifyOtp: (phone: string, otp: string, fullName?: string) =>
    request<OtpVerifyOut>('/api/v1/auth/otp/verify', {
      method: 'POST',
      body: JSON.stringify({ phone, otp, full_name: fullName || undefined }),
    }),
  selectRole: (roleSelectionToken: string, role: RoleCode) =>
    request<OtpVerifyOut>('/api/v1/auth/select-role', {
      method: 'POST',
      body: JSON.stringify({ role_selection_token: roleSelectionToken, role }),
    }),
  logout: () => request<{ ok: boolean }>('/api/v1/auth/logout', { method: 'POST' }),
  me: () => request<UserSummary>('/api/v1/auth/me'),
  getOwnerSettings: () => request<SettingsBundle>('/api/v1/owner/settings'),
  updateGymSettings: (payload: Record<string, unknown>) =>
    request<GymSettings>('/api/v1/owner/settings/gym', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  rotateGateQr: () =>
    request<GymSettings>('/api/v1/owner/settings/gate-qr/rotate', {
      method: 'POST',
    }),
  updatePlan: (planId: string, payload: Record<string, unknown>) =>
    request<PlanAdmin>(`/api/v1/owner/settings/plans/${planId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  upsertStaff: (payload: { phone: string; full_name: string; roles: RoleCode[] }) =>
    request<StaffMember>('/api/v1/owner/settings/staff', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateStaff: (userId: string, payload: Record<string, unknown>) =>
    request<StaffMember>(`/api/v1/owner/settings/staff/${userId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  getReceptionAttendanceToday: (params?: { batch?: 'morning' | 'evening'; trainerOnly?: boolean }) => {
    const qs = new URLSearchParams();
    if (params?.batch) qs.set('batch', params.batch);
    if (params?.trainerOnly) qs.set('trainer_only', 'true');
    const query = qs.toString();
    return request<TodayAttendanceOut>(`/api/v1/reception/attendance/today${query ? `?${query}` : ''}`);
  },
  markManualAttendance: (memberId: string) =>
    request<{ already_marked: boolean; record: TodayAttendanceRow }>('/api/v1/reception/attendance/manual', {
      method: 'POST',
      body: JSON.stringify({ member_id: memberId }),
    }),
  searchMembers: (q: string) =>
    request<MemberSearchItem[]>(`/api/v1/reception/members/search?q=${encodeURIComponent(q)}`),
  createWalkInMember: (payload: {
    full_name: string;
    phone: string;
    goal?: string | null;
    has_personal_trainer?: boolean;
    whatsapp_opt_in?: boolean;
  }) =>
    request<MemberSearchItem>('/api/v1/reception/members', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  recordFeePayment: (payload: {
    member_id: string;
    plan_id?: string | null;
    membership_id?: string | null;
    amount_paise: number;
    mode: 'cash' | 'upi_counter';
    upi_confirmed: boolean;
    upi_ref?: string;
    idempotency_key: string;
  }) =>
    request<PaymentRecord>('/api/v1/reception/payments', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getRecentPayments: () => request<PaymentRecord[]>('/api/v1/reception/payments/recent'),
  reversePayment: (paymentId: string, reason: string) =>
    request<PaymentRecord>(`/api/v1/reception/payments/${paymentId}/reverse`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),
  getRenewals: (tab: 'upcoming' | 'lapsed') =>
    request<RenewalListOut>(`/api/v1/reception/renewals?tab=${tab}`),
  sendRenewalReminder: (memberId: string) =>
    request<ReminderSendOut>(`/api/v1/reception/renewals/${memberId}/remind`, {
      method: 'POST',
    }),
  getOwnerMembers: (q: string) =>
    request<OwnerMemberRow[]>(`/api/v1/owner/members?q=${encodeURIComponent(q)}`),
  getOwnerFeesLedger: () => request<OwnerFeesLedgerOut>('/api/v1/owner/fees'),
  previewCsvImport: (csvText: string) =>
    request<CsvPreviewOut>('/api/v1/owner/import/csv/preview', {
      method: 'POST',
      body: JSON.stringify({ csv_text: csvText }),
    }),
  commitCsvImport: (csvText: string) =>
    request<CsvCommitOut>('/api/v1/owner/import/csv/commit', {
      method: 'POST',
      body: JSON.stringify({ csv_text: csvText }),
    }),
  getMemberHome: () => request<MemberHomeOut>('/api/v1/member/home'),
  createJoiningOrder: (planId: string, fullName?: string) =>
    request<JoiningOrderOut>('/api/v1/member/joining/orders', {
      method: 'POST',
      body: JSON.stringify({ plan_id: planId, full_name: fullName || undefined }),
    }),
  getJoiningOrderStatus: (orderId: string) =>
    request<JoiningOrderStatusOut>(`/api/v1/member/joining/orders/${encodeURIComponent(orderId)}`),
  simulateMockGateway: (orderId: string, outcome: 'paid' | 'failed' | 'cancelled') =>
    request<{ status: string; membership_id: string }>('/api/v1/mock-gateway/simulate', {
      method: 'POST',
      body: JSON.stringify({ order_id: orderId, outcome }),
    }),
  scanGateQr: (payload: {
    qr_token: string;
    latitude?: number | null;
    longitude?: number | null;
    location_denied?: boolean;
  }) =>
    request<QrScanOut>('/api/v1/member/attendance/scan', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getMemberStreak: () => request<StreakOut>('/api/v1/member/attendance/streak'),
  getWorkoutToday: () => request<WorkoutTodayOut>('/api/v1/member/workout/today'),
  toggleWorkoutItem: (itemId: string) =>
    request<WorkoutTodayOut>(`/api/v1/member/workout/items/${itemId}/toggle`, {
      method: 'POST',
    }),
  getMemberProfile: () => request<MemberProfileOut>('/api/v1/member/profile'),
  getTrainerMembers: () => request<TrainerMembersOut>('/api/v1/trainer/members'),
  getTrainerMemberDetail: (memberId: string) =>
    request<TrainerMemberDetailOut>(`/api/v1/trainer/members/${memberId}`),
  addMemberWeight: (memberId: string, weightKg: number) =>
    request<WeightLogOut>(`/api/v1/trainer/members/${memberId}/weights`, {
      method: 'POST',
      body: JSON.stringify({ weight_kg: weightKg }),
    }),
  getTrainerExercises: () => request<ExerciseOut[]>('/api/v1/trainer/exercises'),
  saveMemberWorkout: (
    memberId: string,
    payload: {
      muscle_group: string;
      items: {
        exercise_id?: string | null;
        exercise_name: string;
        sets: number;
        reps?: number | null;
        duration_seconds?: number | null;
      }[];
    },
  ) =>
    request<TrainerWorkoutPlanOut>(`/api/v1/trainer/members/${memberId}/workout`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  sendMemberDiet: (
    memberId: string,
    payload: {
      target_kcal?: number | null;
      protein_g: number;
      carbs_g: number;
      fat_g: number;
      meals: { slot: string; items_text: string; kcal: number }[];
    },
  ) =>
    request<TrainerDietPlanOut>(`/api/v1/trainer/members/${memberId}/diet/send`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getOwnerDailyReport: () => request<OwnerDailyReportOut>('/api/v1/owner/report/today'),
  getGayabMembers: () => request<GayabListOut>('/api/v1/owner/members/gayab'),
  sendGayabOutreach: (message: string, memberIds?: string[]) =>
    request<GayabSendOut>('/api/v1/owner/gayab/send', {
      method: 'POST',
      body: JSON.stringify({ message, member_ids: memberIds }),
    }),
  assignTrainer: (trainerUserId: string, memberId: string) =>
    request<TrainerAssignment>('/api/v1/owner/settings/trainer-assignments', {
      method: 'POST',
      body: JSON.stringify({ trainer_user_id: trainerUserId, member_id: memberId }),
    }),
  exportAllData: () => request<Record<string, unknown>>('/api/v1/owner/export'),
};
