import React from 'react';
import { motion } from 'framer-motion';
import { Lock, ArrowRight, MessageSquare } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function ProtectedRoute({ children, title = 'This feature', setActivePage }) {
  const { user, isGuest, promptAuth } = useAuth();

  if (!isGuest && user) {
    return children;
  }

  return (
    <div className="h-full w-full flex items-center justify-center p-6 bg-wellnessBg">
      <motion.div
        initial={{ opacity: 0, scale: 0.96 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.3 }}
        className="max-w-md w-full bg-white border border-borderGreen/60 rounded-3xl p-8 shadow-xl text-center space-y-6"
      >
        <div className="w-16 h-16 bg-lightGreen text-primaryGreen rounded-2xl mx-auto flex items-center justify-center text-3xl shadow-xs">
          <Lock size={30} />
        </div>

        <div className="space-y-2">
          <h2 className="text-2xl font-serif font-bold text-darkGreen">
            Unlock {title}
          </h2>
          <p className="text-sm text-gray-500 leading-relaxed">
            Create a free account to track your mood trends over time, save wellness exercises, and build personalized mental health routines.
          </p>
        </div>

        <div className="space-y-3 pt-2">
          <button
            onClick={() => promptAuth(`Sign up to unlock ${title} and save your progress`, 'signup')}
            className="w-full py-3.5 rounded-xl bg-primaryGreen text-white font-semibold text-sm hover:bg-darkGreen transition-all shadow-md flex items-center justify-center gap-2"
          >
            Create Free Account <ArrowRight size={16} />
          </button>

          <button
            onClick={() => promptAuth(`Log in to access your saved ${title}`, 'login')}
            className="w-full py-3 rounded-xl border border-gray-200 text-gray-700 font-medium text-sm hover:bg-gray-50 transition-colors"
          >
            Log In to Existing Account
          </button>

          {setActivePage && (
            <button
              onClick={() => setActivePage('chat')}
              className="inline-flex items-center gap-1.5 text-xs text-primaryGreen hover:underline font-medium pt-2"
            >
              <MessageSquare size={14} /> Back to Guest Chat
            </button>
          )}
        </div>
      </motion.div>
    </div>
  );
}
