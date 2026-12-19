import { ArrowRight, CalendarDays, CarFront, Clock3, Gauge, Sparkles } from 'lucide-react'
import { InstructorPanel } from './InstructorPanel'
import { AssistantWidget } from './AssistantWidget'
import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useAuth } from "../../shared/auth/auth-context"
import "./learner-training.css"

type Lesson = { id:number; enrollment_id:number | null; starts_at:string; version:number; learner_id:number; instructor_id:number; vehicle_id:number; status:string; needs_attention:boolean }
type Slot = { starts_at:string; instructor_ids:number[]; vehicle_ids:number[] }
type Progress = { skill_id:number; name:string; rating:number; trend:number|null; remarks:string|null }
type Balance = { remaining:number; booked:number; consumed:number }
type EnrollmentOption = { id:number; learner:string; course:string }
const zone = "Asia/Kolkata"
const today = () => new Date().toLocaleDateString("sv-SE", { timeZone: zone })
const time = (iso:string) => new Date(iso).toLocaleString("en-IN", { timeZone:zone, dateStyle:"medium",timeStyle:"short" })

export function ProgressTab({learnerId}:{learnerId:number}) {
  const {api} = useAuth()
  const q = useQuery({ queryKey:["progress",learnerId], queryFn:()=>api<Progress[]>("/learners/"+learnerId+"/progress") })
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
// Phone browsers on a local network may not expose randomUUID.
function bookingKey() {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), byte =>
    byte.toString(16).padStart(2, "0")
  ).join("")
}

