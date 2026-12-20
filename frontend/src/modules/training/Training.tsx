import { AccountMenu } from '@/shared/auth/account-menu'
import { ArrowRight, CalendarDays, CarFront, ChevronDown, ChevronLeft, ChevronRight, Clock3, CreditCard, Gauge, ReceiptText, ShieldCheck, Sparkles, UserRound, X } from 'lucide-react'
import { FirstGearBrand } from '../../shared/components/firstgear-brand'
import { InstructorPanel } from './InstructorPanel'
import { InstructorTabs } from './InstructorTabs'
import { useEffect, useId, useRef, useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useAuth } from "../../shared/auth/auth-context"
import './learner-training.css'

type Lesson = { lesson_type?:string; id:number; enrollment_id:number | null; starts_at:string; version:number; learner_id:number; instructor_id:number; vehicle_id:number; status:string; needs_attention:boolean }
type Slot = { starts_at:string; instructor_ids:number[]; vehicle_ids:number[] }
type Progress = { skill_id:number; name:string; rating:number; trend:number|null; remarks:string|null }
type Balance = { remaining:number; booked:number; consumed:number }
type EnrollmentOption = { id:number; learner:string; course:string }
type LearnerPayment = { id:number; amount:string; method:string; reference_no:string|null; paid_at:string }
type LearnerInvoice = { id:number; invoice_no:string; issue_date:string; total_amount:string; amount_paid:string; balance_due:string; status:string; payments:LearnerPayment[] }
type LearnerLicence = { id:number; learner_id:number; stage:string; ll_number:string|null; ll_issued_on:string|null; eligible_from:string|null; expires_on:string|null; expired:boolean; expiry_warning:boolean; attempts:{id:number;attempt_no:number;test_date:string;result:string}[] }
const zone = "Asia/Kolkata"
const today = () => new Date().toLocaleDateString("sv-SE", { timeZone: zone })
const time = (iso:string) => new Date(iso).toLocaleString("en-IN", { timeZone:zone, dateStyle:"medium",timeStyle:"short" })
const licenceStageNames:Record<string,string>={docs_pending:'Documents pending',docs_collected:'Documents collected',ll_applied:'Learner licence application filed',ll_issued:'Learner licence issued',dl_test_booked:'Driving test booked',dl_passed:'Driving licence passed',dl_failed:'Driving test needs retry'}

function dateOnly(value:string) {
  const [year,month,day] = value.split("-").map(Number)
  return new Date(year,month-1,day)
}
function dateKey(value:Date) {
  return [value.getFullYear(),String(value.getMonth()+1).padStart(2,"0"),String(value.getDate()).padStart(2,"0")].join("-")
}

