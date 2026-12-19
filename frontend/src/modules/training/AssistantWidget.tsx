import { useEffect, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Bot, Send, Sparkles, X } from 'lucide-react';
import { useAuth } from '../../shared/auth/auth-context';
import './assistant.css';

type Reply = {answer: string; source: string; mode: string; suggestions: string[]};
type Entry = {question: string; reply?: Reply; error?: string};
type Status = {ai_enabled: boolean; suggestions: string[]};

export function AssistantWidget() {
  const {user} = useAuth();
  return user ? <Assistant key={user.id}/> : null;
}

function Assistant() {
  const {user, api} = useAuth();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [text, setText] = useState('');
  const [entries, setEntries] = useState<Entry[]>([]);
  const launcher = useRef<HTMLButtonElement>(null);
  const transcript = useRef<HTMLDivElement>(null);
  const status = useQuery({queryKey:['assistant-status',user?.id], enabled:open,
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
        <small>{status.data?.ai_enabled?'Groq enabled':status.data?'Local rules':'Connecting…'} · {user?.role}</small></div>
        <button aria-label="Close assistant" onClick={close}><X size={20}/></button></header>
      <div className="gear-log" ref={transcript} role="log">
        <p>Hi {user?.full_name.split(' ')[0]}. Ask about your schedule or pick a question below.</p>
        {entries.map(({question,reply,error},i)=><div key={i}>
          <p className="gear-question">{question}</p>
          {reply && <p>{reply.answer}<small>{reply.source} · {reply.mode}</small></p>}
          {error && <p role="alert">{error}</p>}
        </div>)}
        {busy && <small>Checking FirstGear…</small>}
      </div>
      <div className="gear-topics">{status.data?.suggestions.map(q=>
        <button disabled={busy} key={q} onClick={()=>void ask(q)}>{q}</button>)}</div>
      {status.isError && <button onClick={()=>void status.refetch()}>Retry connection</button>}
      <form onSubmit={e=>{e.preventDefault();void ask(text);}}>
        <input autoFocus required maxLength={500} aria-label="Ask a question" placeholder="Ask a question…" value={text} onChange={e=>setText(e.target.value)}/>
        <button aria-label="Send question" disabled={busy||!text.trim()}><Send size={17}/></button>
      </form>
      <footer>Groq may process questions. Leave out personal details.</footer>
    </section>}
    <button ref={launcher} className="gear-launch" aria-label="FirstGear assistant" aria-expanded={open}
      aria-controls={open?'gear-chat':undefined} onClick={()=>setOpen(!open)}><Bot size={28}/></button>
  </aside>;
}
