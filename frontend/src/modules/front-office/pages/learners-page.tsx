import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Search, UserRoundPlus } from 'lucide-react';
import { listLearners } from '../services/front-office';
import type { Learner } from '../types';
import { DataTable, type DataColumn } from '@/shared/components/data-table';
import { EmptyState } from '@/shared/components/empty-state';
import { ErrorCard } from '@/shared/components/error-card';
import { Money } from '@/shared/components/money';
import { PageHeader } from '@/shared/components/page-header';
import { StatusBadge } from '@/shared/components/status-badge';
import { useAuth } from '@/shared/auth/auth-context';

export function LearnersPage() {
  const { user } = useAuth();
  const [page, setPage] = useState(0);
  const size = 25;
  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  useEffect(() => { const timer = window.setTimeout(() => { setPage(0); setDebouncedSearch(search.trim()); }, 300); return () => window.clearTimeout(timer); }, [search]);
  const query = useQuery({ queryKey: ['learners', debouncedSearch, page], queryFn: () => listLearners(debouncedSearch, page * size, size) });
  const rows = useMemo(() => query.data?.items ?? [], [query.data]);
  const columns: DataColumn<Learner>[] = [
    { key: 'learner', header: 'Learner', render: (row) => <><Link className="table-primary table-link" to={`/learners/${row.id}`}>{row.fullName}</Link><span className="table-secondary">{row.phone}</span></> },
    { key: 'course', header: 'Course', render: (row) => row.course },
    { key: 'lessons', header: 'Course progress', render: (row) => row.lessonsCompleted !== undefined && row.lessonsTotal !== undefined ? <div className="learner-progress"><div className="progress-track"><span style={{ width: `${row.lessonsTotal ? Math.min(100, Math.round(row.lessonsCompleted / row.lessonsTotal * 100)) : 0}%` }} /></div><span>{row.lessonsCompleted} / {row.lessonsTotal} lessons</span></div> : <span className="muted-text">Not available</span> },
    { key: 'balance', header: 'Balance due', render: (row) => row.balanceDue === undefined ? <span className="muted-text">Not available</span> : <Money amount={row.balanceDue} muted={row.balanceDue === 0} /> },
    { key: 'status', header: 'Status', render: (row) => <StatusBadge status={row.status} /> },
    { key: 'action', header: '', render: (row) => <Link className="text-button" to={`/learners/${row.id}`}>View record <span aria-hidden="true">→</span></Link> },
  ];

  return <div>
    <PageHeader eyebrow={user?.role === 'owner' ? 'OWNER OVERSIGHT' : 'FRONT OFFICE'} title="Learners" description="Search learner records, course progress and outstanding balances." action={user?.role === 'staff' ? <Link className="secondary-button" to="/enquiries"><UserRoundPlus /> Start from an enquiry</Link> : undefined} />
    <section className="panel">
      <div className="panel-toolbar"><div className="toolbar-left"><label className="search-field search-field-wide"><Search /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search name or phone" aria-label="Search learners" /></label></div><span className="table-secondary">{query.data?.total ?? 0} learner records</span></div>
      {query.isError ? <ErrorCard message="Learners could not be loaded." onRetry={() => void query.refetch()} /> : query.isLoading ? <div className="loading-row">Loading learner records…</div> : rows.length ? <DataTable columns={columns} rows={rows} rowKey={(row) => row.id} /> : <EmptyState title="No learners found" description="Try a different name or phone number." compact />}
      {query.data && query.data.total > size && <nav aria-label="Learner pages" className="panel-toolbar">
        <button className="secondary-button" disabled={!page} onClick={()=>setPage(page-1)}>Previous</button>
        <span>Page {page+1} of {Math.ceil(query.data.total/size)}</span>
        <button className="secondary-button" disabled={(page+1)*size >= query.data.total} onClick={()=>setPage(page+1)}>Next</button>
      </nav>}
    </section>
  </div>;
}