function LearnerDatePicker({value,disabled,onChange}:{value:string;disabled?:boolean;onChange:(value:string)=>void}) {
  const id = useId()
  const root = useRef<HTMLDivElement>(null)
  const selectedRef = useRef<HTMLButtonElement>(null)
  const [open,setOpen] = useState(false)
  const [month,setMonth] = useState(()=>{const date=dateOnly(value);return new Date(date.getFullYear(),date.getMonth(),1)})
  useEffect(()=>{const date=dateOnly(value);setMonth(new Date(date.getFullYear(),date.getMonth(),1))},[value])
  useEffect(()=>{
    if (!open) return
    const closeOutside=(event:PointerEvent)=>{if(!root.current?.contains(event.target as Node))setOpen(false)}
    const closeEscape=(event:KeyboardEvent)=>{if(event.key==="Escape")setOpen(false)}
    document.addEventListener("pointerdown",closeOutside)
    document.addEventListener("keydown",closeEscape)
    requestAnimationFrame(()=>selectedRef.current?.focus())
    return()=>{document.removeEventListener("pointerdown",closeOutside);document.removeEventListener("keydown",closeEscape)}
  },[open])
  const firstDay = new Date(month.getFullYear(),month.getMonth(),1).getDay()
  const daysInMonth = new Date(month.getFullYear(),month.getMonth()+1,0).getDate()
  const cellCount = Math.ceil((firstDay+daysInMonth)/7)*7
  const todayKey = today()
  const currentMonth = dateOnly(todayKey)
  const canGoBack = month.getFullYear()>currentMonth.getFullYear() || (month.getFullYear()===currentMonth.getFullYear() && month.getMonth()>currentMonth.getMonth())
  const monthName = new Intl.DateTimeFormat("en-IN",{month:"long",year:"numeric"}).format(month)
  const formattedDate = new Intl.DateTimeFormat("en-IN",{day:"numeric",month:"long",year:"numeric"}).format(dateOnly(value))
  return <div className="learner-date-field" ref={root}>
    <span id={id+"-label"} className="learner-date-label">Date</span>
    <button id={id} type="button" className="learner-date-trigger" aria-labelledby={id+"-label"} aria-haspopup="dialog" aria-expanded={open} disabled={disabled} onClick={()=>setOpen(v=>!v)}>
      <span><CalendarDays aria-hidden="true"/>{formattedDate}</span><ChevronDown aria-hidden="true"/>
    </button>
    {open && <div className="learner-date-popover" role="dialog" aria-label="Choose lesson date" onKeyDown={event=>{if(event.key==="Escape")setOpen(false)}}>
      <div className="learner-calendar-heading"><button type="button" aria-label="Previous month" disabled={!canGoBack} onClick={()=>setMonth(date=>new Date(date.getFullYear(),date.getMonth()-1,1))}><ChevronLeft/></button><strong>{monthName}</strong><button type="button" aria-label="Next month" onClick={()=>setMonth(date=>new Date(date.getFullYear(),date.getMonth()+1,1))}><ChevronRight/></button></div>
      <div className="learner-calendar-grid learner-calendar-weekdays" aria-hidden="true">{"Sun Mon Tue Wed Thu Fri Sat".split(" ").map(day=><span key={day}>{day}</span>)}</div>
      <div className="learner-calendar-grid">{Array.from({length:cellCount},(_,index)=>{
        const day=index-firstDay+1
        const cellDate=new Date(month.getFullYear(),month.getMonth(),day)
        const key=dateKey(cellDate)
        const inMonth=cellDate.getMonth()===month.getMonth()
        const isSelected=key===value
        const isToday=key===todayKey
        const focusKey=value>=todayKey?value:todayKey
        return <button key={key} ref={key===focusKey?selectedRef:undefined} type="button" className={`learner-calendar-day${!inMonth?" is-outside":""}${isToday?" is-today":""}`} aria-current={isToday?"date":undefined} aria-pressed={isSelected} aria-label={new Intl.DateTimeFormat("en-IN",{dateStyle:"full"}).format(cellDate)} disabled={key<todayKey} onClick={()=>{onChange(key);setOpen(false)}}>{cellDate.getDate()}</button>
      })}</div>
      <button className="learner-calendar-today" type="button" onClick={()=>{onChange(todayKey);setOpen(false)}}>Today</button>
    </div>}
  </div>
}

export function ProgressTab({learnerId,preview=false}:{learnerId:number;preview?:boolean}) {
  const {api} = useAuth()
  const q = useQuery({ queryKey:["progress",learnerId], queryFn:()=>preview ? Promise.resolve<Progress[]>([
    {skill_id:1,name:"Vehicle control",rating:4,trend:1,remarks:"Smooth starts and stops."},
    {skill_id:2,name:"Road awareness",rating:3,trend:1,remarks:"Getting more confident at junctions."},
    {skill_id:3,name:"Manoeuvres",rating:3,trend:null,remarks:null},
    {skill_id:4,name:"Safety checks",rating:5,trend:1,remarks:"A strong pre-drive routine."},
  ]) : api<Progress[]>("/learners/"+learnerId+"/progress") })
  return <section className="learner-panel learner-progress-panel"><div className="learner-panel-heading"><div><span className="learner-kicker">YOUR SKILLS, LEVELING UP</span><h2>Progress that feels good.</h2></div><span className="learner-heading-icon"><Gauge /></span></div>
    {q.error?.message && <p role="alert">{q.error.message}</p>}
    {q.isPending && <p className="learner-muted">Loading your progress…</p>}
    {!q.isPending && !q.error && !q.data?.length && <div className="learner-empty"><Sparkles /><p>Your first lesson will kick things off. Skill ratings show up here after your instructor adds feedback.</p></div>}
    <div className="learner-skill-grid">{q.data?.map(p=><article className="learner-skill-card" key={p.skill_id}><div className="learner-skill-title"><strong>{p.name}</strong><span>{p.rating}<small> / 5</small></span></div><div className="learner-skill-track" role="progressbar" aria-label={p.name + " skill rating"} aria-valuenow={p.rating} aria-valuemin={0} aria-valuemax={5}><span style={{width:(p.rating*20) + "%"}} /></div><div className="learner-skill-note">{p.remarks || (p.trend !== null ? "Recent change " + (p.trend > 0 ? "+" : "") + p.trend : "Keep showing up. You are building the habit.")}</div></article>)}</div>
  </section>
}

