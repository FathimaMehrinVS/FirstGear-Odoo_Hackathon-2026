import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, CircleX, Copy, Plus, Search, ShieldCheck, UserRoundPlus } from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';
import { listApiCourses, bookTrial, convertEnquiry, createEnquiry, issueLearnerInvitation, listEnquiries, updateEnquiryContact, updateEnquiryStatus } from '../services/front-office';
import type { ConversionResult } from '../services/front-office';
import type { Enquiry, EnquirySource } from '../types';
import { DataTable, type DataColumn } from '@/shared/components/data-table';
import { FormDialog } from '@/shared/components/form-dialog';
import { PageHeader } from '@/shared/components/page-header';
import { StatusBadge } from '@/shared/components/status-badge';
import { ErrorCard } from '@/shared/components/error-card';
import { EmptyState } from '@/shared/components/empty-state';
import { useApiError, getApiError } from '@/shared/api/use-api-error';
import { formatDateTime } from '@/shared/lib/format';

const sources: EnquirySource[] = ['WhatsApp', 'Walk-in', 'Phone call'];
type InvitationView = { learnerId: number; learnerName: string; email: string; token: string; issuedAt: number };

function conversionMessage(error: unknown) {
  const detail = getApiError(error);
  if (detail.code === 'CONTACT_REQUIRED') return 'Add and confirm a valid learner email before converting this enquiry.';
  if (detail.code === 'ACCOUNT_CONFLICT' || detail.code === 'DUPLICATE_LEARNER') return 'These contact details match another learner or account. Check the name, phone and email before retrying.';
  if (detail.code === 'INVALID_TRANSITION') return 'The trial must be completed by its assigned instructor before conversion.';
  return detail.message;
}

