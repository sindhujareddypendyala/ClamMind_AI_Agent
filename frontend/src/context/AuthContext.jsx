import React, { createContext, useContext, useState, useEffect } from 'react';
import {
  authAPI,
  setAccessToken,
  setOnAuthExpired,
  subscribeNetworkStatus,
} from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [wakingUp, setWakingUp] = useState(false);
  const [networkStatus, setNetworkStatus] = useState('ok'); // 'ok' | 'reconnecting'

  useEffect(() => {
    setOnAuthExpired(() => {
      setAccessToken(null);
      setUser(null);
    });

    const unsubscribe = subscribeNetworkStatus((status) => {
      setNetworkStatus(status);
    });

    let wakeTimer = setTimeout(() => {
      setWakingUp(true);
    }, 2500);

    const restoreSession = async () => {
      try {
        // Restore session across refreshes using the httpOnly refresh_token cookie
        const data = await authAPI.refresh();
        if (data?.access_token && data?.user) {
          setAccessToken(data.access_token);
          setUser(data.user);
        } else {
          setAccessToken(null);
          setUser(null);
        }
      } catch {
        setAccessToken(null);
        setUser(null);
      } finally {
        clearTimeout(wakeTimer);
        setWakingUp(false);
        setLoading(false);
      }
    };

    restoreSession();

    return () => {
      clearTimeout(wakeTimer);
      unsubscribe();
    };
  }, []);

  const login = async (email, password) => {
    const data = await authAPI.login({ email, password });
    if (data?.access_token && data?.user) {
      setAccessToken(data.access_token);
      setUser(data.user);
      return data;
    }
    throw new Error(data?.message || 'Login failed');
  };

  const register = async (formData) => {
    const data = await authAPI.register(formData);
    if (data?.access_token && data?.user) {
      setAccessToken(data.access_token);
      setUser(data.user);
      return data;
    }
    throw new Error(data?.message || 'Registration failed');
  };

  const startDemo = async () => {
    const data = await authAPI.demo();
    if (data?.access_token && data?.user) {
      setAccessToken(data.access_token);
      setUser(data.user);
      return data;
    }
    throw new Error(data?.message || 'Failed to start demo session');
  };

  const logout = async () => {
    try {
      await authAPI.logout();
    } catch {
      // Clear local session state even if network logout fails
    }
    setAccessToken(null);
    setUser(null);
    localStorage.removeItem('calmmind_current_conv');
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        setUser,
        loading,
        wakingUp,
        networkStatus,
        login,
        register,
        startDemo,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return ctx;
}