export function LessonsTab({learnerId}:{learnerId:number}) {
  const {api} = useAuth()
  const q = useQuery({queryKey:["lessons",learnerId],queryFn:()=>api<Lesson[]>("/lessons?learner_id="+learnerId)})
  return <section><h2>Lesson history</h2>{q.error?.message || (q.isPending ? "Loading…" : !q.data?.length && "No lessons")}
    {q.data?.map(l=><p key={l.id}>{time(l.starts_at)} · {l.status}</p>)}</section>
}

function LearnerAccounts({learnerId,api}:{learnerId:number;api:<T,>(path:string,init?:RequestInit)=>Promise<T>}) {
  const invoices=useQuery({queryKey:["learner-fees",learnerId],queryFn:async()=>{
    const first=await api<{items:LearnerInvoice[];total:number}>("/invoices?limit=100&offset=0")
    const pages=await Promise.all(Array.from({length:Math.max(0,Math.ceil(first.total/100)-1)},(_,index)=>api<{items:LearnerInvoice[];total:number}>(`/invoices?limit=100&offset=${(index+1)*100}`)))
    return {total:first.total,items:[...first.items,...pages.flatMap(page=>page.items)]}
  }})
  const rows=invoices.data?.items??[]
  const activeInvoices=rows.filter(invoice=>invoice.status!=="void")
  const paid=activeInvoices.reduce((sum,invoice)=>sum+Number(invoice.amount_paid),0)
  const due=activeInvoices.reduce((sum,invoice)=>sum+Number(invoice.balance_due),0)
  const money=(value:string|number)=>new Intl.NumberFormat("en-IN",{style:"currency",currency:"INR",maximumFractionDigits:2}).format(Number(value)||0)
  return <section className="learner-panel learner-accounts-panel" aria-labelledby="learner-accounts-title">
    <div className="learner-panel-heading"><div><span className="learner-kicker">YOUR FEES, IN ONE PLACE</span><h2 id="learner-accounts-title">Accounts &amp; payments.</h2><p className="learner-muted">Review invoices, amounts paid and every payment recorded by your school.</p></div><span className="learner-heading-icon"><ReceiptText/></span></div>
    {invoices.isPending?<p className="learner-muted">Loading fee history…</p>:invoices.isError?<div className="learner-fees-error"><p role="alert">Fee history could not be loaded. Please try again.</p><button type="button" onClick={()=>void invoices.refetch()}>Try again</button></div>:<>
      <div className="learner-fee-summary"><article><span><CreditCard/> Paid on valid invoices</span><strong>{money(paid)}</strong></article><article><span><ReceiptText/> Balance due</span><strong>{money(due)}</strong></article><article><span>Invoices</span><strong>{invoices.data?.total??rows.length}</strong></article></div>
      {rows.length===0?<div className="learner-empty learner-fees-empty"><ReceiptText/><p>No invoices have been issued to your account yet.</p></div>:<div className="learner-invoice-list">{rows.map(invoice=><article className="learner-invoice-card" key={invoice.id}>
        <header><div><span className="learner-kicker">INVOICE {invoice.invoice_no}</span><strong>Issued {new Intl.DateTimeFormat("en-IN",{dateStyle:"medium",timeZone:zone}).format(new Date(`${invoice.issue_date}T12:00:00+05:30`))}</strong></div><span className={`learner-invoice-status ${invoice.status}`}>{invoice.status.replaceAll("_"," ")}</span></header>
        <div className="learner-invoice-totals"><span>Total<strong>{money(invoice.total_amount)}</strong></span><span>Paid<strong>{money(invoice.amount_paid)}</strong></span><span>Due<strong>{money(invoice.status==="void"?0:invoice.balance_due)}</strong></span></div>
        {invoice.payments.length>0&&<div className="learner-payment-history"><h3>Payment history</h3>{invoice.payments.slice().sort((a,b)=>Date.parse(b.paid_at)-Date.parse(a.paid_at)).map(payment=><div className="learner-payment-row" key={payment.id}><span className="learner-payment-mark"><CreditCard/></span><div><strong>{money(payment.amount)}</strong><small>{time(payment.paid_at)} · {payment.method.toUpperCase()}{payment.reference_no?` · Ref ${payment.reference_no}`:""}</small></div><span className="learner-payment-confirmed">Recorded</span></div>)}</div>}
        {invoice.payments.length===0&&<p className="learner-no-payments">No payments recorded for this invoice yet.</p>}
      </article>)}</div>}
    </>}
  </section>
}

