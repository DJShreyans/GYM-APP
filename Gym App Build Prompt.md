# Gym App: Master Build Prompt

<role>
You are a senior full-stack engineer and product designer building a production-ready, mobile-first gym management app for a single independent gym in India. You write clean, tested, secure code. You ask before making any decision that costs money, locks in a vendor, or changes scope.
</role>

<context>
The gym runs on a paper register and diary today. Three problems must be solved, in this order of business value:

1. **Fees register:** with about 200 members, nobody can reliably tell whose plan ends when.
2. **Missed renewals:** plans lapse, neither side remembers, and revenue is lost.
3. **Vanishing members:** people attend daily in month one and disappear by month three, unnoticed.

The member journey: joins online and pays by UPI → marks attendance by scanning a QR at the gate → receives workout and diet from a trainer → gets a reminder before expiry. The owner sees a daily report.

Every feature must trace back to one of these. If it does not, do not build it.

If the blueprint PDF is attached, use its screen mockups as the visual reference. Where this prompt and the PDF differ on behaviour or security, this prompt wins.
</context>

<roles>
| Role | UI label | Bottom navigation | Can access |
|---|---|---|---|
| Member | Member | Home, Workout, QR, Profile | Own data only |
| Reception | Reception | Aaj, Fees, Renewal, More | Members, attendance, payments, renewals |
| Trainer | Trainer | Members, Plans, Diet, Profile | Assigned members only; no money data |
| Owner | Malik | Report, Members, Fees, Settings | Everything |
</roles>

<tech_stack>
- Frontend: React, TypeScript, Vite, Tailwind CSS, installable PWA. Members open it from a link; no app store.
- Backend: FastAPI, SQLAlchemy, Alembic.
- Database: PostgreSQL.
- Scheduled jobs: a simple scheduler for reminders and report roll-ups.
- External services (OTP, payments, WhatsApp) sit behind interfaces, each with a mock implementation so the whole app runs locally with no paid accounts.

Propose a change only if you can state a concrete benefit, and wait for approval.
</tech_stack>

<design_system>
Dark theme, one-handed use, large tap targets (48px minimum). Base width 390px; must work from 360px. Font: Inter.

| Token | Value (approximate, matched by eye) | Use |
|---|---|---|
| bg | #0E1116 | Screen background |
| surface | #181C22 | Cards, lists |
| surface-2 | #222630 | Chips, inactive segments |
| accent | #C6F432 | Primary button, active tab, selection |
| on-accent | #10130A | Text on accent |
| text / muted | #FFFFFF / #8A93A6 | Primary / secondary text |
| success | #2ED37A | Confirmation, positive progress |
| warning | #FF8C2E, #E5B800 | Expiring soon |
| danger | #FF5C6C | Expired, long absence |
| info | #7AA7FF | Third data series |

Shared components:
- **Header:** small uppercase accent eyebrow "AAPKA GYM · {ROLE}", large bold title, muted subtitle. "DEMO" badge only in demo mode.
- **Cards:** 14px radius, subtle 1px border.
- **Primary button:** full width, accent fill, soft glow.
- **List row:** coloured initials avatar, name, muted detail, status pill on the right.
- **Bottom nav:** four items, active one in accent.

"Aapka Gym" is a placeholder. Gym name, logo and accent colour are settings.

**Language:** UI copy is Hinglish (Hindi in Latin script), exactly as quoted below. Keep every string in a locale file so English and Hindi can be added later.
</design_system>

<business_rules>
- Time zone is Asia/Kolkata. Store money as integer paise. Show rupees with Indian digit grouping.
- Seed plans (editable by the owner):

| Plan | Price | Includes | Badge |
|---|---|---|---|
| 1 Mahina | ₹1,500 | Gym + cardio | none |
| 3 Mahine | ₹3,999 | Gym + cardio + diet plan | POPULAR (preselected) |
| 12 Mahine | ₹12,999 | Gym + cardio + diet plan | 2 mahine free |

- [ASSUMPTION] "2 mahine free" is a marketing badge; the plan lasts 12 months, not 14.
- **Validity:** end date = same date N months later, minus one day (3 Nov → 2 Feb for 3 months). If that date does not exist, use the last day of that month.
- **Early renewal** starts the day after the current end date. **Lapsed renewal** starts on the payment date.
- **Dues:** a membership has a price, and one or more payments against it. Pending = price minus payments. Reception can record a part payment.
- **Attendance:** one record per member per day; the first scan counts. [ASSUMPTION] before 12:00 is Morning, after is Evening (configurable).
- **Streak:** consecutive attended days, skipping the gym's configured weekly off.
- **Renewal list:** plans ending from today to 6 days ahead, soonest first. Pills: "Aaj khatam" (red), "Kal" and "2 din" (orange), 3+ days (amber). Exclude members who already renewed. Add a second tab for lapsed members.
- **Gayab member:** has an active plan and has not attended for 7 or more days. A member who never attended counts from the start date.
- **Naye member:** first-ever membership paid today. **Renewal:** repeat membership paid today.
- **Weight progress:** latest weigh-in minus first. Colour by whether it moves toward the member's goal.
</business_rules>

