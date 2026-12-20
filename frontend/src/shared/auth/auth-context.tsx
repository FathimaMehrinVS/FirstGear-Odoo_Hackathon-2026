import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { apiClient } from '@/shared/api/api-client';

export type Role = 'owner' | 'staff' | 'instructor' | 'learner';
type Profile = { email: string; phone: string | null; id: number; full_name: string; role: Role; learner_id: number | null; instructor_id: number | null };
type Auth = {
  user: Profile | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<Profile>;
  logout: () => void;
  updateProfile: (name: string, phone: string | null) => Promise<void>;
  api: <T>(path: string, init?: RequestInit) => Promise<T>;
};
const Context = createContext<Auth | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Profile | null>(null);
  const [loading, setLoading] = useState(() => Boolean(localStorage.getItem('firstgear_access_token')));
  const cache = useQueryClient();
  function logout() {
    localStorage.removeItem('firstgear_access_token');
    setUser(null);
    cache.clear();
  }
  useEffect(() => {
    let active = true;
    const onUnauthorized = () => { setUser(null); cache.clear(); };
    window.addEventListener('firstgear:unauthorized', onUnauthorized);
    if (localStorage.getItem('firstgear_access_token')) {
      apiClient.get<Profile>('/auth/me').then(({ data }) => { if (active) setUser(data); })
        .catch(() => { if (active) setUser(null); })
        .finally(() => { if (active) setLoading(false); });
    }
    return () => { active = false; window.removeEventListener('firstgear:unauthorized', onUnauthorized); };
  }, [cache]);
  async function login(email: string, password: string) {
    const { data } = await apiClient.post<{ access_token: string }>('/auth/login', { email, password });
    localStorage.setItem('firstgear_access_token', data.access_token);
    try {
      const { data: profile } = await apiClient.get<Profile>('/auth/me');
      cache.clear(); setUser(profile); return profile;
    } catch (error) { logout(); throw error; }
  }
  async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
    const headers: Record<string, string> = {};
    new Headers(init.headers).forEach((value, key) => { headers[key] = value; });
    try {
      return (await apiClient.request<T>({ url: path, method: init.method ?? 'GET', data: init.body, headers: { 'Content-Type': 'application/json', ...headers } })).data;
    } catch (error) {
      const response = (error as { response?: { data?: { message?: string } } }).response;
      throw new Error(response?.data?.message ?? 'Unable to reach FirstGear. Please try again.');
    }
  }
  async function updateProfile(full_name: string, phone: string | null) {
    const updated = await api<Pick<Profile, 'full_name'|'phone'>>('/auth/me', {
      method: 'PATCH', body: JSON.stringify({full_name, phone})
    });
    setUser(current => current && current.id === user?.id ? {...current, ...updated} : current);
  }
  return <Context.Provider value={{ user, loading, login, logout, api, updateProfile }}>{children}</Context.Provider>;
}
export function useAuth() {
  const value = useContext(Context);
  if (!value) throw new Error('Mount AuthProvider inside QueryClientProvider');
  return value;
}
export function home(role: Role) { return role === 'learner' ? '/m/home' : role === 'instructor' ? '/m/today' : role === 'owner' ? '/owner/dashboard' : '/overview'; }
