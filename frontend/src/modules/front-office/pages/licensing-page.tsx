import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CalendarClock, Check, ClipboardCheck, ClipboardList, FileCheck2, ShieldCheck, UserRound } from 'lucide-react';
import { apiClient } from '@/shared/api/api-client';
import { getApiError } from '@/shared/api/use-api-error';
import { ErrorCard } from '@/shared/components/error-card';
import { FormDialog } from '@/shared/components/form-dialog';
import { PageHeader } from '@/shared/components/page-header';
import { StatusBadge } from '@/shared/components/status-badge';

type Attempt = { id:number; attempt_no:number; test_date:string; result:'pending'|'passed'|'failed'; lesson_id:number; vehicle_id:number };
type Application = { id:number; stage:string; ll_number:string|null; ll_issued_on:string|null; eligible_from:string|null; expires_on:string|null; expired:boolean; expiry_warning:boolean; enrollment_id:number; learner_id:number; learner_name:string; course_name:string; attempts:Attempt[] };
type ActionTarget = { row:Application; kind:'issue'|'test'|'outcome' };

const stageNames:Record<string,string>={docs_pending:'Documents pending',docs_collected:'Documents collected',ll_applied:'LL application filed',ll_issued:'Learner licence issued',dl_test_booked:'Driving test booked',dl_passed:'Driving licence passed',dl_failed:'Driving test needs retry'};
const localDate=(value:string)=>new Intl.DateTimeFormat('en-IN',{dateStyle:'medium',timeZone:'Asia/Kolkata'}).format(new Date(`${value.slice(0,10)}T12:00:00+05:30`));

