import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Plus, Search, UserRoundPlus } from 'lucide-react';
import { listApiCourses, bookTrial, convertEnquiry, createEnquiry, listEnquiries, updateEnquiryStatus } from '../services/front-office';
import type { Enquiry, EnquirySource } from '../types';
import { DataTable, type DataColumn } from '@/shared/components/data-table';
import { FormDialog } from '@/shared/components/form-dialog';
import { PageHeader } from '@/shared/components/page-header';
import { StatusBadge } from '@/shared/components/status-badge';
import { ErrorCard } from '@/shared/components/error-card';
import { EmptyState } from '@/shared/components/empty-state';
import { useApiError } from '@/shared/api/use-api-error';
import { formatDateTime } from '@/shared/lib/format';
import { Link, useLocation } from 'react-router-dom';

const sources: EnquirySource[] = ['WhatsApp', 'Walk-in', 'Phone call'];


export function EnquiriesPage() {
  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const location = useLocation();
  const [dialogOpen, setDialogOpen] = useState(location.state?.create === true);
  const catalog = useQuery({ queryKey: ['courses'], queryFn: listApiCourses });
  const courses = catalog.data?.map(course => course.name) ?? [];
  const [trialEnquiry, setTrialEnquiry] = useState<Enquiry | null>(null);
  const queryClient = useQueryClient();
  const { report } = useApiError();
  useEffect(() => { const timer = window.setTimeout(() => setDebouncedSearch(search.trim()), 300); return () => window.clearTimeout(timer); }, [search]);
  const query = useQuery({ queryKey: ['enquiries', debouncedSearch], queryFn: () => listEnquiries(debouncedSearch) });
  const createMutation = useMutation({
    mutationFn: createEnquiry,
    onSuccess: async () => { await Promise.all([queryClient.invalidateQueries({ queryKey: ['enquiries'] }), queryClient.invalidateQueries({ queryKey: ['front-office-summary'] })]); setDialogOpen(false); window.dispatchEvent(new CustomEvent('firstgear:toast', { detail: { message: 'Enquiry added.' } })); },
    onError: report,
  });
  const trialMutation = useMutation({
    mutationFn: ({ id, trialAt, pickupAddress, dateOfBirth }: { id: number; trialAt: string; pickupAddress: string; dateOfBirth?: string }) => bookTrial(id, trialAt, pickupAddress, dateOfBirth),
    onSuccess: async () => { await Promise.all([queryClient.invalidateQueries({ queryKey: ['enquiries'] }), queryClient.invalidateQueries({ queryKey: ['front-office-summary'] })]); setTrialEnquiry(null); window.dispatchEvent(new CustomEvent('firstgear:toast', { detail: { message: 'Trial lesson scheduled.' } })); },
    onError: report,
  });
  const convertMutation = useMutation({
    mutationFn: convertEnquiry,
    onSuccess: async (learner) => { await Promise.all([queryClient.invalidateQueries({ queryKey: ['enquiries'] }), queryClient.invalidateQueries({ queryKey: ['learners'] }), queryClient.invalidateQueries({ queryKey: ['invoices'] }), queryClient.invalidateQueries({ queryKey: ['front-office-summary'] })]); window.dispatchEvent(new CustomEvent('firstgear:toast', { detail: { message: `Enquiry converted. Invoice created for ${learner.fullName}.` } })); },
    onError: report,
  });
  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: number; status: Enquiry['status'] }) => updateEnquiryStatus(id, status),
    onSuccess: async () => { await Promise.all([queryClient.invalidateQueries({ queryKey: ['enquiries'] }), queryClient.invalidateQueries({ queryKey: ['front-office-summary'] })]); },
    onError: report,
  });
  const rows = useMemo(() => (query.data?.items ?? []).filter((item) => statusFilter === 'all' || item.status === statusFilter), [query.data, statusFilter]);

  async function submitTrial(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!trialEnquiry) return;
    const form = new FormData(event.currentTarget);
    await trialMutation.mutateAsync({ id: trialEnquiry.id, trialAt: new Date(String(form.get('trialAt'))).toISOString(), pickupAddress: String(form.get('pickupAddress')).trim(), dateOfBirth: String(form.get('dateOfBirth') || '') || undefined });
  }

  async function submitEnquiry(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    await createMutation.mutateAsync({
      fullName: String(form.get('fullName')).trim(),
      phone: String(form.get('phone')).trim(),
      course: String(form.get('course')),
      source: String(form.get('source')) as EnquirySource,
      status: 'new',
    });
  }

  const columns: DataColumn<Enquiry>[] = [
    { key: 'learner', header: 'Prospective learner', render: (row) => <><strong className="table-primary">{row.fullName}</strong><span className="table-secondary">{row.phone}</span></> },
    { key: 'course', header: 'Interested in', render: (row) => row.course },
    { key: 'source', header: 'Source', render: (row) => row.source },
    { key: 'status', header: 'Status', render: (row) => <StatusBadge status={row.status} /> },
    { key: 'created', header: 'Added', render: (row) => formatDateTime(row.createdAt) },
    { key: 'next', header: 'Next action', render: (row) => row.status === 'new' ? <button className="table-action" type="button" onClick={() => statusMutation.mutate({ id: row.id, status: 'contacted' })}>Mark contacted</button> : row.status === 'contacted' ? <button className="table-action" type="button" onClick={() => setTrialEnquiry(row)}>Book trial</button> : row.status === 'trial_scheduled' ? <div className="next-action-cell"><span className="table-secondary">{row.trialAt ? formatDateTime(row.trialAt) : 'Scheduled'}</span><button className="table-action" type="button" onClick={() => statusMutation.mutate({ id: row.id, status: 'trial_done' })}>Mark done</button></div> : row.status === 'trial_done' ? <button className="table-action" type="button" disabled={convertMutation.isPending} onClick={() => convertMutation.mutate(row.id)}>Convert to learner</button> : row.status === 'converted' && row.convertedLearnerId ? <Link className="text-button" to={`/learners/${row.convertedLearnerId}`}>View learner →</Link> : <span className="muted-text">{row.followUpAt ? formatDateTime(row.followUpAt) : '—'}</span> },
  ];

  return (
    <div>
      <PageHeader eyebrow="FRONT OFFICE" title="Enquiries" description="Capture every new learner lead and keep the next step visible." action={<button className="primary-button" type="button" onClick={() => setDialogOpen(true)}><Plus /> Add enquiry</button>} />
      <section className="panel">
        <div className="panel-toolbar"><div className="toolbar-left"><label className="search-field search-field-wide"><Search /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search name or phone" aria-label="Search enquiries" /></label><select className="select-control" aria-label="Filter enquiries by status" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}><option value="all">All statuses</option><option value="new">New</option><option value="contacted">Contacted</option><option value="trial_scheduled">Trial booked</option><option value="trial_done">Trial done</option><option value="converted">Converted</option><option value="lost">Lost</option></select></div><span className="table-secondary">{rows.length} {rows.length === 1 ? 'enquiry' : 'enquiries'}</span></div>
        {query.isError ? <ErrorCard message="The enquiry list could not be loaded." onRetry={() => void query.refetch()} /> : query.isLoading ? <div className="loading-row">Loading enquiries…</div> : rows.length ? <DataTable columns={columns} rows={rows} rowKey={(row) => row.id} /> : <EmptyState title="No matching enquiries" description="Try another search or add a new enquiry." action={<button className="secondary-button" type="button" onClick={() => setDialogOpen(true)}><UserRoundPlus /> Add enquiry</button>} compact />}
      </section>
      <FormDialog open={dialogOpen} onOpenChange={setDialogOpen} title="Add an enquiry" description="Record the learner’s interest so your team can follow up." submitLabel="Save enquiry" submitting={createMutation.isPending} onSubmit={(event) => void submitEnquiry(event)}>
        <div className="form-grid">
          <label className="form-field full">Learner name<input className="form-control" name="fullName" placeholder="e.g. Aisha Khan" required minLength={2} /></label>
          <label className="form-field">Phone number<input className="form-control" name="phone" type="tel" placeholder="+91 98765 43210" required pattern="[+0-9 ()-]{10,18}" /></label>
          <label className="form-field">Interested course{catalog.isError && <span role="alert">Could not load courses.</span>}<select className="form-control" name="course" required>{courses.map((course) => <option key={course}>{course}</option>)}</select></label>
          <label className="form-field full">Enquiry source<select className="form-control" name="source" required>{sources.map((source) => <option key={source}>{source}</option>)}</select></label>
        </div>
      </FormDialog>
      {trialEnquiry && <FormDialog open onOpenChange={(open) => { if (!open) setTrialEnquiry(null); }} title="Schedule a trial lesson" description={`${trialEnquiry.fullName} · ${trialEnquiry.course}`} submitLabel="Book trial" submitting={trialMutation.isPending} onSubmit={(event) => void submitTrial(event)}><div className="form-grid"><label className="form-field full">Trial date and time<input className="form-control" name="trialAt" type="datetime-local" required min={new Date().toISOString().slice(0,16)} /></label><label className="form-field">Date of birth<input className="form-control" name="dateOfBirth" type="date" max={new Date().toISOString().slice(0,10)} required={trialEnquiry.course.toLowerCase().includes('car')} /></label><label className="form-field">Pickup address<input className="form-control" name="pickupAddress" placeholder="Street, area, Pune" /></label><p className="field-hint full">Date of birth is needed to check the minimum age for a car course.</p></div></FormDialog>}
    </div>
  );
}
