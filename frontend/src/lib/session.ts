// Tiny store for the signed-in session, kept in localStorage.
// React reads it through useSyncExternalStore (see auth.tsx).
import { User } from '@/types';

const listeners = new Set<() => void>();
let cachedRaw: string | null | undefined;
let cachedUser: User | null = null;

function emit() {
  listeners.forEach((l) => l());
}

export function subscribe(listener: () => void) {
  listeners.add(listener);
  const onStorage = (e: StorageEvent) => {
    if (!e.key || ['user', 'access_token', 'refresh_token'].includes(e.key)) listener();
  };
  window.addEventListener('storage', onStorage);
  return () => {
    listeners.delete(listener);
    window.removeEventListener('storage', onStorage);
  };
}

export function getUser(): User | null {
  if (typeof window === 'undefined') return null;
  const raw = localStorage.getItem('user');
  if (raw !== cachedRaw) {
    cachedRaw = raw;
    try {
      cachedUser = raw ? (JSON.parse(raw) as User) : null;
    } catch {
      cachedUser = null;
    }
  }
  return cachedUser;
}

export const getAccessToken = () => (typeof window === 'undefined' ? null : localStorage.getItem('access_token'));
export const getRefreshToken = () => (typeof window === 'undefined' ? null : localStorage.getItem('refresh_token'));

export function setAccessToken(token: string) {
  localStorage.setItem('access_token', token);
}

export function saveSession(access: string, refresh: string, user: User) {
  localStorage.setItem('access_token', access);
  localStorage.setItem('refresh_token', refresh);
  localStorage.setItem('user', JSON.stringify(user));
  emit();
}

export function updateUser(user: User) {
  localStorage.setItem('user', JSON.stringify(user));
  emit();
}

export function clearSession() {
  if (typeof window === 'undefined') return;
  localStorage.removeItem('access_token');
  localStorage.removeItem('refresh_token');
  localStorage.removeItem('user');
  emit();
}