function followUpLabel(value: string) {
  return new Date(`${value.slice(0, 10)}T12:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
}

export function EnquiriesPage() {
  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const location = useLocation();
  const [dialogOpen, setDialogOpen] = useState(location.state?.create === true);
  const catalog = useQuery({ queryKey: ['courses'], queryFn: listApiCourses });
  const [trialEnquiry, setTrialEnquiry] = useState<Enquiry | null>(null);
  const [editEnquiry, setEditEnquiry] = useState<Enquiry | null>(null);
  const [lostEnquiry, setLostEnquiry] = useState<Enquiry | null>(null);
  const [convertEnquiryRow, setConvertEnquiryRow] = useState<Enquiry | null>(null);
  const [conversion, setConversion] = useState<ConversionResult | null>(null);
  const [invitation, setInvitation] = useState<InvitationView | null>(null);
  const [copyState, setCopyState] = useState<'idle' | 'copied' | 'failed'>('idle');
  const [flowError, setFlowError] = useState('');
  const queryClient = useQueryClient();
  const { report } = useApiError();
  useEffect(() => { const timer = window.setTimeout(() => setDebouncedSearch(search.trim()), 300); return () => window.clearTimeout(timer); }, [search]);
  const query = useQuery({ queryKey: ['enquiries', debouncedSearch], queryFn: () => listEnquiries(debouncedSearch) });
  const createMutation = useMutation({
    mutationFn: createEnquiry,
    onSuccess: async () => { await Promise.all([queryClient.invalidateQueries({ queryKey: ['enquiries'] }), queryClient.invalidateQueries({ queryKey: ['front-office-summary'] })]); setDialogOpen(false); window.dispatchEvent(new CustomEvent('firstgear:toast', { detail: { message: 'Enquiry added.' } })); },
    onError: report,
  });
  const editMutation = useMutation({
    mutationFn: ({ id, identity }: { id: number; identity: Pick<Enquiry, 'fullName' | 'phone' | 'email' | 'followUpAt'> }) => updateEnquiryContact(id, identity),
    onSuccess: async () => { await queryClient.invalidateQueries({ queryKey: ['enquiries'] }); setEditEnquiry(null); window.dispatchEvent(new CustomEvent('firstgear:toast', { detail: { message: 'Learner details updated.' } })); },
    onError: report,
  });
  const trialMutation = useMutation({
    mutationFn: ({ id, trialAt, pickupAddress, dateOfBirth }: { id: number; trialAt: string; pickupAddress: string; dateOfBirth?: string }) => bookTrial(id, trialAt, pickupAddress, dateOfBirth),
    onSuccess: async () => { await Promise.all([queryClient.invalidateQueries({ queryKey: ['enquiries'] }), queryClient.invalidateQueries({ queryKey: ['front-office-summary'] }), queryClient.invalidateQueries({ queryKey: ['lessons'] })]); setTrialEnquiry(null); window.dispatchEvent(new CustomEvent('firstgear:toast', { detail: { message: 'Trial lesson scheduled.' } })); },
    onError: report,
  });
  const convertMutation = useMutation({
    mutationFn: ({ id, identity }: { id: number; identity: { full_name: string; phone: string; email: string; course_id: number } }) => convertEnquiry(id, identity),
    onSuccess: async (result) => {
      setConversion(result); setConvertEnquiryRow(null); setFlowError(''); setInvitation(null);
      await Promise.all(['enquiries', 'learners', 'invoices', 'front-office-summary', 'lessons', 'enrollments'].map(key => queryClient.invalidateQueries({ queryKey: [key] })));
    },
    onError: (error) => setFlowError(conversionMessage(error)),
  });
  const inviteMutation = useMutation({
    mutationFn: ({ learnerId, learnerName, email }: { learnerId: number; learnerName: string; email: string }) => issueLearnerInvitation(learnerId, email).then(result => ({ ...result, learnerId, learnerName, email })),
    onSuccess: (result) => { setInvitation({ ...result, issuedAt: Date.now() }); setFlowError(''); setCopyState('idle'); },
    onError: (error) => { const detail = getApiError(error); setFlowError(detail.code === 'ACCOUNT_EXISTS' ? 'This learner has already activated their account. They can sign in or use account recovery.' : detail.message); },
  });
  const statusMutation = useMutation({
    mutationFn: ({ id, status, lostReason }: { id: number; status: Enquiry['status']; lostReason?: string }) => updateEnquiryStatus(id, status, lostReason),
    onSuccess: async (_, variables) => { await Promise.all([queryClient.invalidateQueries({ queryKey: ['enquiries'] }), queryClient.invalidateQueries({ queryKey: ['front-office-summary'] })]); if (variables.status === 'lost') setLostEnquiry(null); window.dispatchEvent(new CustomEvent('firstgear:toast', { detail: { message: variables.status === 'lost' ? 'Enquiry closed as lost.' : 'Enquiry status updated.' } })); },
    onError: report,
  });
  const rows = useMemo(() => (query.data?.items ?? []).filter((item) => statusFilter === 'all' || item.status === statusFilter), [query.data, statusFilter]);
  const allCourses = catalog.data ?? [];
  const activationLink = invitation ? `${window.location.origin}/activate?token=${encodeURIComponent(invitation.token)}` : '';

  async function submitTrial(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!trialEnquiry) return;
    const form = new FormData(event.currentTarget);
    await trialMutation.mutateAsync({ id: trialEnquiry.id, trialAt: new Date(String(form.get('trialAt'))).toISOString(), pickupAddress: String(form.get('pickupAddress')).trim(), dateOfBirth: String(form.get('dateOfBirth') || '') || undefined });
  }
  async function submitEnquiry(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); const form = new FormData(event.currentTarget);
    await createMutation.mutateAsync({ fullName: String(form.get('fullName')).trim(), phone: String(form.get('phone')).trim(), email: String(form.get('email')).trim(), course: String(form.get('course')), source: String(form.get('source')) as EnquirySource, status: 'new', followUpAt: String(form.get('followUpAt') || '') || undefined });
  }
  async function submitEdit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!editEnquiry) return;
    const form = new FormData(event.currentTarget);
    await editMutation.mutateAsync({ id: editEnquiry.id, identity: { fullName: String(form.get('fullName')).trim(), phone: String(form.get('phone')).trim(), email: String(form.get('email')).trim(), followUpAt: String(form.get('followUpAt') || '') || undefined } });
  }
  async function submitConversion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!convertEnquiryRow) return;
    const form = new FormData(event.currentTarget); setFlowError('');
    await convertMutation.mutateAsync({ id: convertEnquiryRow.id, identity: { full_name: String(form.get('fullName')), phone: String(form.get('phone')), email: String(form.get('email')), course_id: Number(form.get('courseId')) } });
  }
  async function copyActivationLink() {
    try { await navigator.clipboard.writeText(activationLink); setCopyState('copied'); }
    catch { setCopyState('failed'); }
  }

  const columns: DataColumn<Enquiry>[] = [
    { key: 'learner', header: 'Prospective learner', render: row => <><strong className="table-primary">{row.fullName}</strong><span className="table-secondary">{row.phone}</span><span className="table-secondary">{row.email || 'Email not recorded'}</span></> },
    { key: 'course', header: 'Interested in', render: row => row.course },
    { key: 'source', header: 'Source', render: row => row.source },
    { key: 'status', header: 'Status', render: row => <StatusBadge status={row.status} /> },
    { key: 'created', header: 'Added', render: row => formatDateTime(row.createdAt) },
    { key: 'next', header: 'Next action', render: row => <div className="enquiry-actions">
      {row.followUpAt && <span className="enquiry-next-copy">Follow up by {followUpLabel(row.followUpAt)}</span>}
      {row.status === 'new' && <><span className="enquiry-next-copy">Reach out and confirm interest.</span><button className="table-action" type="button" disabled={statusMutation.isPending} onClick={() => statusMutation.mutate({ id: row.id, status: 'contacted' })}>Mark as contacted</button></>}
      {row.status === 'contacted' && <><span className="enquiry-next-copy">Offer a trial lesson.</span><button className="table-action" type="button" onClick={() => setTrialEnquiry(row)}>Schedule trial</button></>}
      {row.status === 'trial_scheduled' && <div className="next-action-cell"><strong>{row.trialAt ? formatDateTime(row.trialAt) : 'Trial time not available'}</strong><StatusBadge status={row.trialStatus ?? 'pending'} label={row.trialStatus === 'scheduled' ? 'Awaiting instructor' : row.trialStatus ? `Trial ${row.trialStatus.replaceAll('_', ' ')}` : 'Trial scheduled'} /><span className="enquiry-next-copy">The instructor records completion or no-show in My Day.</span></div>}
      {row.status === 'trial_done' && <><span className="enquiry-next-copy">Trial completed. Ready for enrollment.</span><button className="table-action" type="button" onClick={() => setConvertEnquiryRow(row)}>Convert to learner</button></>}
      {row.status === 'converted' && row.convertedLearnerId && <><span className="enquiry-next-copy">Learner and enrollment are active.</span><Link className="text-button" to={`/learners/${row.convertedLearnerId}`}>View learner →</Link><button className="table-action" type="button" disabled={!row.email || inviteMutation.isPending} title={!row.email ? 'Add a learner email before issuing an activation link.' : 'Issues a new activation link if the learner has not activated their account.'} onClick={() => inviteMutation.mutate({ learnerId: row.convertedLearnerId!, learnerName: row.fullName, email: row.email })}>Issue activation link</button></>}
      {!['converted', 'lost'].includes(row.status) && <button className="table-action muted" type="button" onClick={() => setEditEnquiry(row)}>Edit contact details</button>}
      {['new', 'contacted', 'trial_done'].includes(row.status) && <button className="table-action enquiry-close-action" type="button" disabled={statusMutation.isPending} onClick={() => setLostEnquiry(row)}><CircleX/>Close as lost</button>}
      {row.status === 'trial_scheduled' && <><span className="enquiry-next-copy">If the learner cancels, cancel the trial from Schedule first. The enquiry returns to Contacted.</span><Link className="text-button" to="/schedule">Open schedule →</Link></>}
      {row.status === 'lost' && <div className="enquiry-closed-copy"><strong>Closed</strong><span>{row.lostReason || 'No reason recorded.'}</span></div>}
    </div> },
  ];

  return <div>
    <PageHeader eyebrow="FRONT OFFICE" title="Enquiries" description="Track each lead from first contact through trial and enrollment. Each status shows the staff next step." action={<button className="primary-button" type="button" onClick={() => setDialogOpen(true)}><Plus /> Add enquiry</button>} />
    <section className="enquiry-lifecycle" aria-label="Enquiry status guide"><div className="enquiry-lifecycle-heading"><span className="eyebrow">STATUS GUIDE</span><h2>One clear next step at a time.</h2><p>Trial completion is recorded by the assigned instructor. A no-show returns the enquiry to Contacted so staff can arrange another trial.</p></div><ol>{[['New','Lead received'],['Contacted','Staff reached out'],['Trial booked','Lesson is scheduled'],['Trial complete','Ready to enroll'],['Converted','Learner created']].map(([title,detail],index)=><li key={title}><span>{String(index+1).padStart(2,'0')}</span><strong>{title}</strong><small>{detail}</small></li>)}</ol><p className="enquiry-lost-note"><CircleX/> <span><strong>Lost</strong> is a final closed status. Staff must enter a reason. Cancel a booked trial in Schedule before closing its enquiry.</span></p></section>
    <section className="panel">
      <div className="panel-toolbar"><div className="toolbar-left"><label className="search-field search-field-wide"><Search /><input value={search} onChange={event => setSearch(event.target.value)} placeholder="Search name, phone or email" aria-label="Search enquiries" /></label><select className="select-control" aria-label="Filter enquiries by status" value={statusFilter} onChange={event => setStatusFilter(event.target.value)}><option value="all">All statuses</option><option value="new">New</option><option value="contacted">Contacted</option><option value="trial_scheduled">Trial booked</option><option value="trial_done">Trial complete</option><option value="converted">Converted</option><option value="lost">Lost</option></select></div><span className="table-secondary">{rows.length} {rows.length === 1 ? 'enquiry' : 'enquiries'} shown</span></div>
      {query.isError ? <ErrorCard message="The enquiry list could not be loaded." onRetry={() => void query.refetch()} /> : query.isLoading ? <div className="loading-row">Loading enquiries…</div> : rows.length ? <DataTable columns={columns} rows={rows} rowKey={row => row.id} /> : <EmptyState title="No matching enquiries" description="Try another search or add a new enquiry." action={<button className="secondary-button" type="button" onClick={() => setDialogOpen(true)}><UserRoundPlus /> Add enquiry</button>} compact />}
      {inviteMutation.error && !conversion && !invitation && <p className="flow-error" role="alert">{flowError}</p>}
    </section>
    <FormDialog open={dialogOpen} onOpenChange={setDialogOpen} title="Add an enquiry" description="Email can be added now or confirmed before conversion." submitLabel="Save enquiry" submitting={createMutation.isPending} onSubmit={event => void submitEnquiry(event)}>
      <div className="form-grid">
        <label className="form-field full">Learner name<input className="form-control" name="fullName" placeholder="e.g. Aisha Khan" required minLength={2} /></label>
        <label className="form-field">Phone number<input className="form-control" name="phone" type="tel" placeholder="+91 98765 43210" required pattern="[+0-9 ()-]{10,18}" /></label>
        <label className="form-field">Email address <span className="field-hint">Optional for a new enquiry</span><input className="form-control" name="email" type="email" autoComplete="email" placeholder="learner@example.test" maxLength={160} /></label>
        <label className="form-field">Interested course<select className="form-control" name="course" required disabled={catalog.isPending || catalog.isError}><option value="">{catalog.isPending ? 'Loading courses…' : catalog.isError ? 'Courses unavailable' : 'Choose a course'}</option>{allCourses.map(course => <option key={course.id}>{course.name}</option>)}</select></label>
        <label className="form-field">Follow-up date <span className="field-hint">Optional reminder for staff</span><input className="form-control" name="followUpAt" type="date" /></label>
        <label className="form-field">Enquiry source<select className="form-control" name="source" required>{sources.map(source => <option key={source}>{source}</option>)}</select></label>
      </div>
    </FormDialog>
    {editEnquiry && <FormDialog open onOpenChange={open => { if (!open) setEditEnquiry(null); }} title="Edit enquiry details" description="Confirm the learner's name, phone and email, and set an optional follow-up date." submitLabel="Save details" submitting={editMutation.isPending} onSubmit={event => void submitEdit(event)}>
      <div className="form-grid"><label className="form-field full">Learner name<input className="form-control" name="fullName" defaultValue={editEnquiry.fullName} minLength={2} required /></label><label className="form-field">Phone<input className="form-control" type="tel" name="phone" defaultValue={editEnquiry.phone} pattern="[+0-9 ()-]{10,18}" required /></label><label className="form-field">Email<input className="form-control" type="email" name="email" defaultValue={editEnquiry.email} maxLength={160} /></label><label className="form-field">Follow-up date<input className="form-control" type="date" name="followUpAt" defaultValue={editEnquiry.followUpAt?.slice(0, 10) ?? ''} /></label></div>
    </FormDialog>}
    {lostEnquiry && <FormDialog open onOpenChange={open => { if (!open && !statusMutation.isPending) setLostEnquiry(null); }} title="Close enquiry as lost" description={`${lostEnquiry.fullName} will move to a final closed status. Add a short reason so the school has a clear record.`} submitLabel="Close enquiry" submitting={statusMutation.isPending} onSubmit={event => { event.preventDefault(); const form=new FormData(event.currentTarget); const reason=String(form.get('lostReason')).trim(); if (reason) statusMutation.mutate({id:lostEnquiry.id,status:'lost',lostReason:reason}); }}><label className="form-field">Reason for closing<textarea className="form-control textarea" name="lostReason" maxLength={200} minLength={3} placeholder="For example: learner chose another school" required /></label></FormDialog>}
    {trialEnquiry && <FormDialog open onOpenChange={open => { if (!open) setTrialEnquiry(null); }} title="Schedule a trial lesson" description={`${trialEnquiry.fullName} · ${trialEnquiry.course}`} submitLabel="Book trial" submitting={trialMutation.isPending} onSubmit={event => void submitTrial(event)}><div className="form-grid"><label className="form-field full">Trial date and time<input className="form-control" name="trialAt" type="datetime-local" required min={new Date().toISOString().slice(0, 16)} /></label><label className="form-field">Date of birth<input className="form-control" name="dateOfBirth" type="date" max={new Date().toISOString().slice(0, 10)} required={trialEnquiry.course.toLowerCase().includes('car')} /></label><label className="form-field">Pickup address<input className="form-control" name="pickupAddress" placeholder="Street, area, Pune" /></label><p className="field-hint full">Date of birth is needed to check the minimum age for a car course. Available instructor and vehicle are assigned by the server.</p></div></FormDialog>}
    {convertEnquiryRow && <FormDialog open onOpenChange={open => { if (!open) { setConvertEnquiryRow(null); setFlowError(''); } }} title="Convert to learner" description="Confirm the learner identity and course. A learner account, enrollment and invoice will be created together." submitLabel="Confirm and convert" submitting={convertMutation.isPending} onSubmit={event => void submitConversion(event)}>
      <div className="form-grid"><label className="form-field full">Confirmed learner name<input className="form-control" name="fullName" defaultValue={convertEnquiryRow.fullName} minLength={2} maxLength={120} required /></label><label className="form-field">Confirmed phone<input className="form-control" name="phone" type="tel" defaultValue={convertEnquiryRow.phone} pattern="[+0-9 ()-]{10,18}" required /></label><label className="form-field">Confirmed email<input className="form-control" name="email" type="email" defaultValue={convertEnquiryRow.email} maxLength={160} required /></label><label className="form-field full">Enrollment course<select className="form-control" name="courseId" required defaultValue={allCourses.find(course => course.name === convertEnquiryRow.course)?.id ?? ''}>{allCourses.map(course => <option key={course.id} value={course.id}>{course.name}</option>)}</select></label></div>
      {flowError && <p className="flow-error" role="alert">{flowError}</p>}
    </FormDialog>}
    {(conversion || invitation) && <div className="dialog-backdrop" role="presentation" onMouseDown={event => { if (event.target === event.currentTarget) { setConversion(null); setInvitation(null); setFlowError(''); } }}><section className="form-dialog conversion-result-dialog" role="dialog" aria-modal="true" aria-labelledby="conversion-result-title"><header className="dialog-header"><div><span className="eyebrow">ENROLLMENT COMPLETE</span><h2 id="conversion-result-title">{conversion ? `${conversion.learner.fullName} is now enrolled` : `Activation for ${invitation?.learnerName}`}</h2><p>{conversion ? 'Enrollment and invoice were created from the completed trial.' : 'The invitation link is shown once here. Copy it before closing.'}</p></div><button className="icon-button" aria-label="Close" type="button" onClick={() => { setConversion(null); setInvitation(null); setFlowError(''); }}>×</button></header><div className="dialog-body">
        {conversion && <div className="conversion-receipt-grid"><article><span>Learner</span><strong>#{conversion.learner.id} · {conversion.learner.fullName}</strong><small>{conversion.learner.email}</small></article><article><span>Enrollment</span><strong>#{conversion.enrollmentId}</strong><small>{conversion.learner.course} · {conversion.balance.remaining} lessons remaining</small></article><article><span>Invoice</span><strong>{conversion.invoice.number}</strong><small>₹{conversion.invoice.total.toLocaleString('en-IN')} total · ₹{(conversion.invoice.total - conversion.invoice.paid).toLocaleString('en-IN')} due</small></article><article><span>Activation</span><strong>{conversion.activationState === 'active' ? 'Active' : 'Invitation needed'}</strong><small>Account uses learner-selected password</small></article></div>}
        {(conversion?.activationState === 'pending' || invitation) && <section className="activation-link-panel"><div className="activation-link-heading"><ShieldCheck /><div><strong>One-time learner activation</strong><span>Link expires 24 hours after issue. Reissuing invalidates the previous link.</span></div></div>{invitation ? <><label className="form-field">Activation link<input className="form-control activation-link-input" readOnly value={activationLink} onFocus={event => event.currentTarget.select()} /></label><button className="secondary-button copy-link-button" type="button" onClick={() => void copyActivationLink()}>{copyState === 'copied' ? <Check /> : <Copy />}{copyState === 'copied' ? 'Copied' : 'Copy activation link'}</button>{copyState === 'failed' && <p className="field-hint">Clipboard permission was unavailable. Select and copy the link above.</p>}</> : <button className="primary-button" type="button" disabled={inviteMutation.isPending} onClick={() => conversion && inviteMutation.mutate({ learnerId: conversion.learner.id, learnerName: conversion.learner.fullName, email: conversion.learner.email })}>{inviteMutation.isPending ? 'Issuing link…' : 'Issue activation link'}</button>}</section>}
        {flowError && <p className="flow-error" role="alert">{flowError}</p>}
      </div><footer className="dialog-footer"><button className="secondary-button" type="button" onClick={() => { setConversion(null); setInvitation(null); setFlowError(''); }}>Close</button></footer></section></div>}
    {inviteMutation.isPending && !conversion && <div className="sr-only" role="status">Issuing learner activation</div>}
  </div>;
}
