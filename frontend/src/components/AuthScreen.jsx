import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import {
  Mail,
  Key,
  User,
  Briefcase,
  Calendar,
  ArrowRight,
  Loader2,
  Sparkles,
  ShieldCheck,
  AlertCircle,
  CheckCircle2,
  PhoneCall,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { authAPI } from '../services/api';

export default function AuthScreen() {
  const { login, register, startDemo } = useAuth();
  const [tab, setTab] = useState('login'); // 'login' | 'signup' | 'forgot'

  // Form fields
  const [name, setName] = useState('');
  const [age, setAge] = useState(22);
  const [occupation, setOccupation] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [consentChecked, setConsentChecked] = useState(false);

  // UI states
  const [submitting, setSubmitting] = useState(false);
  const [demoLoading, setDemoLoading] = useState(false);
  const [wakingNotice, setWakingNotice] = useState(false);
  const [error, setError] = useState('');
  const [infoMsg, setInfoMsg] = useState('');

  useEffect(() => {
    if (!submitting && !demoLoading) {
      setWakingNotice(false);
      return;
    }
    const timer = setTimeout(() => setWakingNotice(true), 2500);
    return () => clearTimeout(timer);
  }, [submitting, demoLoading]);

  const clearFeedback = () => {
    setError('');
    setInfoMsg('');
  };

  const handleLogin = async (e) => {
    e.preventDefault();
    clearFeedback();
    if (!email.trim() || !password) {
      setError('Please enter both your email and password.');
      return;
    }
    setSubmitting(true);
    try {
      await login(email.trim(), password);
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Invalid email or password.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleSignup = async (e) => {
    e.preventDefault();
    clearFeedback();

    if (!name.trim()) {
      setError('Full name is required.');
      return;
    }
    if (!email.trim() || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim())) {
      setError('Please enter a valid email address.');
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
    if (new TextEncoder().encode(password).length > 72) {
      setError('Password must not exceed 72 bytes.');
      return;
    }
    if (!consentChecked) {
      setError('Please accept the privacy notice and consent checkbox to create your account.');
      return;
    }

    setSubmitting(true);
    try {
      await register({
        name: name.trim(),
        age: parseInt(age, 10) || 20,
        occupation: occupation.trim(),
        email: email.trim(),
        password,
      });
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to create account.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDemo = async () => {
    clearFeedback();
    setDemoLoading(true);
    try {
      await startDemo();
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not start demo session. Please try again.');
    } finally {
      setDemoLoading(false);
    }
  };

  const handleForgot = async (e) => {
    e.preventDefault();
    clearFeedback();
    if (!email.trim()) {
      setError('Please enter your registered email address.');
      return;
    }
    setSubmitting(true);
    try {
      const res = await authAPI.forgotPassword(email.trim());
      setInfoMsg(res.message || 'Reset instructions generated if the account exists.');
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not process reset request.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen w-screen bg-wellnessBg overflow-y-auto flex flex-col justify-between p-4 md:p-10">
      <div className="flex-1 flex items-center justify-center">
        <motion.div
          initial={{ opacity: 0, y: 15 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          className="w-full max-w-5xl grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-center"
        >
          {/* Left Hero Column */}
          <div className="lg:col-span-6 space-y-6 text-left">
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-lightGreen border border-borderGreen text-primaryGreen text-xs font-semibold">
              <span>🌿</span> CalmMind AI
            </div>

            <h1 className="text-3xl md:text-5xl font-serif text-darkGreen font-extrabold leading-tight">
              Your Personal Mental Wellness Companion
            </h1>

            <p className="text-gray-600 text-sm md:text-base leading-relaxed">
              Manage stress, anxiety, overthinking, and daily wellbeing with context-aware AI conversations, guided breathing exercises, mood analytics, and personalized wellness plans.
            </p>

            <div className="grid grid-cols-2 gap-3 text-xs md:text-sm text-gray-700 font-medium">
              <div className="flex items-center gap-2">🟢 Private & User-Scoped</div>
              <div className="flex items-center gap-2">🟢 Context-Aware Support</div>
              <div className="flex items-center gap-2">🟢 Guided Breathing & PMR</div>
              <div className="flex items-center gap-2">🟢 Mood Trends & Insights</div>
            </div>

            {/* Crisis Disclaimer Card */}
            <div className="bg-amber-50/90 border border-amber-200/80 rounded-2xl p-4 text-xs text-amber-900 space-y-1.5">
              <div className="font-bold flex items-center gap-1.5 text-amber-800">
                <PhoneCall size={14} /> 24/7 Crisis Support & Safety Notice
              </div>
              <p className="leading-relaxed">
                CalmMind AI supports emotional wellbeing and is not a substitute for medical care. If you are in crisis, call{' '}
                <a href="tel:14416" className="font-bold underline">
                  Tele-MANAS 14416
                </a>{' '}
                or{' '}
                <a href="tel:112" className="font-bold underline">
                  Emergency 112
                </a>{' '}
                immediately.
              </p>
            </div>
          </div>

          {/* Right Auth Card */}
          <div className="lg:col-span-6">
            <div className="bg-white border border-borderGreen/60 rounded-3xl p-6 md:p-8 shadow-xl space-y-5 max-w-md mx-auto">
              {/* Tab Switcher */}
              {tab !== 'forgot' ? (
                <div className="flex p-1 bg-wellnessBg rounded-2xl border border-borderGreen/60">
                  <button
                    type="button"
                    onClick={() => {
                      setTab('login');
                      clearFeedback();
                    }}
                    className={`flex-1 py-2.5 text-xs font-semibold rounded-xl transition-all ${
                      tab === 'login'
                        ? 'bg-white text-darkGreen shadow-xs'
                        : 'text-gray-500 hover:text-darkGreen'
                    }`}
                  >
                    Log In
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setTab('signup');
                      clearFeedback();
                    }}
                    className={`flex-1 py-2.5 text-xs font-semibold rounded-xl transition-all ${
                      tab === 'signup'
                        ? 'bg-white text-darkGreen shadow-xs'
                        : 'text-gray-500 hover:text-darkGreen'
                    }`}
                  >
                    Sign Up
                  </button>
                </div>
              ) : (
                <div className="flex items-center justify-between">
                  <h2 className="text-lg font-serif font-bold text-darkGreen">Reset Password</h2>
                  <button
                    type="button"
                    onClick={() => {
                      setTab('login');
                      clearFeedback();
                    }}
                    className="text-xs text-primaryGreen font-semibold hover:underline"
                  >
                    Back to Log In
                  </button>
                </div>
              )}

              {/* Server Waking Up Notice */}
              {wakingNotice && (
                <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-center gap-2">
                  <Loader2 size={14} className="animate-spin shrink-0" />
                  <span>Server is waking up on Render, please wait a few seconds...</span>
                </div>
              )}

              {error && (
                <div className="p-3 rounded-xl bg-red-50 border border-red-100 text-red-600 text-xs flex items-center gap-2">
                  <AlertCircle size={14} className="shrink-0" />
                  <span>{error}</span>
                </div>
              )}

              {infoMsg && (
                <div className="p-3 rounded-xl bg-green-50 border border-green-100 text-green-700 text-xs flex items-center gap-2">
                  <CheckCircle2 size={14} className="shrink-0" />
                  <span>{infoMsg}</span>
                </div>
              )}

              {/* LOGIN FORM */}
              {tab === 'login' && (
                <form onSubmit={handleLogin} className="space-y-4">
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
                        onClick={() => {
                          setTab('forgot');
                          clearFeedback();
                        }}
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
                    disabled={submitting || demoLoading}
                    className="w-full py-3.5 rounded-xl bg-primaryGreen text-white font-semibold text-sm hover:bg-darkGreen transition-all shadow-md flex items-center justify-center gap-2 disabled:opacity-60"
                  >
                    {submitting ? <Loader2 size={16} className="animate-spin" /> : null}
                    Log In <ArrowRight size={16} />
                  </button>
                </form>
              )}

              {/* SIGNUP FORM */}
              {tab === 'signup' && (
                <form onSubmit={handleSignup} className="space-y-3">
                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-gray-500 uppercase">Full Name</label>
                    <div className="relative">
                      <User size={16} className="absolute left-3.5 top-3 text-gray-400" />
                      <input
                        type="text"
                        required
                        value={name}
                        onChange={(e) => setName(e.target.value)}
                        placeholder="Your name"
                        className="w-full bg-wellnessBg border border-borderGreen/60 rounded-xl pl-10 pr-4 py-2 text-sm focus:outline-none focus:border-primaryGreen text-gray-800"
                      />
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-3">
                    <div className="space-y-1">
                      <label className="text-xs font-semibold text-gray-500 uppercase">Age</label>
                      <div className="relative">
                        <Calendar size={16} className="absolute left-3 top-2.5 text-gray-400" />
                        <input
                          type="number"
                          min="1"
                          max="120"
                          value={age}
                          onChange={(e) => setAge(e.target.value)}
                          className="w-full bg-wellnessBg border border-borderGreen/60 rounded-xl pl-9 pr-3 py-2 text-sm focus:outline-none focus:border-primaryGreen text-gray-800"
                        />
                      </div>
                    </div>

                    <div className="space-y-1">
                      <label className="text-xs font-semibold text-gray-500 uppercase">Occupation</label>
                      <div className="relative">
                        <Briefcase size={16} className="absolute left-3 top-2.5 text-gray-400" />
                        <input
                          type="text"
                          value={occupation}
                          onChange={(e) => setOccupation(e.target.value)}
                          placeholder="Student, Dev..."
                          className="w-full bg-wellnessBg border border-borderGreen/60 rounded-xl pl-9 pr-3 py-2 text-sm focus:outline-none focus:border-primaryGreen text-gray-800"
                        />
                      </div>
                    </div>
                  </div>

                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-gray-500 uppercase">Email Address</label>
                    <div className="relative">
                      <Mail size={16} className="absolute left-3.5 top-2.5 text-gray-400" />
                      <input
                        type="email"
                        required
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        placeholder="you@example.com"
                        className="w-full bg-wellnessBg border border-borderGreen/60 rounded-xl pl-10 pr-4 py-2 text-sm focus:outline-none focus:border-primaryGreen text-gray-800"
                      />
                    </div>
                  </div>

                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-gray-500 uppercase">Password</label>
                    <div className="relative">
                      <Key size={16} className="absolute left-3.5 top-2.5 text-gray-400" />
                      <input
                        type="password"
                        required
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        placeholder="Min 8 chars, 1 letter & 1 number"
                        className="w-full bg-wellnessBg border border-borderGreen/60 rounded-xl pl-10 pr-4 py-2 text-sm focus:outline-none focus:border-primaryGreen text-gray-800"
                      />
                    </div>
                    <p className="text-[10px] text-gray-400">8–72 bytes, with at least one letter and one number.</p>
                  </div>

                  {/* Privacy Note & Required Consent Checkbox */}
                  <div className="p-3 rounded-2xl bg-wellnessBg/70 border border-borderGreen/60 space-y-2">
                    <div className="flex items-center gap-1.5 text-[11px] font-semibold text-darkGreen">
                      <ShieldCheck size={14} className="text-primaryGreen shrink-0" />
                      <span>Privacy Notice</span>
                    </div>
                    <p className="text-[11px] text-gray-600 leading-relaxed">
                      Your profile, chat history, mood logs, and wellness plans are strictly private to your account. We never sell personal data, and you can export or permanently delete your account at any time.
                    </p>
                    <label className="flex items-start gap-2 cursor-pointer text-[11px] text-gray-700 font-medium pt-0.5">
                      <input
                        type="checkbox"
                        checked={consentChecked}
                        onChange={(e) => setConsentChecked(e.target.checked)}
                        className="mt-0.5 rounded border-gray-300 text-primaryGreen focus:ring-primaryGreen"
                      />
                      <span>I agree to the privacy notice and consent to storing my wellness records in my private account.</span>
                    </label>
                  </div>

                  <button
                    type="submit"
                    disabled={submitting || demoLoading}
                    className="w-full py-3 rounded-xl bg-primaryGreen text-white font-semibold text-sm hover:bg-darkGreen transition-all shadow-md flex items-center justify-center gap-2 disabled:opacity-60"
                  >
                    {submitting ? <Loader2 size={16} className="animate-spin" /> : null}
                    Create Account <ArrowRight size={16} />
                  </button>
                </form>
              )}

              {/* FORGOT PASSWORD FORM */}
              {tab === 'forgot' && (
                <form onSubmit={handleForgot} className="space-y-4">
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
                  <button
                    type="submit"
                    disabled={submitting}
                    className="w-full py-3 rounded-xl bg-primaryGreen text-white font-semibold text-sm hover:bg-darkGreen transition-all shadow-md flex items-center justify-center gap-2"
                  >
                    {submitting ? <Loader2 size={16} className="animate-spin" /> : null}
                    Send Reset Instructions
                  </button>
                </form>
              )}

              {/* Divider + Try Demo */}
              <div className="pt-3 border-t border-borderGreen/40 space-y-2.5">
                <button
                  type="button"
                  onClick={handleDemo}
                  disabled={submitting || demoLoading}
                  className="w-full py-3 rounded-xl bg-lightGreen/70 hover:bg-lightGreen border border-borderGreen text-darkGreen font-semibold text-xs transition-all flex items-center justify-center gap-2 disabled:opacity-60"
                >
                  {demoLoading ? <Loader2 size={14} className="animate-spin" /> : <Sparkles size={14} className="text-primaryGreen" />}
                  Try Demo (Private 24h Temporary Account)
                </button>
              </div>
            </div>
          </div>
        </motion.div>
      </div>
    </div>
  );
}
