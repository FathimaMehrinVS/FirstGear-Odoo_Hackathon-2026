import { apiClient } from '@/shared/api/api-client';
import { useEffect } from 'react';
import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useMutation, useQuery } from '@tanstack/react-query';
import { ArrowLeft, Clock3, UserRound } from 'lucide-react';
import { createParentLink, getLearner, getLearnerHistory, listInvoices } from '../services/front-office';
import type { Invoice, LearnerHistoryItem } from '../types';
import { DataTable, type DataColumn } from '@/shared/components/data-table';
import { ErrorCard } from '@/shared/components/error-card';
import { Money } from '@/shared/components/money';
import { PageHeader } from '@/shared/components/page-header';
import { StatusBadge } from '@/shared/components/status-badge';
import { formatDateTime } from '@/shared/lib/format';
import { LessonsTab, LicensingTab, ProgressTab } from '@/modules/training/Training';
import { useAuth } from '@/shared/auth/auth-context';

type DetailTab = 'Overview' | 'Billing' | 'Timeline' | 'Lessons' | 'Progress' | 'Licensing';
const tabs: DetailTab[] = ['Overview', 'Billing', 'Timeline', 'Lessons', 'Progress', 'Licensing'];

export function LearnerDetailPage() {
  const { user } = useAuth();
  const { id = '' } = useParams();
  const learnerId = Number(id);
  const [activeTab, setActiveTab] = useState<DetailTab>('Overview');
  const learnerQuery = useQuery({ queryKey: ['learner', learnerId], queryFn: () => getLearner(learnerId), enabled: Number.isFinite(learnerId) });
  const invoiceQuery = useQuery({ queryKey: ['invoices'], queryFn: listInvoices, enabled: activeTab === 'Billing' });
  const historyQuery = useQuery({ queryKey: ['learner-history', learnerId], queryFn: () => getLearnerHistory(learnerId), enabled: Number.isFinite(learnerId) && activeTab === 'Timeline' });
  const learner = learnerQuery.data;
  const invoices = (invoiceQuery.data?.items ?? []).filter((invoice) => invoice.learnerId === learnerId);

  if (learnerQuery.isLoading) return <div className="loading-row">Loading learner record…</div>;
  if (learnerQuery.isError || !learner) return <ErrorCard title="Learner record unavailable" message="This record could not be found or loaded." onRetry={() => void learnerQuery.refetch()} />;

  const invoiceColumns: DataColumn<Invoice>[] = [
    { key: 'number', header: 'Invoice', render: (row) => <Link className="table-primary table-link" to={`/billing/invoices/${row.id}`}>{row.number}</Link> },
    { key: 'issued', header: 'Issued', render: (row) => formatDateTime(row.issuedAt) },
    { key: 'total', header: 'Total', render: (row) => <Money amount={row.total} /> },
    { key: 'due', header: 'Balance', render: (row) => <Money amount={row.total - row.paid} /> },
    { key: 'status', header: 'Status', render: (row) => <StatusBadge status={row.status} /> },
  ];

  return <div>
    <div className="back-row"><Link className="back-link" to="/learners"><ArrowLeft /> Learners</Link></div>
    <PageHeader eyebrow="LEARNER RECORD" title={learner.fullName} description={`${learner.course} · Learner #${learner.id}`} action={<div className="header-actions"><StatusBadge status={learner.status} /></div>} />
    {user?.role === 'staff' && <ParentSharing key={learnerId} learnerId={learnerId} />}
    <section className="panel detail-hero"><span className="detail-avatar">{learner.fullName.split(' ').map((part) => part[0]).slice(0,2).join('')}</span><div><h2>{learner.fullName}</h2><p>{learner.phone} · {learner.email}</p></div></section>
    <section className="detail-metrics metric-gap"><div className="detail-metric"><span>Course progress</span><strong>{learner.lessonsCompleted !== undefined && learner.lessonsTotal !== undefined ? `${learner.lessonsCompleted} / ${learner.lessonsTotal} lessons` : 'Not available'}</strong>{learner.lessonsCompleted !== undefined && learner.lessonsTotal !== undefined && <div className="progress-track progress-spaced"><span style={{ width: `${learner.lessonsTotal ? Math.min(100, Math.round(learner.lessonsCompleted / learner.lessonsTotal * 100)) : 0}%` }} /></div>}</div><div className="detail-metric"><span>Balance due</span><strong>{learner.balanceDue === undefined ? 'Not available' : <Money amount={learner.balanceDue} />}</strong><small className="table-secondary">Across open invoices</small></div><div className="detail-metric"><span>Next lesson</span><strong>{learner.nextLesson ? formatDateTime(learner.nextLesson) : 'Not available'}</strong></div></section>
    <section className="panel detail-panel">
      <div className="tabs-row" role="tablist" aria-label="Learner detail sections">{tabs.map((tab) => <button className={`tab-button${activeTab === tab ? ' active' : ''}`} key={tab} type="button" role="tab" aria-selected={activeTab === tab} onClick={() => setActiveTab(tab)}>{tab}</button>)}</div>
      {activeTab === 'Overview' && <div className="overview-grid"><article className="detail-subpanel"><div className="subpanel-heading"><UserRound /><h3>Contact details</h3></div><p>{learner.fullName}</p><p>{learner.phone}</p><p>{learner.email}</p></article><article className="detail-subpanel"><div className="subpanel-heading"><Clock3 /><h3>Course snapshot</h3></div><p>{learner.course}</p><p>{learner.lessonsCompleted !== undefined && learner.lessonsTotal !== undefined ? `${learner.lessonsCompleted} lessons completed of ${learner.lessonsTotal}` : 'Course progress not available'}</p><p>Enrolment status: <StatusBadge status={learner.status} /></p></article></div>}
      {activeTab === 'Billing' && (invoiceQuery.isError ? <ErrorCard message="Invoice history could not be loaded." onRetry={() => void invoiceQuery.refetch()} /> : invoiceQuery.isLoading ? <div className="loading-row">Loading invoices…</div> : <DataTable columns={invoiceColumns} rows={invoices} rowKey={(row) => row.id} emptyTitle="No invoices yet" emptyDescription="Invoices for this learner will appear here." />)}
      {activeTab === 'Timeline' && (historyQuery.isError ? <ErrorCard title="Timeline unavailable" message="Learner activity could not be loaded." onRetry={() => void historyQuery.refetch()} /> : historyQuery.isLoading ? <div className="loading-row">Loading learner activity…</div> : historyQuery.data?.length ? <div className="timeline-list">{historyQuery.data.map((item: LearnerHistoryItem, index) => <div className="timeline-entry" key={`${item.kind}-${item.occurredAt}-${index}`}><span className="timeline-dot" /><div><strong>{item.title}</strong><p>{item.detail ? `${item.detail} · ` : ''}{formatDateTime(item.occurredAt)}</p></div></div>)}</div> : <div className="integration-placeholder"><Clock3 /><strong>No activity recorded yet.</strong><p>Enquiries, lessons, invoices and payments will appear here as the learner journey progresses.</p></div>)}
      {activeTab === 'Lessons' && <div className="fg-training"><LessonsTab learnerId={learnerId} /></div>}
      {activeTab === 'Progress' && <div className="fg-training"><ProgressTab learnerId={learnerId} /></div>}
      {activeTab === 'Licensing' && <div className="fg-training"><LicensingTab learnerId={learnerId} /></div>}
    </section>
  </div>;
}