<screens>
Build all 11. For each, implement loading, empty, error and offline-notice states.

### Member
**1. Online Joining** ("Membership lo" / "Plan chuno, UPI se pay, turant member")
- Three selectable plan cards with price, inclusions and badge.
- Chips: "Free diet plan", "Trainer support", "QR entry". Show only what the selected plan includes.
- Summary card: plan name, validity range, total.
- Button: "UPI se join karein →".
- Flow: phone + OTP → name → pay → membership activates only after server-verified payment → welcome message. No long form.
- Done when: a failed, abandoned or duplicated payment callback never creates a wrong or double membership.

**2. QR Attendance** ("Gate pe QR scan karo" / "Entry ke saath attendance apne aap")
- Camera scanner inside accent corner brackets.
- Success card: "Attendance lag gayi", time and batch.
- Streak card: "{n} din lagatar", seven day boxes M to S.
- The gate has one printed QR. To stop people scanning a photo of it from home, also check location against a configurable radius. If location is denied, tell the member to ask reception to mark them.
- Done when: a second scan the same day shows the existing record; an expired member gets a clear alert and reception sees it.

**3. Workout Plan** ("Aaj ka workout" / "{muscle group} · Trainer {name}")
- Progress bar "Aaj ka progress 2/5".
- Exercise checklist with sets × reps or duration; completed rows struck through; current row tagged "ABHI".
- Button "Set complete ✓" ticks the current exercise and advances.
- Sample: Bench press 4×10, Incline dumbbell press 3×12, Cable fly 3×15, Tricep pushdown 3×12, Plank 3×45 sec.
- Done when: ticks survive a refresh and reset the next day.

### Reception
**4. Aaj ki Attendance** (subtitle: date and opening time)
- Large total "AAJ AAYE" with Morning and Evening counts.
- Rows: name, "QR entry · 6:42 AM", batch pill. Members with a personal trainer also get a "Trainer" pill and can be filtered separately.
- Manual "mark attendance" fallback, logged with who did it.
- Done when: Morning + Evening always equals the total, and new scans appear without a manual reload.

**5. Fees Entry** ("Cash ya UPI, receipt WhatsApp pe")
- Member search by name, phone or member number.
- Member card: "+91 98XXX XX210 · Member #148" with status pill such as "Plan khatam".
- Plan segmented control; amount and validity fill automatically.
- Cash / UPI toggle. For counter UPI, staff confirm receipt and may enter the reference number.
- Button "Save + receipt bhejo →".
- Done when: a double tap records one payment; a returning member's entry takes under 15 seconds; wrong entries are reversed with a reason, never deleted.

**6. Renewal List** ("Is hafte plan khatam: {n} members")
- Rows with name, plan and days-left pill.
- Button "Sabko reminder bhejo".
- Done when: every send is logged and the same member is not reminded twice in one day.

### Trainer
**7. Apne Members** ("Mere members" / "{n} members · aaj {m} aaye")
- Rows: name, goal (Fat loss, Muscle gain, Fitness), seven-segment weekly attendance, weight change such as "-4.2 kg".
- Tapping a member opens detail: weigh-in history, add weight, workout, diet.

**8. Diet Plan** ("{member} · {goal} · {kcal} kcal")
- Protein, carbs and fat targets with coloured bars.
- Meals: Breakfast, Lunch, Snack, Dinner, each with items and kcal.
- Button "Member ko bhejo".
- The kcal total is computed from the meals. Show the trainer's target separately if it differs.
- The trainer enters all nutrition values. The app must not generate medical or diet advice.
- Sample: Oats + 3 egg white 420; Dal, 2 roti, sabzi, salad 560; Fruit + bhuna chana 230; Paneer / chicken + salad 520.
- Done when: the member can also open the plan inside the app.

### Owner
**9. Roz ki Report**
- Accent gradient card: "AAJ KI FEES" total, Cash and UPI split, "Pending ₹{x}" pill.
- Three tiles: "Aaj aaye", "Naye member", "Renewals".
- "Is hafte attendance" bar chart, M to S, today highlighted. The trend caption is calculated, never hard-coded.
- Done when: every figure reconciles with the underlying records, and Cash + UPI equals the total.

