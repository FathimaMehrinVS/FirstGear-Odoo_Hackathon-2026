import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ArrowDownToLine, CircleDollarSign, Search } from 'lucide-react';
import { listInvoices } from '../services/front-office';
import type { Invoice } from '../types';
import { RecordPaymentDialog } from '../components/record-payment-dialog';
import { DataTable, type DataColumn } from '@/shared/components/data-table';
import { EmptyState } from '@/shared/components/empty-state';
import { ErrorCard } from '@/shared/components/error-card';
import { Money } from '@/shared/components/money';
import { PageHeader } from '@/shared/components/page-header';
import { StatusBadge } from '@/shared/components/status-badge';
import { formatDateTime } from '@/shared/lib/format';

type BillingTab = 'Invoices' | 'Dues';

export function BillingPage() {
  const [activeTab, setActiveTab] = useState<BillingTab>('Invoices');
  const [search, setSearch] = useState('');
  const [selectedInvoice, setSelectedInvoice] = useState<Invoice | null>(null);
  const query = useQuery({ queryKey: ['invoices'], queryFn: listInvoices });
  const allRows = query.data?.items ?? [];
  const outstanding = allRows.filter((invoice) => invoice.status !== 'void' && invoice.total > invoice.paid);
  const rows = useMemo(() => {
    const source = activeTab === 'Dues' ? outstanding : allRows;
    const term = search.toLowerCase().trim();
    return source.filter((invoice) => !term || invoice.learnerName.toLowerCase().includes(term) || invoice.number.toLowerCase().includes(term));
  }, [activeTab, allRows, outstanding, search]);
  const dueTotal = outstanding.reduce((sum, invoice) => sum + invoice.total - invoice.paid, 0);
  const collected = allRows.reduce((sum, invoice) => sum + invoice.paid, 0);

  const columns: DataColumn<Invoice>[] = [
    { key: 'invoice', header: 'Invoice', render: (row) => <><Link className="table-primary table-link" to={`/billing/invoices/${row.id}`}>{row.number}</Link><span className="table-secondary">Issued {formatDateTime(row.issuedAt)}</span></> },
    { key: 'learner', header: 'Learner', render: (row) => <Link className="table-link" to={`/learners/${row.learnerId}`}>{row.learnerName}</Link> },
    { key: 'due-date', header: 'Due date', render: (row) => row.dueAt ? formatDateTime(row.dueAt) : <span className="muted-text">Not set</span> },
    { key: 'total', header: 'Total', render: (row) => <Money amount={row.total} /> },
    { key: 'balance', header: 'Balance', render: (row) => <Money amount={row.total - row.paid} muted={row.total === row.paid} /> },
    { key: 'status', header: 'Status', render: (row) => <StatusBadge status={row.status} /> },
    { key: 'action', header: '', render: (row) => row.status !== 'void' && row.total > row.paid ? <button className="table-action" type="button" onClick={() => setSelectedInvoice(row)}>Record payment</button> : <span className="muted-text">{row.status === 'void' ? 'Voided' : 'Settled'}</span> },
  ];

  return <div>
    <PageHeader eyebrow="FRONT OFFICE" title="Billing" description="Invoices, recorded payments and learner dues in one place." action={<Link className="secondary-button" to="/learners"><CircleDollarSign /> Learner accounts</Link>} />
    <section className="summary-strip"><article className="summary-tile"><span>Outstanding dues</span><strong><Money amount={dueTotal} /></strong><small>{outstanding.length} open invoices</small></article><article className="summary-tile"><span>Payments recorded</span><strong><Money amount={collected} /></strong><small>Across listed invoices</small></article><article className="summary-tile"><span>Invoice count</span><strong>{allRows.length}</strong><small>Current preview data</small></article></section>
    <section className="panel billing-panel">
      <div className="tabs-row billing-tabs" role="tablist" aria-label="Billing views">{(['Invoices','Dues'] as BillingTab[]).map((tab) => <button className={`tab-button${activeTab === tab ? ' active' : ''}`} key={tab} type="button" role="tab" aria-selected={activeTab === tab} onClick={() => setActiveTab(tab)}>{tab}{tab === 'Dues' && outstanding.length > 0 && <span className="tab-count">{outstanding.length}</span>}</button>)}</div>
      <div className="panel-toolbar"><label className="search-field search-field-wide"><Search /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search learner or invoice number" aria-label="Search billing" /></label><button className="secondary-button" type="button" onClick={() => window.dispatchEvent(new CustomEvent('firstgear:toast', { detail: { message: 'CSV export will be connected with the reports API.' } }))}><ArrowDownToLine /> Export</button></div>
      {query.isError ? <ErrorCard message="Billing records could not be loaded." onRetry={() => void query.refetch()} /> : query.isLoading ? <div className="loading-row">Loading billing records…</div> : rows.length ? <DataTable columns={columns} rows={rows} rowKey={(row) => row.id} /> : <EmptyState title={activeTab === 'Dues' ? 'No outstanding dues' : 'No invoices found'} description={activeTab === 'Dues' ? 'All listed invoices are settled.' : 'Try another search.'} compact />}
    </section>
    <div className="demo-note">Government fees remain separate from school fees on invoice details. Mock payments are held in memory until the page is refreshed.</div>
    {selectedInvoice && <RecordPaymentDialog invoice={selectedInvoice} open onOpenChange={(open) => { if (!open) setSelectedInvoice(null); }} />}
  </div>;
}