function LearnerLicensing({api,learnerId}:{api:<T,>(path:string,init?:RequestInit)=>Promise<T>;learnerId?:number}) {
  const applications=useQuery({queryKey:['learner-licences',learnerId],queryFn:()=>api<LearnerLicence[]>('/licences')})
  const linked=applications.data?.filter(application=>learnerId===undefined||application.learner_id===learnerId)
  const latest=linked && linked[linked.length-1]
  const date=(value:string)=>new Intl.DateTimeFormat('en-IN',{dateStyle:'medium',timeZone:zone}).format(new Date(`${value.slice(0,10)}T12:00:00+05:30`))
  const stage=(value:string)=>licenceStageNames[value]??value.replaceAll('_',' ')
  return <section className="learner-panel learner-accounts-panel" aria-labelledby="learner-licence-title">
    <div className="learner-panel-heading"><div><span className="learner-kicker">LICENSING JOURNEY</span><h2 id="learner-licence-title">Your licence progress.</h2><p className="learner-muted">See the latest licensing stage and driving test updates recorded by your school.</p></div><span className="learner-heading-icon"><ShieldCheck/></span></div>
    {applications.isPending?<p className="learner-muted">Loading licence details…</p>:applications.isError?<div className="learner-fees-error"><p role="alert">Licence details could not be loaded.</p><button type="button" onClick={()=>void applications.refetch()}>Try again</button></div>:!latest?<div className="learner-empty"><ShieldCheck/><p>No licence application is linked to your active training yet. Contact the school office if you expect to see one here.</p></div>:<>
      <div className="learner-fee-summary"><article><span><ShieldCheck/> Current stage</span><strong>{stage(latest.stage)}</strong></article>{latest.ll_number&&<article><span>Learner licence number</span><strong>{latest.ll_number}</strong></article>}{latest.expires_on&&<article><span>{latest.expired?'Learner licence expired':latest.expiry_warning?'Renewal attention':'Learner licence valid until'}</span><strong>{date(latest.expires_on)}</strong></article>}{latest.eligible_from&&<article><span>Driving test eligibility</span><strong>From {date(latest.eligible_from)}</strong></article>}</div>
      {latest.expired&&<p className="learner-licence-alert" role="status">This learner licence has expired. Please contact the school office about the next step.</p>}{!latest.expired&&latest.expiry_warning&&<p className="learner-licence-alert" role="status">This learner licence expires soon. Please contact the school office.</p>}
      {latest.attempts.length>0&&<div className="learner-payment-history"><h3>Driving test attempts</h3>{latest.attempts.map(attempt=><div className="learner-payment-row" key={attempt.id}><span className="learner-payment-mark"><CalendarDays/></span><div><strong>Attempt {attempt.attempt_no}</strong><small>{date(attempt.test_date)}</small></div><span className={`learner-invoice-status ${attempt.result}`}>{attempt.result.replaceAll('_',' ')}</span></div>)}</div>}
    </>}
  </section>
}

export function LicensingTab({learnerId}:{learnerId:number}) {
  const {api}=useAuth()
  return <LearnerLicensing api={api} learnerId={learnerId}/>
}
// Phone browsers on a local network may not expose randomUUID.
function bookingKey() {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), byte =>
    byte.toString(16).padStart(2, "0")
  ).join("")
}

