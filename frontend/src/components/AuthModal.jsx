import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { X, Lock, Mail, User, Key, ArrowRight, Loader2, CheckCircle2, AlertCircle } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { authAPI } from '../services/api';

export default function AuthModal({ onImportComplete }) {
  const { 
    showAuthModal, 
    setShowAuthModal, 
    authModalTab, 
    setAuthModalTab, 
    authModalMessage, 
    login, 
    signup, 
    importGuestConversation 
  } = useAuth();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [name, setName] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');
  
  // Forgot password sub-state
  const [isForgot, setIsForgot] = useState(false);
  
  // Post-signup import prompt state
  const [showImportPrompt, setShowImportPrompt] = useState(false);
  const [importing, setImporting] = useState(false);

  if (!showAuthModal) return null;

  const handleClose = () => {
    setShowAuthModal(false);
    setError('');
    setSuccessMsg('');
    setIsForgot(false);
    setShowImportPrompt(false);
  };

  const handleLoginSubmit = async (e) => {
    e.preventDefault();
    if (!email.trim() || !password) {
      setError('Please provide both email and password.');
      return;
    }

    setLoading(true);
    setError('');
    try {
      await login(email.trim(), password);
      handleClose();
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Invalid email or password.');
    } finally {
      setLoading(false);
    }
  };

  const handleSignupSubmit = async (e) => {
    e.preventDefault();
    if (!email.trim()) {
      setError('Email address is required.');
      return;
    }
    if (password.length < 8) {
      setError('Password must be at least 8 characters long.');
      return;
    }
    if (!/[A-Za-z]/.test(password) || !/\d/.test(password)) {
      setError('Password must contain at least one letter and one number.');
      return;
    }

    setLoading(true);
    setError('');
    try {
      await signup({
        email: email.trim(),
        password,
        name: name.trim() || undefined,
      });
      // Show import prompt after signup
      setShowImportPrompt(true);
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to create account.');
    } finally {
      setLoading(false);
    }
  };

  const handleForgotSubmit = async (e) => {
    e.preventDefault();
    if (!email.trim()) {
      setError('Please enter your account email.');
      return;
    }
    setLoading(true);
    setError('');
    try {
      const res = await authAPI.forgotPassword(email.trim());
      setSuccessMsg(res.message || 'Password reset instructions have been generated.');
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to submit reset request.');
    } finally {
      setLoading(false);
    }
  };

  const handleImportChoice = async (shouldImport) => {
    if (shouldImport) {
      setImporting(true);
      try {
        const result = await importGuestConversation('Imported Guest Session');
        if (result && onImportComplete && result.conversation_id) {
          onImportComplete(result.conversation_id);
        }
      } catch (err) {
        console.error('Import chat error:', err);
      } finally {
        setImporting(false);
      }
    }
    handleClose();
  };

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
        {/* Backdrop */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={handleClose}
          className="fixed inset-0 bg-black/40 backdrop-blur-xs"
        />

        {/* Modal Window */}
        <motion.div
          initial={{ opacity: 0, scale: 0.95, y: 15 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.95, y: 15 }}
          className="relative w-full max-w-md bg-white border border-borderGreen/60 rounded-3xl p-7 shadow-2xl z-10 overflow-hidden"
        >
          {/* Close button */}
          <button
            onClick={handleClose}
            className="absolute top-5 right-5 p-2 rounded-full text-gray-400 hover:text-gray-700 hover:bg-gray-100 transition-colors"
          >
            <X size={18} />
          </button>

          {/* Post-Signup Guest Chat Import Screen */}
          {showImportPrompt ? (
            <div className="text-center space-y-5 py-4">
              <div className="w-14 h-14 bg-lightGreen text-primaryGreen rounded-2xl mx-auto flex items-center justify-center text-2xl shadow-xs">
                🌿
              </div>
              <div>
                <h3 className="text-2xl font-serif font-bold text-darkGreen">Account Created!</h3>
                <p className="text-xs text-gray-500 mt-2 leading-relaxed px-4">
                  Would you like to import the messages from your current guest conversation into your new private account?
                </p>
              </div>

              <div className="flex flex-col gap-2 pt-2">
                <button
                  onClick={() => handleImportChoice(true)}
                  disabled={importing}
                  className="w-full py-3.5 rounded-xl bg-primaryGreen text-white font-medium hover:bg-darkGreen transition-all shadow-md flex items-center justify-center gap-2"
                >
                  {importing ? <Loader2 size={16} className="animate-spin" /> : null}
                  Import Guest Conversation
                </button>
                <button
                  onClick={() => handleImportChoice(false)}
                  disabled={importing}
                  className="w-full py-3 rounded-xl border border-gray-200 text-gray-600 font-medium hover:bg-gray-50 transition-colors"
                >
                  Start Fresh
                </button>
              </div>
            </div>
          ) : isForgot ? (
            /* Forgot Password Screen */
            <div className="space-y-5">
              <div>
                <h3 className="text-xl font-serif font-bold text-darkGreen">Reset Your Password</h3>
                <p className="text-xs text-gray-500 mt-1">
                  Enter your email address to receive password reset instructions.
                </p>
              </div>

              {error && (
                <div className="p-3 rounded-xl bg-red-50 text-red-600 text-xs flex items-center gap-2">
                  <AlertCircle size={14} className="shrink-0" />
                  <span>{error}</span>
                </div>
              )}

              {successMsg && (
                <div className="p-3 rounded-xl bg-green-50 text-green-700 text-xs flex items-center gap-2">
                  <CheckCircle2 size={14} className="shrink-0" />
                  <span>{successMsg}</span>
                </div>
              )}

              <form onSubmit={handleForgotSubmit} className="space-y-4">
                <div className="space-y-1">
                  <label className="text-xs font-semibold text-gray-500 uppercase">Email Address</label>
                  <div className="relative">
                    <Mail size={16} className="absolute left-3.5 top-3 text-gray-400" />
                    <input
                      type="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="you@example.com"
                      className="w-full bg-wellnessBg border border-borderGreen/60 rounded-xl pl-10 pr-4 py-2.5 text-sm focus:outline-none focus:border-primaryGreen text-gray-800"
                    />
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={loading}
                  className="w-full py-3 rounded-xl bg-primaryGreen text-white font-medium hover:bg-darkGreen transition-all shadow-md flex items-center justify-center gap-2"
                >
                  {loading ? <Loader2 size={16} className="animate-spin" /> : null}
                  Send Instructions
                </button>

                <button
                  type="button"
                  onClick={() => { setIsForgot(false); setError(''); }}
                  className="w-full text-center text-xs text-primaryGreen font-medium hover:underline pt-1"
                >
                  Back to Sign In
                </button>
              </form>
            </div>
          ) : (
            /* Main Login / Signup Screen */
            <div className="space-y-5">
              {/* Header with friendly prompt message */}
              <div>
                <div className="flex items-center gap-2 text-primaryGreen mb-1">
                  <span className="text-2xl">🌿</span>
                  <span className="font-serif font-bold text-lg">CalmMind AI</span>
                </div>
                <h3 className="text-xl font-serif font-bold text-darkGreen">
                  {authModalTab === 'signup' ? 'Create a Free Account' : 'Welcome Back'}
                </h3>
                <p className="text-xs text-gray-500 mt-1">
                  {authModalMessage || (authModalTab === 'signup' 
                    ? 'Track your mood over time and unlock personalized wellness exercises.' 
                    : 'Sign in to access your saved reflections and mood trends.')}
                </p>
              </div>

              {/* Tab Selector */}
              <div className="flex p-1 bg-wellnessBg rounded-2xl border border-borderGreen/60">
                <button
                  type="button"
                  onClick={() => { setAuthModalTab('signup'); setError(''); }}
                  className={`flex-1 py-2 text-xs font-semibold rounded-xl transition-all ${
                    authModalTab === 'signup'
                      ? 'bg-white text-darkGreen shadow-xs'
                      : 'text-gray-500 hover:text-darkGreen'
                  }`}
                >
                  Sign Up
                </button>
                <button
                  type="button"
                  onClick={() => { setAuthModalTab('login'); setError(''); }}
                  className={`flex-1 py-2 text-xs font-semibold rounded-xl transition-all ${
                    authModalTab === 'login'
                      ? 'bg-white text-darkGreen shadow-xs'
                      : 'text-gray-500 hover:text-darkGreen'
                  }`}
                >
                  Log In
                </button>
              </div>

              {/* Error Alert */}
              {error && (
                <div className="p-3 rounded-xl bg-red-50 text-red-600 text-xs flex items-center gap-2">
                  <AlertCircle size={14} className="shrink-0" />
                  <span>{error}</span>
                </div>
              )}

              {/* Forms */}
              {authModalTab === 'signup' ? (
                <form onSubmit={handleSignupSubmit} className="space-y-3.5">
                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-gray-500 uppercase">Name (Optional)</label>
                    <div className="relative">
                      <User size={16} className="absolute left-3.5 top-3 text-gray-400" />
                      <input
                        type="text"
                        value={name}
                        onChange={(e) => setName(e.target.value)}
                        placeholder="Your preferred name"
                        className="w-full bg-wellnessBg border border-borderGreen/60 rounded-xl pl-10 pr-4 py-2.5 text-sm focus:outline-none focus:border-primaryGreen text-gray-800"
                      />
                    </div>
                  </div>

                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-gray-500 uppercase">Email Address</label>
                    <div className="relative">
                      <Mail size={16} className="absolute left-3.5 top-3 text-gray-400" />
                      <input
                        type="email"
                        required
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        placeholder="you@example.com"
                        className="w-full bg-wellnessBg border border-borderGreen/60 rounded-xl pl-10 pr-4 py-2.5 text-sm focus:outline-none focus:border-primaryGreen text-gray-800"
                      />
                    </div>
                  </div>

                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-gray-500 uppercase">Password</label>
                    <div className="relative">
                      <Key size={16} className="absolute left-3.5 top-3 text-gray-400" />
                      <input
                        type="password"
                        required
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        placeholder="At least 8 chars, 1 letter, 1 number"
                        className="w-full bg-wellnessBg border border-borderGreen/60 rounded-xl pl-10 pr-4 py-2.5 text-sm focus:outline-none focus:border-primaryGreen text-gray-800"
                      />
                    </div>
                    <p className="text-[10px] text-gray-400 pl-1">Min 8 characters with at least one letter and one number.</p>
                  </div>

                  <button
                    type="submit"
                    disabled={loading}
                    className="w-full py-3.5 rounded-xl bg-primaryGreen text-white font-medium hover:bg-darkGreen transition-all shadow-md flex items-center justify-center gap-2 mt-2"
                  >
                    {loading ? <Loader2 size={16} className="animate-spin" /> : null}
                    Create Account <ArrowRight size={16} />
                  </button>
                </form>
              ) : (
                <form onSubmit={handleLoginSubmit} className="space-y-3.5">
                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-gray-500 uppercase">Email Address</label>
                    <div className="relative">
                      <Mail size={16} className="absolute left-3.5 top-3 text-gray-400" />
                      <input
                        type="email"
                        required
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        placeholder="you@example.com"
                        className="w-full bg-wellnessBg border border-borderGreen/60 rounded-xl pl-10 pr-4 py-2.5 text-sm focus:outline-none focus:border-primaryGreen text-gray-800"
                      />
                    </div>
                  </div>

                  <div className="space-y-1">
                    <div className="flex justify-between items-center">
                      <label className="text-xs font-semibold text-gray-500 uppercase">Password</label>
                      <button
                        type="button"
                        onClick={() => { setIsForgot(true); setError(''); }}
                        className="text-[11px] text-primaryGreen font-medium hover:underline"
                      >
                        Forgot password?
                      </button>
                    </div>
                    <div className="relative">
                      <Key size={16} className="absolute left-3.5 top-3 text-gray-400" />
                      <input
                        type="password"
                        required
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        placeholder="Enter your password"
                        className="w-full bg-wellnessBg border border-borderGreen/60 rounded-xl pl-10 pr-4 py-2.5 text-sm focus:outline-none focus:border-primaryGreen text-gray-800"
                      />
                    </div>
                  </div>

                  <button
                    type="submit"
                    disabled={loading}
                    className="w-full py-3.5 rounded-xl bg-primaryGreen text-white font-medium hover:bg-darkGreen transition-all shadow-md flex items-center justify-center gap-2 mt-2"
                  >
                    {loading ? <Loader2 size={16} className="animate-spin" /> : null}
                    Log In <ArrowRight size={16} />
                  </button>
                </form>
              )}

              {/* Guest notice */}
              <div className="text-center pt-2 border-t border-borderGreen/40">
                <p className="text-[11px] text-gray-400">
                  Guest mode is always free and private. No signup required to chat with our AI companion.
                </p>
              </div>
            </div>
          )}
        </motion.div>
      </div>
    </AnimatePresence>
  );
}