export function LicensingPage(){
  const cache=useQueryClient(); const [target,setTarget]=useState<ActionTarget|null>(null); const [error,setError]=useState('');
  const list=useQuery({queryKey:['licences'],queryFn:async()=>(await apiClient.get<Application[]>('/licences')).data});
  const action=useMutation({mutationFn:async({row,kind,body}:{row:Application;kind:'issue'|'test'|'outcome'|'stage';body:object})=>{
    if(kind==='issue')return apiClient.patch(`/licences/${row.id}/issue`,body);
    if(kind==='test')return apiClient.post(`/licences/${row.id}/attempts`,body,{headers:{'Idempotency-Key':crypto.randomUUID()}});
    if(kind==='outcome'){const attempt=row.attempts.find(item=>item.result==='pending');if(!attempt)throw new Error('No pending driving test was found.');return apiClient.patch(`/licences/${row.id}/attempts/${attempt.id}`,body);}
    return apiClient.patch(`/licences/${row.id}/stage`,body);
  },onSuccess:async()=>{setTarget(null);setError('');await Promise.all([cache.invalidateQueries({queryKey:['licences']}),cache.invalidateQueries({queryKey:['lessons']})])},onError:e=>setError(getApiError(e).message)});
  function submit(event:FormEvent<HTMLFormElement>){event.preventDefault();if(!target)return;const data=new FormData(event.currentTarget);const {row,kind}=target;
    if(kind==='issue')action.mutate({row,kind,body:{number:String(data.get('number')).trim(),issued_on:data.get('issuedOn')}});
    else if(kind==='test')action.mutate({row,kind,body:{starts_at:new Date(String(data.get('startsAt'))).toISOString()}});
    else action.mutate({row,kind,body:{result:data.get('result')}});
  }
  const rows=list.data??[]; const dueForResult=(row:Application)=>row.attempts.some(item=>item.result==='pending'&&new Date(`${item.test_date.slice(0,10)}T00:00:00+05:30`).getTime()<=Date.now());
  function nextAction(row:Application){
    if(row.stage==='docs_pending')return <button className="primary-button licensing-action" type="button" disabled={action.isPending} onClick={()=>action.mutate({row,kind:'stage',body:{stage:'docs_collected'}})}><Check size={15}/> Mark documents collected</button>;
    if(row.stage==='docs_collected')return <button className="primary-button licensing-action" type="button" disabled={action.isPending} onClick={()=>action.mutate({row,kind:'stage',body:{stage:'ll_applied'}})}><FileCheck2 size={15}/> Mark LL application filed</button>;
    if(row.stage==='ll_applied')return <button className="primary-button licensing-action" type="button" onClick={()=>setTarget({row,kind:'issue'})}>Record learner licence</button>;
    if(['ll_issued','dl_failed'].includes(row.stage)&&!row.expired)return <button className="primary-button licensing-action" type="button" onClick={()=>setTarget({row,kind:'test'})}><CalendarClock size={15}/> Schedule driving test</button>;
    if(row.stage==='dl_test_booked')return dueForResult(row)?<button className="primary-button licensing-action" type="button" onClick={()=>setTarget({row,kind:'outcome'})}>Record test result</button>:<span className="licensing-next-note">Test appointment is pending</span>;
    if(row.expired&&row.stage!=='dl_passed')return <span className="licensing-next-note licensing-warning">Learner licence expired · renew before booking a test</span>;
    if(row.stage==='dl_passed')return <span className="licensing-next-note licensing-success"><ShieldCheck size={15}/> Driving test passed</span>;
    return <span className="licensing-next-note">No action needed right now</span>;
  }
  return <div className="licensing-page">
    <PageHeader eyebrow="OPERATIONS" title="Licensing" description="Track each learner’s licence paperwork, issue date and driving test outcome." action={<span className="licensing-readonly-note"><ShieldCheck size={16}/> Staff workflow</span>}/>
    {error&&<p className="flow-error" role="alert">{error}</p>}
    <section className="licensing-overview" aria-label="Licensing overview">
      <article><span>Applications</span><strong>{rows.length}</strong><small>Across active licence courses</small></article>
      <article><span>Needs paperwork</span><strong>{rows.filter(row=>['docs_pending','docs_collected','ll_applied'].includes(row.stage)).length}</strong><small>Documents or LL application</small></article>
      <article><span>Test in progress</span><strong>{rows.filter(row=>row.stage==='dl_test_booked').length}</strong><small>Booked or awaiting outcome</small></article>
      <article><span>Completed</span><strong>{rows.filter(row=>row.stage==='dl_passed').length}</strong><small>Driving test passed</small></article>
    </section>
    <section className="panel licensing-panel"><div className="panel-heading"><div><h2>Learner applications</h2><p>Move each record through the next available licensing step.</p></div><ClipboardList color="#ffad70"/></div>
      {list.isLoading?<div className="loading-row">Loading licensing records…</div>:list.isError?<ErrorCard title="Licensing records unavailable" message={getApiError(list.error).message} onRetry={()=>void list.refetch()}/>:rows.length===0?<div className="licensing-empty"><ClipboardCheck/><strong>No licence applications yet</strong><span>Applications appear here after a learner joins a course that includes licensing.</span></div>:<div className="licensing-app-list">{rows.map(row=><article className="licensing-app-card" key={row.id}>
        <header className="licensing-app-heading"><div><span className="licensing-eyebrow">APPLICATION #{row.id} · ENROLLMENT #{row.enrollment_id}</span><h3>{row.learner_name}</h3><p>{row.course_name}</p></div><StatusBadge status={row.expired?'expired':row.stage} label={row.expired?'LL expired':stageNames[row.stage]??row.stage.replaceAll('_',' ')}/></header>
        <div className="licensing-facts"><div><UserRound/><span>Learner ID<strong>#{row.learner_id}</strong></span></div><div><FileCheck2/><span>Learner licence<strong>{row.ll_number??'Not issued'}</strong></span></div><div><CalendarClock/><span>Issued<strong>{row.ll_issued_on?localDate(row.ll_issued_on):'—'}</strong></span></div><div><ShieldCheck/><span>Test window<strong>{row.eligible_from?`${localDate(row.eligible_from)} – ${row.expires_on?localDate(row.expires_on):'—'}`:'Starts 30 days after LL issue'}</strong></span></div></div>
        <div className="licensing-app-footer"><div className="licensing-history"><strong>Driving test history</strong>{row.attempts.length?<ol>{row.attempts.map(attempt=><li key={attempt.id}><span>Attempt {attempt.attempt_no}</span><time>{localDate(attempt.test_date)}</time><StatusBadge status={attempt.result}/></li>)}</ol>:<p>No driving tests booked yet.</p>}</div><div className="licensing-next"><span className="licensing-eyebrow">NEXT STEP</span>{nextAction(row)}</div></div>
      </article>)}</div>}
    </section>
    {target&&<FormDialog open onOpenChange={open=>{if(!open)setTarget(null)}} title={target.kind==='issue'?'Record learner licence':target.kind==='test'?'Schedule driving test':'Record driving test result'} description={`${target.row.learner_name} · ${target.row.course_name}`} submitLabel={target.kind==='issue'?'Save licence':target.kind==='test'?'Schedule test':'Save result'} submitting={action.isPending} onSubmit={submit}>
      {target.kind==='issue'?<div className="form-grid"><label className="form-field full">Learner licence number<input className="form-control" name="number" maxLength={30} required/></label><label className="form-field full">Issue date<input className="form-control" name="issuedOn" type="date" max={new Date().toLocaleDateString('en-CA',{timeZone:'Asia/Kolkata'})} required/></label></div>:target.kind==='test'?<div className="form-grid"><label className="form-field full">Test date and time<input className="form-control" name="startsAt" type="datetime-local" min={target.row.eligible_from?`${target.row.eligible_from.slice(0,10)}T00:00`:new Date().toISOString().slice(0,16)} max={target.row.expires_on?`${target.row.expires_on.slice(0,10)}T23:59`:undefined} required/></label><p className="field-hint full">The system checks licence eligibility and instructor and vehicle availability before booking.</p></div>:<div className="form-grid"><label className="form-field full">Driving test outcome<select className="form-control" name="result" defaultValue="passed"><option value="passed">Passed</option><option value="failed">Needs another attempt</option></select></label><p className="field-hint full">Only record an outcome after the booked test has taken place.</p></div>}
    </FormDialog>}
  </div>;
}