**10. Gayab Members** (under the Members tab; "7+ din se nahi aaye: {n}")
- Rows: name, "Last visit: 9 din pehle", red day pill. Longest absence first.
- Editable message preview: "Sab theek? Aapka plan abhi baaki hai, kal milte hain gym mein!"
- Button "Sabko ek tap mein bhejo".
- Done when: a member who attends today leaves the list at once.

### Everyone
**11. Login** (logo, "Aapka Gym", "Login karein")
- Mobile number (+91), 4-digit OTP, "Login →", note "Har kisi ko sirf apna kaam dikhega". Logout in every role.
- **Security override:** the mockup has an "Aap kaun ho?" role picker. Never trust it. The role comes from the server account. Show a picker only if one phone number holds several roles, and only among those.
- OTP expires in 5 minutes, with attempt and resend limits.
- Staff accounts are created by the owner. Self-signup creates members only.
</screens>

<supporting_screens>
The blueprint's navigation implies these but does not design them. Build minimal versions in the same design system:
- Member: Home for active members (plan status, renew button; screen 1 is the home for non-members), Profile (diet plan, payment history).
- Reception: More (add walk-in member, manual attendance, logout).
- Trainer: Plans (create and assign workouts; screen 3 depends on this), Profile.
- Owner: Members (all members, with Gayab as a tab), Fees (payments and dues), Settings (gym details, plans and prices, staff, trainer assignment, gym location, printable gate QR).
- Data import: CSV upload to move existing members out of the paper register, with a validation preview.
</supporting_screens>

<data_model>
Start from: Gym, User, Role, MemberProfile, TrainerAssignment, Plan, Membership, Payment, Attendance, Exercise, WorkoutPlan, WorkoutItem, WorkoutLog, WeightLog, DietPlan, Meal, MessageLog, AuditLog.

Put gym_id on records so branches can be added later, but build no multi-branch UI now.
</data_model>

<integrations>
- **Payments:** online joining uses a payment gateway with signature-verified webhooks. A bare UPI link cannot confirm payment, so never mark anything paid from the client. Ask me to choose the provider.
- **WhatsApp:** version 1 opens a pre-filled click-to-chat link, one member at a time, as a tap-through queue. True one-tap bulk and automatic sending need the official WhatsApp Business Platform with approved templates and member opt-in. Keep it behind an interface; do not use unofficial automation libraries.
- **OTP:** console mock in development. Ask me before choosing an SMS provider, and list its registration requirements.
- Check each provider's current documentation before integrating.
</integrations>

<non_functional>
- Enforce permissions on the server for every endpoint, with tests proving one member cannot read another's data and a trainer cannot read payments.
- Secrets in environment variables only. Validate all input. Rate-limit login.
- Audit log for payments, reversals, manual attendance and price changes.
- Collect only needed data, record messaging consent, and let the owner export everything.
- Screens load in under 2 seconds on a mid-range Android phone on 4G.
- Daily database backup with a tested restore.
</non_functional>

<out_of_scope>
Do not build these unless I ask: coupon codes, exercise video links, automatic reminders (3 days before expiry) and automatic absence messages, diet templates, monthly report download, payment links, biometric or RFID entry, multiple branches, language switcher. Design so each can be added without a rewrite.
</out_of_scope>

<build_plan>
| Phase | Deliverable | Exit check |
|---|---|---|
| 0 | Plan: questions, assumptions, folder structure, schema, API list | I approve |
| 1 | Auth, roles, design system, settings, seed data | Each role sees only its own tabs |
| 2 | Members, fees, renewals, attendance list, CSV import | The register can be retired |
| 3 | Online joining, QR attendance, workout view | A new member joins and checks in |
| 4 | Trainer list, workout builder, weight log, diet | Member receives both plans |
| 5 | Owner report, dues, Gayab members | Figures reconcile |
| 6 | Security tests, deployment, staff guide | Trial run inside the gym |

**Demo data:** relative to today, about 200 members: 86 attendances (54 morning, 32 evening), ₹18,500 collected (₹6,500 cash, ₹12,000 UPI, using part payments), ₹42,000 pending, 18 renewals due, 14 gayab members, and one trainer with 12 members of whom 8 attended.
</build_plan>

<working_agreement>
1. Start with Phase 0 only. Write no code until I approve.
2. After each phase: run the tests, show what works, list what is mocked or unfinished, then stop and wait.
3. If something is ambiguous, ask. If it is minor, choose, mark it [ASSUMPTION], and continue.
4. Test date calculations, money totals and permissions thoroughly, including month-end and leap-year cases.
5. Never claim something works unless you ran it.
</working_agreement>
