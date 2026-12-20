import { useEffect, useRef, useState, type FormEvent } from 'react';
import { createPortal } from 'react-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bell, ChevronDown, KeyRound, LogOut, UserRound, X } from 'lucide-react';
import { useAuth } from './auth-context';
import { apiClient } from '../api/api-client';
import { PasswordInput } from '../components/password-input';

type View = 'profile' | 'password' | 'inbox' | 'issue' | 'reset';
const titles = { profile: 'Account settings', password: 'Change password', inbox: 'Notifications',
  issue: 'Issue recovery code', reset: 'Reset password' };

export function AccountMenu({ sidebar = false }: { sidebar?: boolean }) {
  const { user, logout } = useAuth();
  const [view, setView] = useState<View>();
  const [open, setOpen] = useState(false);
  const menu = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    function close(event: PointerEvent) {
      if (!menu.current?.contains(event.target as Node)) setOpen(false);
    }
    document.addEventListener('pointerdown', close);
    return () => document.removeEventListener('pointerdown', close);
  }, [open]);
  if (!user) return null;
  const initials = user.full_name.split(' ').map(s => s[0]).slice(0, 2).join('');
  function show(next: View) { setOpen(false); setView(next); }
  return <div ref={menu} className="account-anchor" onKeyDown={e => { if (e.key === 'Escape') setOpen(false); }}>
    {sidebar ? <button type="button" className="profile-card" onClick={()=>show('profile')}>
      <span className="avatar">{initials}</span>
      <span className="profile-copy"><strong>{user.full_name}</strong><small>{user.role}</small></span>
    </button> : <>
      <button className="account-trigger" aria-label="Notifications" onClick={()=>show('inbox')}><Bell size={18}/></button>
      <button className="account-trigger" aria-label="Account menu" aria-expanded={open} onClick={()=>setOpen(!open)}>
        <span className="avatar avatar-small">{initials}</span><span className="topbar-name">{user.full_name}</span><ChevronDown size={15}/>
      </button>
      {open && <div className="account-options">
        <button onClick={()=>show('profile')}><UserRound/>My profile</button>
        <button onClick={()=>show('password')}><KeyRound/>Change password</button>
        {user.role === 'owner' && <button onClick={()=>show('issue')}><KeyRound/>Issue recovery code</button>}
        <button onClick={logout}><LogOut/>Sign out</button>
      </div>}
    </>}
    {view && <AccountDialog view={view} close={()=>setView(undefined)}/>}
  </div>;
}

type Notice = { id: number; message: string; created_at: string; is_read: boolean };
function Inbox() {
  const cache = useQueryClient();
  const [page, setPage] = useState(0);
  const { user } = useAuth();
  const queryKey = ['notifications', user?.id, page];
  const list = useQuery({ queryKey, queryFn: async () =>
    (await apiClient.get<Notice[]>('/notifications', { params: { limit: 11, offset: page*10 } })).data });
  const read = useMutation({ mutationFn: (id: number) => apiClient.patch('/notifications/'+id+'/read'),
    onSuccess: () => cache.invalidateQueries({ queryKey: ['notifications'] }) });
  if (list.isPending) return <p>Loading notifications…</p>;
  if (list.isError) return <button className="secondary-button" onClick={()=>void list.refetch()}>Retry loading notifications</button>;
  return <>
    {!list.data.length && <p>No notifications yet.</p>}
    {list.data.slice(0,10).map(n => <article key={n.id}>
      <small>{new Date(n.created_at).toLocaleString('en-IN')}</small><p>{n.message}</p>
      {n.is_read ? <small>Read</small> : <button className="text-button" disabled={read.isPending} onClick={()=>read.mutate(n.id)}>Mark read</button>}
    </article>)}
    {read.isError && <p role="alert">Could not mark this notification as read.</p>}
    {page > 0 && <button className="secondary-button" onClick={()=>setPage(page-1)}>Previous</button>}
    {list.data.length > 10 && <button className="secondary-button" onClick={()=>setPage(page+1)}>Next</button>}
  </>;
}