function ParentSharing({ learnerId }: { learnerId: number }) {
  const status = useQuery({ queryKey: ['parent-sharing'], queryFn: async () =>
    (await apiClient.get<{enabled:boolean}>('/parent-sharing')).data });
  const [parentLinkCopied, setParentLinkCopied] = useState(false);
  const [now, setNow] = useState(Date.now);
  const create = useMutation({ mutationFn: () => createParentLink(learnerId),
    onSuccess: () => { setNow(Date.now()); setParentLinkCopied(false); revoke.reset(); } });
  const revoke = useMutation({ mutationFn: () => apiClient.delete('/learners/'+learnerId+'/parent-link'),
    onSuccess: () => create.reset() });
  useEffect(() => {
    if (!create.data) return;
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [create.data]);
  const seconds = Math.max(0, Math.ceil((Date.parse(create.data?.expires_at ?? '') - now)/1000));
  const busy = create.isPending || revoke.isPending;
  async function copyParentLink(path: string) {
    try {
      await navigator.clipboard.writeText(new URL(path, window.location.origin).toString());
      setParentLinkCopied(true);
    } catch {
      window.dispatchEvent(new CustomEvent('firstgear:toast', { detail: { message: 'Clipboard access is unavailable. Open the parent view and copy its address.' } }));
    }
  }


  return <section className="panel sharing-panel">
    <h2>Parent access</h2>
    {status.isError ? <ErrorCard message="Unable to check sharing settings." onRetry={()=>void status.refetch()}/> :
      status.isPending ? <p>Checking access…</p> : !status.data.enabled ?
      <p>Parent sharing is disabled by the school.</p> : <>
      <p>Read-only progress and licence status. Creating a link replaces the previous link and expires in 24 hours.</p>
      <div className="header-actions">
        <button className="primary-button" disabled={busy} onClick={()=>{
          if (confirm('Replace any existing parent link for this learner?')) create.mutate();
        }}>Create parent link</button>
        <button className="secondary-button" disabled={busy} onClick={()=>{
          if (confirm('Revoke parent access for this learner?')) revoke.mutate();
        }}>Revoke access</button>
      </div>
      {create.data && (seconds > 0 ? <div className="header-actions">
        <Link className="text-link" target="_blank" rel="noreferrer" to={create.data.path}>Open parent view →</Link>
        <button className="secondary-button" onClick={()=>void copyParentLink(create.data!.path)}>{parentLinkCopied?'Copied':'Copy link'}</button>
        <span>Expires in {Math.floor(seconds/3600)}h {Math.floor(seconds/60)%60}m {seconds%60}s</span>
      </div> : <p>Link expired</p>)}
      {revoke.isSuccess && !create.isPending && <p role="status">Parent access revoked.</p>}
      {(create.isError || revoke.isError) && <p role="alert">Unable to update access. Check your connection and retry.</p>}
    </>}
  </section>;
}
