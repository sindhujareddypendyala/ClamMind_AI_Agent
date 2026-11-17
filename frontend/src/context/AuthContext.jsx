import React, { createContext, useContext, useState, useEffect } from 'react';
import { authAPI, getOrCreateGuestSessionId } from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [guestSessionId, setGuestSessionId] = useState(() => getOrCreateGuestSessionId());
  const [showAuthModal, setShowAuthModal] = useState(false);
  const [authModalTab, setAuthModalTab] = useState('signup'); // 'login' | 'signup'
  const [authModalMessage, setAuthModalMessage] = useState('');

  // Initial user authentication check on app load
  useEffect(() => {
    const initAuth = async () => {
      const token = localStorage.getItem('calmmind_access_token');
      const storedUser = localStorage.getItem('calmmind_user');

      if (token) {
        try {
          const res = await authAPI.getMe();
          if (res.status === 'success' && res.user) {
            setUser(res.user);
            localStorage.setItem('calmmind_user', JSON.stringify(res.user));
          }
        } catch (err) {
          console.warn('Initial session restore failed, clearing stale auth data');
          localStorage.removeItem('calmmind_access_token');
          localStorage.removeItem('calmmind_user');
          setUser(null);
        }
      } else if (storedUser) {
        // Fallback check
        try {
          setUser(JSON.parse(storedUser));
        } catch {
          localStorage.removeItem('calmmind_user');
        }
      }
      setLoading(false);
    };

    initAuth();
  }, []);

  const login = async (email, password) => {
    const data = await authAPI.login({ email, password });
    if (data.status === 'success') {
      localStorage.setItem('calmmind_access_token', data.access_token);
      if (data.refresh_token) {
        localStorage.setItem('calmmind_refresh_token', data.refresh_token);
      }
      localStorage.setItem('calmmind_user', JSON.stringify(data.user));
      setUser(data.user);
      setShowAuthModal(false);
      return data;
    }
    throw new Error(data.message || 'Login failed');
  };

  const signup = async (formData) => {
    const data = await authAPI.signup(formData);
    if (data.status === 'success') {
      localStorage.setItem('calmmind_access_token', data.access_token);
      if (data.refresh_token) {
        localStorage.setItem('calmmind_refresh_token', data.refresh_token);
      }
      localStorage.setItem('calmmind_user', JSON.stringify(data.user));
      setUser(data.user);
      return data;
    }
    throw new Error(data.message || 'Signup failed');
  };

  const logout = async () => {
    try {
      await authAPI.logout();
    } catch (e) {
      console.warn('Logout API call error:', e);
    }
    localStorage.removeItem('calmmind_access_token');
    localStorage.removeItem('calmmind_refresh_token');
    localStorage.removeItem('calmmind_user');
    localStorage.removeItem('calmmind_current_conv');
    setUser(null);
  };

  const promptAuth = (message = 'Create a free account to track your mood and unlock exercises', tab = 'signup') => {
    setAuthModalMessage(message);
    setAuthModalTab(tab);
    setShowAuthModal(true);
  };

  const importGuestConversation = async (title = 'Guest Conversation') => {
    if (!guestSessionId) return null;
    try {
      const res = await authAPI.importGuestChat(guestSessionId, title);
      return res;
    } catch (err) {
      console.error('Error importing guest conversation:', err);
      return null;
    }
  };

  const isGuest = !user;

  return (
    <AuthContext.Provider
      value={{
        user,
        setUser,
        isGuest,
        loading,
        guestSessionId,
        login,
        signup,
        logout,
        showAuthModal,
        setShowAuthModal,
        authModalTab,
        setAuthModalTab,
        authModalMessage,
        promptAuth,
        importGuestConversation,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}