export function RecoveryButton() {
  const [open, setOpen] = useState(false);
  return <><button type="button" className="forgot-link" onClick={()=>setOpen(true)}>Forgot password?</button>
    {open && <AccountDialog view="reset" close={()=>setOpen(false)}/>}</>;
}

function AccountDialog({view, close}: {view: View; close: () => void}) {
  const ref = useRef<HTMLDialogElement>(null);
  const {user, api, logout, updateProfile} = useAuth();
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  useEffect(()=>{ ref.current?.showModal(); }, []);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const data = new FormData(form);
    const field = (name: string) => String(data.get(name) ?? '');
    setMessage(''); setError(''); setCode(''); setBusy(true);
    try {
      if (view === 'profile') {
        await updateProfile(field('full_name').trim(), field('phone').trim() || null);
        setMessage('Profile updated.');
        return;
      }
      const password = field('password');
      if (view !== 'issue' && password !== field('confirm')) throw new Error('Passwords do not match.');
      const path = view === 'issue' ? '/admin/recovery' : view === 'reset' ? '/auth/reset' : '/auth/password';
      const body = view === 'issue' ? {email: field('email'), current_password: field('current')} :
        view === 'reset' ? {token: field('token'), password} : {current_password: field('current'), password};
      const result = await api<{token?: string}>(path, {method:'POST', body:JSON.stringify(body)});
      form.reset();
      if (view === 'password') { logout(); return; }
      if (result.token) setCode(result.token);
      else setMessage('Password reset. Close this window and sign in again.');
    } catch (err) { setError(err instanceof Error ? err.message : 'Please try again.'); }
    finally { setBusy(false); }
  }
  return createPortal(<dialog ref={ref} className="account-dialog" aria-labelledby="account-title" onCancel={close}>
    <header><div><small>FIRSTGEAR / {user?.role ?? 'ACCESS'}</small><h2 id="account-title">{titles[view]}</h2></div>
      <button aria-label="Close" className="icon-button" onClick={close}><X/></button></header>
    {view === 'inbox' ? <Inbox/> : <form onSubmit={submit}>
      {view === 'profile' && <>
        <p>{user?.email} · Account details only. Contact the office for changes to official records.</p>
        <label>Display name<input required name="full_name" minLength={2} maxLength={120} defaultValue={user?.full_name}/></label>
        <label>Account phone<input name="phone" type="tel" defaultValue={user?.phone ?? ''} placeholder="Optional"/></label>
      </>}
      {view === 'issue' && <>
        <p>Verify the account holder’s identity first. Share this single-use code privately. It expires in 24 hours and replaces any previous code.</p>
        <label>Account email<input required name="email" type="email"/></label>
      </>}
      {view === 'reset' && <label>Ask your school owner for a one-time code.<input name="token" autoComplete="one-time-code" required placeholder="Recovery code"/></label>}
      {(view === 'password' || view === 'issue') && <div className="password-field"><label htmlFor="account-current-password">Your current password</label><PasswordInput id="account-current-password" required autoComplete="current-password" name="current"/></div>}
      {(view === 'reset' || view === 'password') && <>
        <p>Use at least 12 characters and at most 72 bytes. All sessions will be signed out.</p>
        <div className="password-field"><label htmlFor="account-new-password">New password</label><PasswordInput id="account-new-password" minLength={12} required autoComplete="new-password" name="password"/></div>
        <div className="password-field"><label htmlFor="account-confirm-password">Confirm password</label><PasswordInput id="account-confirm-password" required autoComplete="new-password" name="confirm"/></div>
      </>}
      {error && <p role="alert">{error}</p>}
      {message && <p role="status">{message}</p>}
      {code && <label>One-time recovery code<input readOnly value={code} onFocus={e=>e.target.select()}/></label>}
      <button className="primary-button" disabled={busy}>{busy?'Saving…':view==='profile'?'Save changes':titles[view]}</button>
    </form>}
  </dialog>, document.body);
}
