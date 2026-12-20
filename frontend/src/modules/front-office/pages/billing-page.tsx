import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ArrowDownToLine, CircleDollarSign, Search } from 'lucide-react';
import { listDues, listInvoices } from '../services/front-office';
import type { Invoice, LearnerDue } from '../types';
import { RecordPaymentDialog } from '../components/record-payment-dialog';
import { DataTable, type DataColumn } from '@/shared/components/data-table';
import { EmptyState } from '@/shared/components/empty-state';
import { ErrorCard } from '@/shared/components/error-card';
import { Money } from '@/shared/components/money';
import { PageHeader } from '@/shared/components/page-header';
import { StatusBadge } from '@/shared/components/status-badge';
import { formatDateTime } from '@/shared/lib/format';
import { useAuth } from '@/shared/auth/auth-context';

function downloadCsv(filename: string, rows: Record<string, string | number>[]) {
  if (!rows.length) return;
  const fields = Object.keys(rows[0]);
  const escape = (value: string | number) => `"${String(value).replaceAll('"', '""')}"`;
  const csv = [fields.map(escape).join(','), ...rows.map((row) => fields.map((field) => escape(row[field])).join(','))].join('\r\n');
  const url = URL.createObjectURL(new Blob([`\ufeff${csv}`], { type: 'text/csv;charset=utf-8' }));
  const anchor = document.createElement('a'); anchor.href = url; anchor.download = filename; anchor.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 0);
}

type BillingTab = 'Invoices' | 'Dues';

