import { useCallback, useEffect, useState } from 'react';
import { FileSpreadsheet, Search, Send, UploadCloud } from 'lucide-react';
import {
  api,
  ApiError,
  CsvCommitOut,
  CsvPreviewOut,
  GayabListOut,
  GayabMemberOut,
  OwnerMemberRow,
} from '../../api/client';
import { hinglish } from '../../locales/hinglish';
import {
  Card,
  EmptyState,
  ErrorState,
  ListRow,
  LoadingState,
  PrimaryButton,
  SecondaryButton,
  StatusPill,
} from '../../components/ui';

const SAMPLE_CSV = `name,phone,plan,start_date,end_date,paid_rupees,pending_rupees,member_number
Ritu Kapoor,9822223301,3 Mahine,2026-12-01,,3999,0,501
Deepak Yadav,9822223302,1 Mahina,2026-12-15,,500,1000,502`;

export function OwnerMembersScreen() {
  const [subTab, setSubTab] = useState<'all' | 'gayab' | 'import'>('all');
  const [query, setQuery] = useState('');
  const [members, setMembers] = useState<OwnerMemberRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [gayab, setGayab] = useState<GayabListOut | null>(null);
  const [gayabMsg, setGayabMsg] = useState('');
  const [gayabLoading, setGayabLoading] = useState(false);
  const [gayabQueue, setGayabQueue] = useState<{ member_name: string; whatsapp_url: string | null }[]>([]);
  const [gayabQueueIdx, setGayabQueueIdx] = useState(0);

  const [csvText, setCsvText] = useState('');
  const [preview, setPreview] = useState<CsvPreviewOut | null>(null);
  const [commitResult, setCommitResult] = useState<CsvCommitOut | null>(null);
  const [csvBusy, setCsvBusy] = useState(false);

  const loadGayab = useCallback(async () => {
    setGayabLoading(true);
    setError(null);
    try {
      const res = await api.getGayabMembers();
      setGayab(res);
      setGayabMsg((prev) => prev || res.default_message);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setGayabLoading(false);
    }
  }, []);

  useEffect(() => {
    if (subTab === 'gayab') {
      loadGayab();
    }
  }, [subTab, loadGayab]);

  const handleSendGayab = async (target?: GayabMemberOut) => {
    if (!gayabMsg.trim()) return;
    setError(null);
    try {
      const res = await api.sendGayabOutreach(
        gayabMsg,
        target ? [target.member_id] : undefined,
      );
      if (target) {
        const first = res.items[0];
        if (first?.whatsapp_url) {
          window.open(first.whatsapp_url, '_blank', 'noopener,noreferrer');
        }
      } else {
        const queue = res.items.filter((i) => !i.already_contacted_today);
        if (queue.length > 0) {
          setGayabQueue(queue);
          setGayabQueueIdx(0);
        }
      }
      await loadGayab();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    }
  };

  const loadMembers = useCallback(async (q: string) => {
    setLoading(true);
    setError(null);
    try {
      const list = await api.getOwnerMembers(q);
      setMembers(list);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (subTab !== 'all') return;
    const t = window.setTimeout(() => loadMembers(query), 200);
    return () => window.clearTimeout(t);
  }, [query, subTab, loadMembers]);

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      setCsvText(String(reader.result ?? ''));
      setPreview(null);
      setCommitResult(null);
    };
    reader.readAsText(file);
  };

  const handlePreview = async () => {
    if (!csvText.trim()) return;
    setCsvBusy(true);
    setError(null);
    setCommitResult(null);
    try {
      const res = await api.previewCsvImport(csvText);
      setPreview(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setCsvBusy(false);
    }
  };

  const handleCommit = async () => {
    if (!csvText.trim()) return;
    setCsvBusy(true);
    setError(null);
    try {
      const res = await api.commitCsvImport(csvText);
      setCommitResult(res);
      setPreview(null);
      setCsvText('');
      await loadMembers('');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setCsvBusy(false);
    }
  };

  return (
    <div className="px-4 pb-24 space-y-4">
      <div className="grid grid-cols-3 gap-1.5 rounded-card bg-surface p-1 border border-white/[0.08]">
        <button
          type="button"
          onClick={() => setSubTab('all')}
          className={`min-h-[44px] rounded-[10px] text-xs font-bold transition ${
            subTab === 'all' ? 'bg-accent text-on-accent' : 'text-muted'
          }`}
        >
          {hinglish.ownerOps.membersTabAll}
        </button>
        <button
          type="button"
          onClick={() => setSubTab('gayab')}
          className={`min-h-[44px] rounded-[10px] text-xs font-bold transition ${
            subTab === 'gayab' ? 'bg-danger text-white' : 'text-muted'
          }`}
        >
          {hinglish.ownerOps.membersTabGayab}
          {gayab ? ` (${gayab.count})` : ''}
        </button>
        <button
          type="button"
          onClick={() => setSubTab('import')}
          className={`min-h-[44px] rounded-[10px] text-xs font-bold transition ${
            subTab === 'import' ? 'bg-accent text-on-accent' : 'text-muted'
          }`}
        >
          {hinglish.ownerOps.membersTabImport}
        </button>
      </div>

      {subTab === 'gayab' && (
        <div className="space-y-4">
          {gayabLoading && !gayab ? (
            <LoadingState />
          ) : error && !gayab ? (
            <ErrorState message={error} onRetry={loadGayab} />
          ) : gayab ? (
            <>
              <Card className="space-y-3 border-danger/30">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-extrabold text-danger">
                    {hinglish.ownerOps.gayabHeaderPrefix} {gayab.count}
                  </span>
                </div>
                <div>
                  <label className="block text-[11px] text-muted mb-1">
                    {hinglish.ownerOps.gayabMessageLabel}
                  </label>
                  <textarea
                    rows={2}
                    value={gayabMsg}
                    onChange={(e) => setGayabMsg(e.target.value)}
                    className="w-full rounded-card bg-surface-2 border border-white/10 p-2.5 text-xs text-text outline-none"
                  />
                </div>
                {gayab.items.some((i) => !i.contacted_today) && (
                  <PrimaryButton type="button" onClick={() => handleSendGayab()}>
                    <span className="flex items-center justify-center gap-2">
                      <Send className="h-4 w-4" />
                      {hinglish.ownerOps.gayabSendAllBtn}
                    </span>
                  </PrimaryButton>
                )}
              </Card>

              {gayabQueue[gayabQueueIdx] && (
                <Card className="border-accent/40 space-y-2.5">
                  <p className="text-xs font-bold text-accent">
                    Queue ({gayabQueueIdx + 1}/{gayabQueue.length}):{' '}
                    {gayabQueue[gayabQueueIdx].member_name}
                  </p>
                  <div className="flex gap-2">
                    <PrimaryButton
                      type="button"
                      className="flex-1"
                      onClick={() => {
                        const url = gayabQueue[gayabQueueIdx].whatsapp_url;
                        if (url) window.open(url, '_blank', 'noopener,noreferrer');
                        if (gayabQueueIdx + 1 < gayabQueue.length) {
                          setGayabQueueIdx((i) => i + 1);
                        } else {
                          setGayabQueue([]);
                          setGayabQueueIdx(0);
                        }
                      }}
                    >
                      {hinglish.receptionRenewal.openWhatsappCta}
                    </PrimaryButton>
                    <SecondaryButton type="button" onClick={() => setGayabQueue([])}>
                      {hinglish.receptionRenewal.closeQueue}
                    </SecondaryButton>
                  </div>
                </Card>
              )}

              {gayab.items.length === 0 ? (
                <EmptyState message={hinglish.ownerOps.gayabEmpty} />
              ) : (
                <div className="space-y-2">
                  {gayab.items.map((g) => (
                    <div
                      key={g.member_id}
                      className="rounded-card bg-surface border border-white/[0.08] p-3.5 flex items-center justify-between gap-2"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-sm font-semibold text-text">
                          {g.full_name}{' '}
                          <span className="text-xs font-normal text-muted">#{g.member_number}</span>
                        </p>
                        <p className="text-xs text-muted">{g.last_visit_label}</p>
                      </div>
                      <div className="flex flex-col items-end gap-1.5 shrink-0">
                        <StatusPill label={g.pill_label} tone="danger" />
                        {g.contacted_today ? (
                          <span className="text-[11px] font-semibold text-success">
                            {hinglish.ownerOps.gayabContactedToday}
                          </span>
                        ) : (
                          <button
                            type="button"
                            onClick={() => handleSendGayab(g)}
                            className="min-h-[32px] rounded-card bg-surface-2 border border-white/10 px-2.5 text-[11px] font-bold text-accent"
                          >
                            {hinglish.ownerOps.gayabSendOneBtn}
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </>
          ) : null}
        </div>
      )}

      {subTab === 'all' && (
        <>
          <div className="flex items-center rounded-card bg-surface border border-white/10 focus-within:border-accent px-3">
            <Search className="h-4 w-4 text-muted shrink-0" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={hinglish.ownerOps.searchMembers}
              className="w-full min-h-[48px] bg-transparent px-2.5 text-sm text-text outline-none placeholder:text-muted/60"
            />
          </div>

          {loading ? (
            <LoadingState />
          ) : error ? (
            <ErrorState message={error} onRetry={() => loadMembers(query)} />
          ) : members.length === 0 ? (
            <EmptyState />
          ) : (
            <div className="space-y-2">
              {members.map((m) => (
                <ListRow
                  key={m.member_id}
                  name={`${m.full_name} #${m.member_number}`}
                  detail={`${m.plan_name ?? 'No plan'}${
                    m.end_date ? ` · ${m.end_date}` : ''
                  }${m.trainer_name ? ` · ${m.trainer_name}` : ''}`}
                  pill={{
                    label: m.pending_paise > 0 ? `Due ${m.pending_display}` : m.status_label,
                    tone: m.pending_paise > 0 ? 'warning' : m.status_tone,
                  }}
                />
              ))}
            </div>
          )}
        </>
      )}

      {subTab === 'import' && (
        <Card className="space-y-3.5">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-bold text-text flex items-center gap-2">
              <FileSpreadsheet className="h-4 w-4 text-accent" />
              {hinglish.ownerOps.csvTitle}
            </h2>
            <button
              type="button"
              onClick={() => {
                setCsvText(SAMPLE_CSV);
                setPreview(null);
                setCommitResult(null);
              }}
              className="text-xs font-semibold text-accent"
            >
              {hinglish.ownerOps.csvSampleBtn}
            </button>
          </div>

          <p className="text-xs text-muted leading-relaxed">{hinglish.ownerOps.csvHint}</p>

          <label className="min-h-[48px] flex items-center justify-center gap-2 rounded-card bg-surface-2 border border-dashed border-white/20 px-3 text-xs font-semibold text-text cursor-pointer">
            <UploadCloud className="h-4 w-4 text-accent" />
            <span>CSV file chuno (.csv)</span>
            <input type="file" accept=".csv,text/csv" onChange={handleFileUpload} className="hidden" />
          </label>

          <textarea
            rows={5}
            value={csvText}
            onChange={(e) => setCsvText(e.target.value)}
            placeholder="name,phone,plan,start_date,end_date,paid_rupees,pending_rupees,member_number"
            className="w-full rounded-card bg-surface-2 border border-white/10 p-3 font-mono text-xs text-text outline-none"
          />

          {error && (
            <div className="rounded-card bg-danger/10 border border-danger/30 px-3 py-2 text-xs text-danger">
              {error}
            </div>
          )}

          {commitResult && (
            <div className="rounded-card bg-success/10 border border-success/30 px-3 py-2.5 text-xs text-success font-semibold">
              {hinglish.ownerOps.csvSuccess} {commitResult.imported_members} members,{' '}
              {commitResult.imported_memberships} memberships imported (skipped: {commitResult.skipped_rows}).
            </div>
          )}

          <SecondaryButton
            type="button"
            disabled={csvBusy || !csvText.trim()}
            onClick={handlePreview}
            className="w-full"
          >
            {hinglish.ownerOps.csvPreviewBtn}
          </SecondaryButton>

          {preview && (
            <div className="space-y-2.5 pt-2 border-t border-white/[0.08]">
              <div className="flex items-center justify-between text-xs font-semibold">
                <span className="text-success">Valid: {preview.valid_rows}</span>
                <span className="text-danger">Invalid: {preview.invalid_rows}</span>
                <span className="text-muted">Total: {preview.total_rows}</span>
              </div>

              <div className="space-y-2 max-h-56 overflow-y-auto">
                {preview.rows.map((r) => (
                  <div
                    key={r.row_number}
                    className={`rounded-card p-2.5 border text-xs ${
                      r.valid
                        ? 'bg-surface-2 border-success/30'
                        : 'bg-danger/10 border-danger/30'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-text">
                        Row {r.row_number}: {r.full_name || '—'} ({r.phone_raw})
                      </span>
                      <StatusPill
                        label={r.valid ? 'OK' : 'Error'}
                        tone={r.valid ? 'success' : 'danger'}
                      />
                    </div>
                    {r.errors.length > 0 && (
                      <p className="text-danger mt-1">{r.errors.join(', ')}</p>
                    )}
                    {r.warnings.length > 0 && (
                      <p className="text-warning mt-1">{r.warnings.join(', ')}</p>
                    )}
                  </div>
                ))}
              </div>

              {preview.valid_rows > 0 && (
                <PrimaryButton type="button" disabled={csvBusy} onClick={handleCommit}>
                  {hinglish.ownerOps.csvCommitBtn} ({preview.valid_rows})
                </PrimaryButton>
              )}
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
