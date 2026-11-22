import React, { createContext, useContext, useState, useEffect } from 'react';
import { User } from '../types';
import { authApi } from '../services/api';

interface AuthContextType {
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, fullName: string, businessName?: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(localStorage.getItem('hisab_token'));
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;

    const checkAuth = async () => {
      const storedToken = localStorage.getItem('hisab_token');
      if (storedToken) {
        try {
          const userData = await authApi.me();
          if (isMounted) {
            setUser(userData);
            setToken(storedToken);
          }
        } catch (err: any) {
          // Only clear token if the backend explicitly rejects the token as unauthorized/forbidden (401/403).
          // Avoid clearing tokens on transient network issues or 5xx server hiccups to prevent redirect loops.
          const status = err?.response?.status;
          if (status === 401 || status === 403) {
            localStorage.removeItem('hisab_token');
            if (isMounted) {
              setToken(null);
              setUser(null);
            }
          } else {
            console.warn('Unable to reach /auth/me, keeping active session state:', err?.message || err);
            if (isMounted) {
              setToken(storedToken);
            }
          }
        }
      }
      if (isMounted) {
        setIsLoading(false);
      }
    };

    checkAuth();

    return () => {
      isMounted = false;
    };
  }, []);

  const login = async (email: string, password: string) => {
    const cleanEmail = email.trim().toLowerCase();
    const res = await authApi.login(cleanEmail, password);
    localStorage.setItem('hisab_token', res.access_token);
    setToken(res.access_token);
    setUser(res.user);
  };

  const register = async (
    email: string,
    password: string,
    fullName: string,
    businessName?: string
  ) => {
    const cleanEmail = email.trim().toLowerCase();
    const cleanName = fullName.trim();
    const cleanBusiness = businessName?.trim();
    const res = await authApi.register(cleanEmail, password, cleanName, cleanBusiness || undefined);
    localStorage.setItem('hisab_token', res.access_token);
    setToken(res.access_token);
    setUser(res.user);
  };

  const logout = () => {
    localStorage.removeItem('hisab_token');
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isAuthenticated: !!token,
        isLoading,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