export function BillingPage() {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState<BillingTab>('Invoices');
  const [search, setSearch] = useState('');
  const [selectedInvoice, setSelectedInvoice] = useState<Invoice | null>(null);
  const query = useQuery({ queryKey: ['invoices'], queryFn: listInvoices });
  const duesQuery = useQuery({ queryKey: ['dues'], queryFn: listDues, enabled: activeTab === 'Dues' });
  const allRows = query.data?.items ?? [];
  const outstanding = allRows.filter((invoice) => invoice.status !== 'void' && invoice.total > invoice.paid);
  const rows = useMemo(() => {
    const source = activeTab === 'Dues' ? outstanding : allRows;
    const term = search.toLowerCase().trim();
    return source.filter((invoice) => !term || invoice.learnerName.toLowerCase().includes(term) || invoice.number.toLowerCase().includes(term));
  }, [activeTab, allRows, outstanding, search]);
  const dues = useMemo(() => (duesQuery.data?.items ?? []).filter((row) => !search.trim() || row.fullName.toLowerCase().includes(search.trim().toLowerCase()) || row.phone.includes(search.trim())), [duesQuery.data, search]);
  const dueTotal = outstanding.reduce((sum, invoice) => sum + invoice.total - invoice.paid, 0);
  const collected = allRows.reduce((sum, invoice) => sum + invoice.paid, 0);

  const columns: DataColumn<Invoice>[] = [
    { key: 'invoice', header: 'Invoice', render: (row) => <><Link className="table-primary table-link" to={`/billing/invoices/${row.id}`}>{row.number}</Link><span className="table-secondary">Issued {formatDateTime(row.issuedAt)}</span></> },
    { key: 'learner', header: 'Learner', render: (row) => <Link className="table-link" to={`/learners/${row.learnerId}`}>{row.learnerName}</Link> },
    { key: 'due-date', header: 'Due date', render: (row) => row.dueAt ? formatDateTime(row.dueAt) : <span className="muted-text">Not set</span> },
    { key: 'total', header: 'Total', render: (row) => <Money amount={row.total} /> },
    { key: 'balance', header: 'Balance', render: (row) => <Money amount={row.total - row.paid} muted={row.total === row.paid} /> },
    { key: 'status', header: 'Status', render: (row) => <StatusBadge status={row.status} /> },
    { key: 'action', header: '', render: (row) => user?.role === 'owner' ? <span className="muted-text">Read only</span> : row.status !== 'void' && row.total > row.paid ? <button className="table-action" type="button" onClick={() => setSelectedInvoice(row)}>Record payment</button> : <span className="muted-text">{row.status === 'void' ? 'Voided' : 'Settled'}</span> },
  ];
  const dueColumns: DataColumn<LearnerDue>[] = [
    { key: 'learner', header: 'Learner', render: (row) => <><Link className="table-link table-primary" to={`/learners/${row.learnerId}`}>{row.fullName}</Link><span className="table-secondary">{row.phone}</span></> },
    { key: 'oldest', header: 'Oldest invoice', render: (row) => formatDateTime(row.oldestInvoiceDate) },
    { key: 'due', header: 'Outstanding balance', render: (row) => <Money amount={row.due} /> },
    { key: 'action', header: '', render: (row) => <Link className="text-button" to={`/learners/${row.learnerId}`}>View learner →</Link> },
  ];

  function exportRows() {
    if (activeTab === 'Dues') {
      downloadCsv('firstgear-dues.csv', dues.map((row) => ({ learner: row.fullName, phone: row.phone, oldest_invoice: row.oldestInvoiceDate, balance_inr: row.due })));
      return;
    }
    downloadCsv('firstgear-invoices.csv', rows.map((row) => ({ invoice: row.number, learner: row.learnerName, issued: row.issuedAt, total_inr: row.total, paid_inr: row.paid, balance_inr: row.total - row.paid, status: row.status })));
  }

  return <div>
    <PageHeader eyebrow={user?.role === 'owner' ? 'FINANCE OVERVIEW' : 'FRONT OFFICE'} title={user?.role === 'owner' ? 'Finance' : 'Billing'} description={user?.role === 'owner' ? 'School-wide invoices, collections and outstanding learner balances.' : 'Invoices, recorded payments and learner dues in one place.'} action={user?.role === 'owner' ? undefined : <Link className="secondary-button" to="/learners"><CircleDollarSign /> Learner accounts</Link>} />
    <section className="summary-strip"><article className="summary-tile"><span>Outstanding dues</span><strong><Money amount={duesQuery.data?.items.reduce((sum, row) => sum + row.due, 0) ?? dueTotal} /></strong><small>{duesQuery.data?.total ?? outstanding.length} learners with a balance</small></article><article className="summary-tile"><span>Payments recorded</span><strong><Money amount={collected} /></strong><small>Across listed invoices</small></article><article className="summary-tile"><span>Invoice count</span><strong>{allRows.length}</strong><small>Current invoice records</small></article></section>
    <section className="panel billing-panel">
      <div className="tabs-row billing-tabs" role="tablist" aria-label="Billing views">{(['Invoices','Dues'] as BillingTab[]).map((tab) => <button className={`tab-button${activeTab === tab ? ' active' : ''}`} key={tab} type="button" role="tab" aria-selected={activeTab === tab} onClick={() => setActiveTab(tab)}>{tab}{tab === 'Dues' && (duesQuery.data?.total ?? outstanding.length) > 0 && <span className="tab-count">{duesQuery.data?.total ?? outstanding.length}</span>}</button>)}</div>
      <div className="panel-toolbar"><label className="search-field search-field-wide"><Search /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder={activeTab === 'Dues' ? 'Search learner or phone' : 'Search learner or invoice number'} aria-label="Search billing" /></label><button className="secondary-button" type="button" onClick={exportRows}><ArrowDownToLine /> Export CSV</button></div>
      {activeTab === 'Dues' ? duesQuery.isError ? <ErrorCard message="Outstanding balances could not be loaded." onRetry={() => void duesQuery.refetch()} /> : duesQuery.isLoading ? <div className="loading-row">Loading learner dues…</div> : dues.length ? <DataTable columns={dueColumns} rows={dues} rowKey={(row) => row.learnerId} /> : <EmptyState title="No outstanding dues" description="All learner balances are settled." compact /> : query.isError ? <ErrorCard message="Billing records could not be loaded." onRetry={() => void query.refetch()} /> : query.isLoading ? <div className="loading-row">Loading billing records…</div> : rows.length ? <DataTable columns={columns} rows={rows} rowKey={(row) => row.id} /> : <EmptyState title="No invoices found" description="Try another search." compact />}
    </section>
    {user?.role !== 'owner' && <div className="demo-note">Government fees remain separate from school fees on invoice details.</div>}
    {selectedInvoice && <RecordPaymentDialog invoice={selectedInvoice} open onOpenChange={(open) => { if (!open) setSelectedInvoice(null); }} />}
  </div>;
}