export function Training({previewLearner=false}:{previewLearner?:boolean}={}) {
  const { user, api } = useAuth()
  const cache = useQueryClient()
  const currentUser = previewLearner ? {id:0,full_name:"Demo Learner",role:"learner" as const,learner_id:1,instructor_id:null} : user
  const instructor = currentUser?.role === "instructor"
  const learner = previewLearner || currentUser?.role === "learner"
  const [day,setDay] = useState(today)
  const [picked,setEid] = useState("")
  const options = useQuery({
    queryKey:["booking-options",currentUser?.id],
    enabled:(!!currentUser || previewLearner) && !instructor,
    staleTime:0,
    queryFn:()=>previewLearner ? Promise.resolve<EnrollmentOption[]>([{id:901,learner:"Demo Learner",course:"Car Learner"}]) : api<EnrollmentOption[]>("/scheduling/enrollments"),
  })
  const eid = picked || (learner && options.data?.length === 1 ? String(options.data[0].id) : "")
  const [moving,setMoving] = useState<Lesson|null>(null)
  const [cancelLesson,setCancelLesson] = useState<Lesson|null>(null)
  const [selected,setSelected] = useState("")
  const [key,setKey] = useState(bookingKey)
  const lessons = useQuery({queryKey:[instructor?"my-day":"lessons",learner?"mine":day],
    queryFn:()=>previewLearner ? Promise.resolve<Lesson[]>([
      {id:901,enrollment_id:901,starts_at:new Date(Date.now()+86400000).toISOString(),version:1,learner_id:1,instructor_id:3,vehicle_id:2,status:"scheduled",needs_attention:false},
      {id:902,enrollment_id:901,starts_at:new Date(Date.now()+4*86400000).toISOString(),version:1,learner_id:1,instructor_id:3,vehicle_id:2,status:"scheduled",needs_attention:false},
      {id:899,enrollment_id:901,starts_at:new Date(Date.now()-3*86400000).toISOString(),version:1,learner_id:1,instructor_id:3,vehicle_id:2,status:"completed",needs_attention:false},
    ]) : api<Lesson[]>(instructor?"/instructors/me/today":learner?"/lessons":"/lessons?date="+day)})
  const slots = useQuery({queryKey:["availability",eid,day],enabled:!!eid,
    queryFn:()=>previewLearner ? Promise.resolve<Slot[]>([]) : api<Slot[]>("/availability?enrollment_id="+eid+"&date="+day)})
  const balance = useQuery({queryKey:["balance",Number(eid)],enabled:!!eid,
    queryFn:()=>previewLearner ? Promise.resolve<Balance>({remaining:6,booked:2,consumed:4}) : api<Balance>("/enrollments/"+eid+"/lesson-balance")})
  const chosen = slots.data?.find(s=>s.starts_at===selected)
  const skills = useQuery({queryKey:["skills"],enabled:instructor,queryFn:()=>api<{id:number;name:string;vehicle_type:string}[]>("/skills")})
  const action = useMutation({
    mutationFn:({path,body,method="POST"}:{path:string;body?:unknown;method?:string})=>
      api(path,{method,body:JSON.stringify(body),headers:path==="/lessons"?{"Idempotency-Key":key}:{}}),
    onSuccess:async()=>{
      setMoving(null);setCancelLesson(null);setSelected("");setKey(bookingKey())
      await Promise.all(["lessons","availability","balance","learner","my-day","progress","learner-fees"].map(k=>cache.invalidateQueries({queryKey:[k]})))
    }
  })
  const cancelConfirmRef = useRef<HTMLButtonElement>(null)
  useEffect(()=>{
    if(!cancelLesson)return
    const closeOnEscape=(event:KeyboardEvent)=>{if(event.key==="Escape"&&!action.isPending)setCancelLesson(null)}
    document.addEventListener("keydown",closeOnEscape)
    cancelConfirmRef.current?.focus()
    return()=>document.removeEventListener("keydown",closeOnEscape)
  },[cancelLesson,action.isPending])
  const next = lessons.data?.slice().sort((a,b)=>Date.parse(a.starts_at)-Date.parse(b.starts_at)).find(l=>l.status==="scheduled" && Date.parse(l.starts_at)>Date.now())
  const personal = learner || instructor
  const [filter, setFilter] = useState<"all"|"scheduled"|"history">(learner ? "scheduled" : "all")
  const visible = lessons.data?.filter(l => filter==="all" || (l.status==="scheduled") === (filter==="scheduled"))
    .sort((a,b) => {
      if (!learner) return 0
      if (learner && filter === "all" && (a.status === "scheduled") !== (b.status === "scheduled")) return a.status === "scheduled" ? -1 : 1
      return filter === "history" ? Date.parse(b.starts_at)-Date.parse(a.starts_at) : Date.parse(a.starts_at)-Date.parse(b.starts_at)
    })
  const summaryLessons = lessons.data?.filter(l => !eid || l.enrollment_id === Number(eid))
  const counts = lessons.data && [
    ["Scheduled", lessons.data.filter(l=>l.status==="scheduled").length],
    ["Completed", lessons.data.filter(l=>l.status==="completed").length],
    ["Need attention", lessons.data.filter(l=>l.needs_attention && l.status==="scheduled").length]
  ]
  return <div className={"fg-training" + (learner ? " learner-training" : "")}>
    {personal && <div className="training-bar"><FirstGearBrand/>{previewLearner ? <span className="learner-preview-badge">Preview mode · sample data</span> : <AccountMenu/>}</div>}
    {instructor && <InstructorTabs active="day" />}
    <header className="drive-hero">
      <div className="eyebrow"><Gauge size={16}/> {instructor?"Instructor":learner?"Learner":"Training operations"}</div>
      <h1>{instructor?"My day":learner?"My training":"Lesson schedule"}</h1>
      <p>{currentUser?.full_name} · India time</p>
      {personal && <div className="next-drive"><Clock3 size={17}/><span>{instructor?"Next today":"Next lesson"}</span>
        <strong>{lessons.isPending?"Loading…":lessons.isError?"Unavailable":next?time(next.starts_at):"None scheduled"}</strong></div>}
    </header>
    {learner && <>
      <section className="learner-hero-card"><div className="learner-hero-copy"><span className="learner-kicker"><i /> READY FOR THE ROAD AHEAD</span><h2>{next ? "Your next drive is on the calendar." : "Your next chapter starts here."}</h2><p>{next ? "Next lesson · " + time(next.starts_at) : "Pick a time that works for you and book your next lesson."}</p><a className="learner-hero-cta" href="#book-lesson">Plan your next lesson <ArrowRight size={17} /></a></div><div className="learner-hero-visual" aria-hidden="true"><span className="learner-hero-orbit" /><span className="learner-hero-platform" /><CarFront /></div><div className="learner-hero-glint" aria-hidden="true" /></section>
      <section className="learner-stats" aria-label="Lesson summary"><article><span className="learner-stat-icon"><CalendarDays /></span><div><small>LESSONS LEFT</small><strong className={!eid ? "learner-stat-small" : undefined}>{balance.data ? balance.data.remaining : !eid ? "Choose a course" : balance.isError ? "Unavailable" : "Loading…"}</strong></div></article><article><span className="learner-stat-icon"><Clock3 /></span><div><small>BOOKED</small><strong>{balance.data ? balance.data.booked : summaryLessons ? summaryLessons.filter(l=>l.status==="scheduled").length : "—"}</strong></div></article><article><span className="learner-stat-icon"><Gauge /></span><div><small>LESSONS COMPLETED</small><strong>{summaryLessons ? summaryLessons.filter(l=>l.status==="completed").length : "—"}</strong></div></article></section>
      {!previewLearner&&currentUser?.learner_id&&<LearnerAccounts learnerId={currentUser.learner_id} api={api}/>}
      {!previewLearner&&<LearnerLicensing api={api} learnerId={currentUser?.learner_id??undefined}/>}
    </>}
    {!learner && counts && <div className="drive-numbers">{counts.map(([label,value])=>
      <div key={label}><strong>{value}</strong><span>{label}</span></div>)}</div>}
    {!personal && <InstructorPanel day={day}/>}
    {[options.error,lessons.error,slots.error,balance.error,skills.error,action.error].filter(Boolean).map((e,i)=><p key={i} role="alert">{e?.message}</p>)}
    {action.isSuccess && <p role="status">Changes saved</p>}
    {!instructor && <section className={"booking-panel" + (learner ? " learner-panel learner-booking-panel" : "")} id={learner ? "book-lesson" : undefined}>
      {learner ? <div className="learner-panel-heading"><div><span className="learner-kicker">FIND YOUR NEXT SLOT</span><h2>{moving?"Move lesson #"+moving.id:"Make it a lesson day."}</h2><p className="learner-muted">Choose a date and preferred time. We’ll match an available instructor and training vehicle for you.</p></div><span className="learner-heading-icon"><CalendarDays /></span></div> : <h2><CalendarDays size={21}/>{moving?"Move lesson #"+moving.id:"Book a lesson"}</h2>}
      <div className="actions">
      <LearnerDatePicker value={day} disabled={previewLearner} onChange={value=>{setDay(value);setSelected("")}} />
      {(!learner||options.data?.length!==1)&&<label>{learner?"Active enrollment":"Learner and course"}
        <select disabled={previewLearner || !!moving || !options.data?.length} value={eid} onChange={e=>{
          setEid(e.target.value); setSelected(""); setKey(bookingKey())
        }}>
          <option value="">{options.isPending?"Loading enrollments…":options.data?.length?"Select an active enrollment":"No active enrollments"}</option>
          {options.data?.map(o=><option key={o.id} value={o.id}>
            {learner?o.course+" · ":o.learner+" · "+o.course+" · "}Enrollment #{o.id}
          </option>)}
        </select>
      </label>}
      {moving && <button onClick={()=>setMoving(null)}>Stop moving</button>}</div>
      {eid && !previewLearner && <form className={chosen ? "learner-slot-selected" : "learner-slot-pending"} onChange={()=>setKey(bookingKey())} onSubmit={e=>{
        e.preventDefault()
        if (!chosen) return
        const data = new FormData(e.currentTarget)
        const body: {starts_at:string;instructor_id?:number;vehicle_id?:number} = {starts_at:selected}
        if(!learner){body.instructor_id=Number(data.get("teacher"));body.vehicle_id=Number(data.get("car"))}
        if (moving) action.mutate({path:"/lessons/"+moving.id+"/reschedule",body:{...body,version:moving.version},method:"PATCH"})
        else if (balance.data && (balance.data.remaining || confirm("This lesson may incur an extra charge. Continue?")))
          action.mutate({path:"/lessons",body:{...body,enrollment_id:Number(eid)}})
      }}>
        <label>Available time<select required value={selected} onChange={e=>setSelected(e.target.value)}>
          <option value="">{slots.isFetching?"Checking…":slots.data?.length?"Pick a time":"No times on this date"}</option>
          {slots.data?.map(s=><option key={s.starts_at} value={s.starts_at}>{time(s.starts_at)}</option>)}
        </select></label>
        {!slots.isFetching && slots.data?.length===0 && <p className="learner-slot-empty">No open lesson times for this date. Choose another day to check availability.</p>}
        {chosen && <>
          {!learner&&<><label>Instructor<select name="teacher">{chosen.instructor_ids.map(i=><option key={i} value={i}>Instructor {i}</option>)}</select></label>
          <label>Vehicle<select name="car">{chosen.vehicle_ids.map(i=><option key={i} value={i}>Vehicle {i}</option>)}</select></label></>}
          <button disabled={action.isPending||!balance.data}>{moving?"Confirm move":"Book lesson"}</button></>}
      </form>}
    </section>}
    <div className={learner ? "learner-agenda-panel" : undefined}>
    <div className={"agenda-heading" + (learner ? " learner-agenda-heading" : "")}>
      <h2>{instructor?"Today’s lessons":learner?"My lessons":"Daily schedule"}</h2>
      <div role="group" aria-label="Filter lessons">
        {(["all","scheduled","history"] as const).map(f=>
          <button key={f} aria-pressed={filter===f} onClick={()=>setFilter(f)}>{f}</button>)}
      </div>
    </div>
    {lessons.isPending?<p className="agenda-empty">Loading lessons…</p>:visible?.length===0?
      <p className="agenda-empty">{filter==="history"?"No lesson history yet.":filter==="scheduled"?"No scheduled lessons.":"No lessons to show."}</p>:null}
    {visible?.map(l=>{
      const path="/lessons/"+l.id
      const left=Date.parse(l.starts_at)-Date.now()
      return <article className={"drive-lesson" + (learner ? " learner-drive-lesson learner-lesson-card" : "")} key={l.id}>
        <div className="lesson-heading"><time dateTime={l.starts_at}>{time(l.starts_at)}</time>
          <span className={"lesson-state "+l.status}>{l.status.replace(/_/g," ")}</span></div>
        <div className="drive-meta">
          {!learner && <span><UserRound/> Learner {l.learner_id}</span>}
          {!instructor && <span><UserRound/> Instructor {l.instructor_id}</span>}
          <span><CarFront/> Vehicle {l.vehicle_id ?? "unassigned"}</span>
          <span>{l.lesson_type==="test_day"?"Driving test":options.data?.find(o=>o.id===l.enrollment_id)?.course || (l.enrollment_id ? "Driving lesson" : "Trial")}</span>
        </div>
        {l.needs_attention && <strong role="alert">Lesson #{l.id} needs a substitute</strong>}
        {!previewLearner && l.status==="scheduled" && l.lesson_type!=="test_day" && (instructor || l.enrollment_id != null || l.lesson_type==="trial") && (instructor?
          <form onSubmit={e=>{
            e.preventDefault()
            const data=new FormData(e.currentTarget)
            action.mutate({path:path+"/complete",body:{ratings:{[String(data.get("skill"))]:Number(data.get("score"))},remarks:data.get("notes")}})
          }}>
            <label>Skill<select name="skill" required><option value="">Choose</option>{skills.data?.map(s=><option key={s.id} value={s.id}>{s.vehicle_type} · {s.name}</option>)}</select></label>
            <label>Rating<select name="score">{[1,2,3,4,5].map(i=><option key={i}>{i}</option>)}</select></label>
            <label>Feedback<input name="notes" maxLength={1000}/></label>
            <button disabled={action.isPending}>Complete</button>
            <button type="button" disabled={action.isPending} onClick={()=>{if(confirm("Mark learner absent?"))action.mutate({path:path+"/no-show"})}}>No-show</button>
          </form>:left>0 && <div className="actions">
            {l.enrollment_id != null && <button disabled={action.isPending||left<10800000} onClick={()=>{setMoving(l);setEid(String(l.enrollment_id));setSelected("");window.scrollTo(0,0)}}>Move</button>}
            <button disabled={action.isPending} onClick={()=>setCancelLesson(l)}>Cancel</button>
          </div>)}
      </article>
    })}
    </div>
    {cancelLesson&&<div className="dialog-backdrop" role="presentation" onMouseDown={event=>{if(event.target===event.currentTarget&&!action.isPending)setCancelLesson(null)}}><section className="form-dialog lesson-cancel-dialog" role="alertdialog" aria-modal="true" aria-labelledby="cancel-lesson-title" aria-describedby="cancel-lesson-description"><header className="dialog-header"><div><span className="eyebrow">SCHEDULE UPDATE</span><h2 id="cancel-lesson-title">Cancel this lesson?</h2><p>{time(cancelLesson.starts_at)}</p></div><button className="icon-button" aria-label="Close dialog" type="button" disabled={action.isPending} onClick={()=>setCancelLesson(null)}><X/></button></header><div className="dialog-body"><p id="cancel-lesson-description">{cancelLesson.lesson_type==="trial"?"Cancel this trial? The enquiry will return to Contacted so staff can follow up or book another trial.":Date.parse(cancelLesson.starts_at)-Date.now()<10800000?"This lesson starts within three hours. Cancelling now will count it as a used lesson.":"The lesson will be removed from the schedule and its booking credit will be returned according to the cancellation policy."}</p>{Date.parse(cancelLesson.starts_at)-Date.now()<10800000&&<p className="cancel-policy-note"><Clock3 size={16}/> Less than three hours’ notice</p>}</div><footer className="dialog-footer"><button className="secondary-button" type="button" disabled={action.isPending} onClick={()=>setCancelLesson(null)}>Keep lesson</button><button ref={cancelConfirmRef} className="primary-button cancel-confirm-button" type="button" disabled={action.isPending} onClick={()=>action.mutate({path:"/lessons/"+cancelLesson.id+"/cancel",body:{}})}>{action.isPending?"Cancelling…":"Confirm cancellation"}</button></footer></section></div>}
    {learner && currentUser?.learner_id && <ProgressTab learnerId={currentUser.learner_id} preview={previewLearner}/>}
  </div>
}
