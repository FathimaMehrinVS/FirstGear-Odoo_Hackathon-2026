import { useEffect, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Bot, Send, Sparkles, X } from 'lucide-react';
import { useAuth } from '../../shared/auth/auth-context';
import './assistant.css';

type Reply = {answer: string; source: string; mode: string; suggestions: string[]};
type Entry = {question: string; reply?: Reply; error?: string};
type Status = {ai_enabled: boolean; suggestions: string[]};
type AssistantRole = 'owner' | 'staff' | 'instructor' | 'learner';

const copy: Record<AssistantRole, {scope: string; greeting: string; placeholder: string; suggestions: string[]}> = {
  learner: {
    scope: 'Learner helper · your own training',
    greeting: 'I can help with your upcoming classes, lesson progress, package balance, fees, and licence status.',
    placeholder: 'Ask about your classes or progress…',
    suggestions: ['My upcoming classes', 'My classes today', 'Lessons left to book', 'My outstanding fees'],
  },
  instructor: {
    scope: 'Instructor helper · your assigned lessons',
    greeting: 'I can help with your assigned lessons, today’s schedule, and lesson policies.',
    placeholder: 'Ask about your assigned lessons…',
    suggestions: ['My assigned classes today', 'My next lesson', 'Cancellation rules', 'Unread notifications'],
  },
  staff: {
    scope: 'Office helper · school operations',
    greeting: 'I can help with the school schedule, enquiries, lesson alerts, and outstanding dues.',
    placeholder: 'Ask about school operations…',
    suggestions: ['Today’s school schedule', 'Lessons needing attention', 'Enquiries this month', 'School outstanding dues'],
  },
  owner: {
    scope: 'Owner helper · school overview',
    greeting: 'I can help with the school schedule, enquiries, lesson alerts, and outstanding dues.',
    placeholder: 'Ask about your school…',
    suggestions: ['Today’s school schedule', 'Lessons needing attention', 'Trials this week', 'School outstanding dues'],
  },
};

export function AssistantWidget() {
  const {user} = useAuth();
  return user ? <Assistant key={user.id}/> : null;
}

function Assistant() {
  const {user, api} = useAuth();
  const roleCopy = copy[user?.role ?? 'learner'];
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [text, setText] = useState('');
  const [entries, setEntries] = useState<Entry[]>([]);
  const launcher = useRef<HTMLButtonElement>(null);
  const transcript = useRef<HTMLDivElement>(null);
  const status = useQuery({queryKey:['assistant-status',user?.id], enabled:open, retry:false, staleTime:30000,
    queryFn:()=>api<Status>('/assistant/status')});
  useEffect(()=>{
    const log = transcript.current;
    if (log) log.scrollTop = log.scrollHeight;
  }, [entries,open,busy]);
  function close() { setOpen(false); launcher.current?.focus(); }
  async function ask(raw:string) {
    const question = raw.trim();
    if (!question || busy) return;
    setText(''); setBusy(true);
    const previous = entries.slice(-19);
    setEntries([...previous,{question}]);
    try {
      const reply = await api<Reply>('/assistant/chat',{method:'POST',body:JSON.stringify({message:question})});
      setEntries([...previous,{question,reply}]);
    } catch (error) {
      setEntries([...previous,{question,error:error instanceof Error ? error.message : 'Please try again.'}]);
    } finally { setBusy(false); }
  }
  return <aside className="gear-assistant" aria-label="FirstGear assistant" onKeyDown={e=>{if(e.key==='Escape')close();}}>
    {open && <section id="gear-chat" aria-label="Ask FirstGear">
      <header><span><Sparkles size={21}/></span><div><h2>Ask FirstGear</h2>
        <small>{roleCopy.scope} · {status.data?.ai_enabled ? 'AI enabled' : status.data ? 'Rules mode' : status.isError ? 'Offline' : 'Connecting…'}</small></div>
        <button aria-label="Close assistant" onClick={close}><X size={20}/></button></header>
      <div className="gear-log" ref={transcript} role="log">
        <p>Hi {user?.full_name.split(' ')[0] ?? 'there'}. {roleCopy.greeting}</p>
        {entries.map(({question,reply,error},i)=><div key={i}>
          <p className="gear-question">{question}</p>
          {reply && <p>{reply.answer}<small>{reply.source} · {reply.mode}</small></p>}
          {error && <p role="alert">{error}</p>}
        </div>)}
        {busy && <small>Checking FirstGear…</small>}
      </div>
      <div className="gear-topics">{(status.data?.suggestions ?? roleCopy.suggestions).map(q=>
        <button disabled={busy} key={q} onClick={()=>void ask(q)}>{q}</button>)}</div>
      {status.isError && <button className="gear-retry" onClick={()=>void status.refetch()}>Retry assistant connection</button>}
      <form onSubmit={e=>{e.preventDefault();void ask(text);}}>
        <input autoFocus required maxLength={500} aria-label="Ask a question" placeholder={roleCopy.placeholder} value={text} onChange={e=>setText(e.target.value)}/>
        <button aria-label="Send question" disabled={busy||!text.trim()}><Send size={17}/></button>
      </form>
      <footer>Answers use data allowed for your role. Leave out personal details.</footer>
    </section>}
    <button ref={launcher} className="gear-launch" type="button" aria-label={open?'Close FirstGear assistant':'Open FirstGear assistant'} title="Ask FirstGear" aria-expanded={open}
      aria-controls={open?'gear-chat':undefined} onClick={()=>setOpen(!open)}><Bot size={28}/></button>
  </aside>;
}