export function Training() {
  const { user, logout, api } = useAuth()
  const cache = useQueryClient()
  const instructor = user?.role === "instructor"
  const learner = user?.role === "learner"
  const [day,setDay] = useState(today)
  const [picked,setEid] = useState("")
  const options = useQuery({
    queryKey:["booking-options",user?.id],
    enabled:!!user && !instructor,
    staleTime:0,
    queryFn:()=>api<EnrollmentOption[]>("/scheduling/enrollments"),
  })
  const eid = picked || (learner && options.data?.length === 1 ? String(options.data[0].id) : "")
  const [moving,setMoving] = useState<Lesson|null>(null)
  const [selected,setSelected] = useState("")
  const [key,setKey] = useState(bookingKey)
  const lessons = useQuery({queryKey:[instructor?"my-day":"lessons",learner?"mine":day],
    queryFn:()=>api<Lesson[]>(instructor?"/instructors/me/today":learner?"/lessons":"/lessons?date="+day)})
  const slots = useQuery({queryKey:["availability",eid,day],enabled:!!eid,
    queryFn:()=>api<Slot[]>("/availability?enrollment_id="+eid+"&date="+day)})
  const balance = useQuery({queryKey:["balance",Number(eid)],enabled:!!eid,
    queryFn:()=>api<Balance>("/enrollments/"+eid+"/lesson-balance")})
  const chosen = slots.data?.find(s=>s.starts_at===selected)
  const skills = useQuery({queryKey:["skills"],enabled:instructor,queryFn:()=>api<{id:number;name:string;vehicle_type:string}[]>("/skills")})
  const action = useMutation({
    mutationFn:({path,body,method="POST"}:{path:string;body?:unknown;method?:string})=>
      api(path,{method,body:JSON.stringify(body),headers:path==="/lessons"?{"Idempotency-Key":key}:{}}),
    onSuccess:async()=>{
      setMoving(null);setSelected("");setKey(bookingKey())
      await Promise.all(["lessons","availability","balance","learner","my-day","progress"].map(k=>cache.invalidateQueries({queryKey:[k]})))
    }
  })
  const next = lessons.data?.find(l=>l.status==="scheduled" && Date.parse(l.starts_at)>Date.now())
  return <main className={"fg-training" + (learner ? " learner-training" : "")}>
    <header className="training-page-header"><div><span className="learner-kicker">{learner ? "YOUR FIRST GEAR SPACE" : instructor ? "TODAY'S RUNS" : "SCHOOL OPERATIONS"}</span><h1>{instructor?"My day":learner?"My training":"Lesson schedule"}</h1></div><button onClick={logout}>Sign out</button></header>
    <p className="training-user-line">{user?.full_name} <span>·</span> {learner ? "Your journey, your pace." : "India time"}</p>
    {!learner && !instructor && <InstructorPanel day={day}/>}
    {learner && <>
      <section className="learner-hero-card"><div className="learner-hero-copy"><span className="learner-kicker"><i /> READY FOR THE ROAD AHEAD</span><h2>{next ? "Your next drive is on the calendar." : "Your next chapter starts here."}</h2><p>{next ? "Next lesson · " + time(next.starts_at) : "Pick a time that works for you and book your next lesson."}</p><a className="learner-hero-cta" href="#book-lesson">Plan your next lesson <ArrowRight size={17} /></a></div><div className="learner-hero-visual" aria-hidden="true"><span className="learner-hero-orbit" /><span className="learner-hero-platform" /><CarFront /></div><div className="learner-hero-glint" aria-hidden="true" /></section>
      <section className="learner-stats" aria-label="Lesson summary"><article><span className="learner-stat-icon"><CalendarDays /></span><div><small>LESSONS LEFT</small><strong>{balance.data ? balance.data.remaining : "—"}</strong></div></article><article><span className="learner-stat-icon"><Clock3 /></span><div><small>UP NEXT</small><strong className="learner-stat-small">{next ? new Date(next.starts_at).toLocaleDateString("en-IN", {timeZone:zone,day:"numeric",month:"short"}) : "Your next one"}</strong></div></article><article><span className="learner-stat-icon"><Gauge /></span><div><small>LESSONS COMPLETED</small><strong>{balance.data ? balance.data.consumed : "—"}</strong></div></article></section>
    </>}
    {!instructor && <section className={learner ? "learner-panel learner-booking-panel" : undefined} id={learner ? "book-lesson" : undefined}>
      {learner ? <div className="learner-panel-heading"><div><span className="learner-kicker">FIND YOUR NEXT SLOT</span><h2>{moving?"Move lesson #"+moving.id:"Make it a lesson day."}</h2><p className="learner-muted">Choose a date, then pick from times, instructors, and vehicles available for your course.</p></div><span className="learner-heading-icon"><CalendarDays /></span></div> : <h2>{moving?"Move lesson #"+moving.id:"Book a lesson"}</h2>}
      <div className="actions">
      <label>Date<input type="date" required value={day} onChange={e=>{setDay(e.target.value);setSelected("")}}/></label>
      <label>{learner?"Course":"Learner and course"}
        <select disabled={!!moving || !options.data?.length} value={eid} onChange={e=>{
          setEid(e.target.value); setSelected(""); setKey(bookingKey())
        }}>
          <option value="">{options.isPending?"Loading courses…":options.data?.length?"Select enrollment":"No active enrollments"}</option>
          {options.data?.map(o=><option key={o.id} value={o.id}>
            {learner?"":o.learner+" · "}{o.course} #{o.id}
          </option>)}
        </select>
      </label>
      {moving && <button onClick={()=>setMoving(null)}>Stop moving</button>}</div>
      {balance.data && <p className={learner ? "learner-balance-line" : undefined}>{balance.data.remaining} lessons left <span>·</span> {balance.data.booked} booked <span>·</span> {balance.data.consumed} completed</p>}
      {eid && <form onChange={()=>setKey(bookingKey())} onSubmit={e=>{
        e.preventDefault()
        if (!chosen) return
        const data = new FormData(e.currentTarget)
        const body = {starts_at:selected,instructor_id:Number(data.get("teacher")),vehicle_id:Number(data.get("car"))}
        if (moving) action.mutate({path:"/lessons/"+moving.id+"/reschedule",body:{...body,version:moving.version},method:"PATCH"})
        else if (balance.data && (balance.data.remaining || confirm("This lesson may incur an extra charge. Continue?")))
          action.mutate({path:"/lessons",body:{...body,enrollment_id:Number(eid)}})
      }}>
        <label>Available time<select required value={selected} onChange={e=>setSelected(e.target.value)}>
          <option value="">{slots.isFetching?"Checking…":slots.data?.length?"Pick a time":"No slots"}</option>
          {slots.data?.map(s=><option key={s.starts_at} value={s.starts_at}>{time(s.starts_at)}</option>)}
        </select></label>
        {chosen && <>
          <label>Instructor<select name="teacher">{chosen.instructor_ids.map(i=><option key={i} value={i}>Instructor {i}</option>)}</select></label>
          <label>Vehicle<select name="car">{chosen.vehicle_ids.map(i=><option key={i} value={i}>Vehicle {i}</option>)}</select></label>
          <button disabled={action.isPending||!balance.data}>{moving?"Confirm move":"Book lesson"}</button></>}
      </form>}
    </section>}
    {[options.error,lessons.error,slots.error,balance.error,skills.error,action.error].filter(Boolean).map((e,i)=><p key={i} role="alert">{e?.message}</p>)}
    {action.isSuccess && <p role="status">Changes saved</p>}
    {learner && <section className="learner-panel learner-lessons-panel"><div className="learner-panel-heading"><div><span className="learner-kicker">YOUR MILESTONES</span><h2>Lessons on your journey.</h2></div><span className="learner-heading-icon"><CarFront /></span></div>{lessons.isPending && <p className="learner-muted">Loading your lessons…</p>}{!lessons.isPending && !lessons.data?.length && <div className="learner-empty"><CalendarDays /><p>No lessons scheduled yet. Choose a date above and your first drive will show up here.</p></div>}</section>}
    {!learner && (lessons.isPending?"Loading…":lessons.data?.length===0?"No lessons scheduled":null)}
    {lessons.data?.map(l=>{
      const path="/lessons/"+l.id
      const left=Date.parse(l.starts_at)-Date.now()
      return <article className={learner ? "learner-lesson-card" : undefined} key={l.id}>{learner ? <><div className="learner-lesson-date"><span className="learner-date-icon"><CalendarDays /></span><div><time>{time(l.starts_at)}</time><p>Instructor {l.instructor_id} <span>·</span> Vehicle {l.vehicle_id}</p></div></div><span className={"learner-status learner-status-" + l.status.replaceAll("_", "-")}>{l.status.replaceAll("_", " ")}</span></> : <><time>{time(l.starts_at)}</time> · {l.status}<p>Learner {l.learner_id} · Instructor {l.instructor_id} · Vehicle {l.vehicle_id} · {l.enrollment_id ? "Enrollment " + l.enrollment_id : "Trial"}</p></>}
        {l.needs_attention && <strong role="alert">Lesson #{l.id} needs a substitute</strong>}
        {l.status==="scheduled" && (instructor || l.enrollment_id != null) && (instructor?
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
            <button disabled={action.isPending||left<10800000} onClick={()=>{setMoving(l);setEid(String(l.enrollment_id));setSelected("");window.scrollTo(0,0)}}>Move</button>
            <button disabled={action.isPending} onClick={()=>{if(confirm(Date.parse(l.starts_at)-Date.now()<10800000?"This cancellation counts as a used lesson. Continue?":"Cancel this lesson?"))action.mutate({path:path+"/cancel",body:{}})}}>Cancel</button>
          </div>)}
      </article>
    })}
    {learner && user?.learner_id && <ProgressTab learnerId={user.learner_id}/>}
  <AssistantWidget /></main>
}
