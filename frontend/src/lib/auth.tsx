'use client';
import { createContext, ReactNode, useCallback, useContext, useSyncExternalStore } from 'react';
import { User } from '@/types';
import { clearSession, getUser, saveSession, subscribe, updateUser } from '@/lib/session';

interface AuthContextType {
  user: User | null;
  /** True until the browser has read the stored session. */
  loading: boolean;
  login: (access_token: string, refresh_token: string, user: User) => void;
  logout: () => void;
  setUser: (user: User) => void;
  isAuthenticated: boolean;
}

const AuthContext = createContext<AuthContextType>({
  user: null,
  loading: true,
  login: () => {},
  logout: () => {},
  setUser: () => {},
  isAuthenticated: false,
});

const subscribeNoop = () => () => {};

export function AuthProvider({ children }: { children: ReactNode }) {
  const user = useSyncExternalStore(subscribe, getUser, () => null);
  // false on the server and during hydration, true once running in the browser.
  const hydrated = useSyncExternalStore(subscribeNoop, () => true, () => false);

  const login = useCallback((access: string, refresh: string, u: User) => saveSession(access, refresh, u), []);
  const logout = useCallback(() => {
    clearSession();
    window.location.href = '/';
  }, []);

  return (
    <AuthContext.Provider
      value={{ user, loading: !hydrated, login, logout, setUser: updateUser, isAuthenticated: !!user }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
