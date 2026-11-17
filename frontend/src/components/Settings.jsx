import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { 
  User, ShieldAlert, AlertTriangle, Save, Loader2, Check, Shield, Mail 
} from 'lucide-react';
import { authAPI } from '../services/api';
import { useAuth } from '../context/AuthContext';

export default function Settings({ onLogout }) {
  const { user, setUser } = useAuth();
  const [name, setName] = useState(user?.name || '');
  const [age, setAge] = useState(user?.age || 20);
  const [occupation, setOccupation] = useState(user?.occupation || '');
  
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [message, setMessage] = useState(null);

  const handleSave = async (e) => {
    e.preventDefault();
    if (!name.trim()) {
      setMessage({ type: 'error', text: 'Name cannot be empty.' });
      return;
    }

    setSaving(true);
    setMessage(null);

    try {
      const data = await authAPI.saveProfile({
        name: name.trim(),
        age: parseInt(age),
        occupation: occupation.trim()
      });
      
      if (data.status === 'success') {
        if (setUser) setUser(data.user);
        localStorage.setItem('calmmind_user', JSON.stringify(data.user));
        setMessage({ type: 'success', text: 'Profile updated successfully! 🌿' });
      }
    } catch (err) {
      console.error(err);
      setMessage({ type: 'error', text: 'Failed to update profile.' });
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteAccount = async () => {
    if (!user) return;
    const confirmText = `Are you absolutely sure you want to permanently delete your account? All conversations, planner items, favorites, and mood logs will be erased permanently. This action CANNOT be undone.`;
    
    if (window.confirm(confirmText)) {
      setDeleting(true);
      try {
        try {
          await authAPI.deleteMyData();
        } catch {
          await authAPI.deleteProfile(user.id);
        }
        alert('Your account and all associated data have been permanently erased.');
        if (onLogout) onLogout();
      } catch (err) {
        console.error(err);
        alert('Failed to delete account. Please try again.');
      } finally {
        setDeleting(false);
      }
    }
  };

  return (
    <motion.div 
      initial={{ opacity: 0, y: 15 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4 }}
      className="p-6 md:p-8 space-y-8 max-w-2xl mx-auto overflow-y-auto h-full pb-16"
    >
      <div className="border-b border-borderGreen/50 pb-5">
        <h2 className="text-3xl font-serif font-bold text-darkGreen">Edit Profile</h2>
        <p className="text-gray-500 text-sm">Update your personal details to tune therapist synthesis context.</p>
      </div>

      {/* Edit Profile Form */}
      <div className="bg-white border border-borderGreen/50 rounded-3xl p-6 shadow-xs space-y-4">
        <h3 className="text-sm font-bold uppercase tracking-wider text-accentGreen flex items-center gap-2">
          <User size={16} /> Personal Information
        </h3>

        <form onSubmit={handleSave} className="space-y-4">
          {user?.email && (
            <div className="space-y-1">
              <label className="text-xs font-semibold text-gray-500 uppercase">Account Email</label>
              <div className="relative">
                <Mail size={16} className="absolute left-3.5 top-3 text-gray-400" />
                <input
                  type="text"
                  disabled
                  value={user.email}
                  className="w-full bg-gray-50 border border-borderGreen/40 rounded-xl pl-10 pr-4 py-2.5 text-sm text-gray-500 cursor-not-allowed"
                />
              </div>
            </div>
          )}

          <div className="space-y-1">
            <label className="text-xs font-semibold text-gray-500 uppercase">Full Name</label>
            <input
              type="text" value={name} onChange={(e) => setName(e.target.value)}
              className="w-full bg-wellnessBg border border-borderGreen/60 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:border-primaryGreen text-gray-800"
              placeholder="Full name"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="space-y-1">
              <label className="text-xs font-semibold text-gray-500 uppercase">Age</label>
              <input
                type="number" value={age} onChange={(e) => setAge(parseInt(e.target.value) || 0)}
                className="w-full bg-wellnessBg border border-borderGreen/60 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:border-primaryGreen text-gray-800"
                min="1" max="120"
              />
            </div>

            <div className="space-y-1">
              <label className="text-xs font-semibold text-gray-500 uppercase">Occupation</label>
              <input
                type="text" value={occupation} onChange={(e) => setOccupation(e.target.value)}
                className="w-full bg-wellnessBg border border-borderGreen/60 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:border-primaryGreen text-gray-800"
                placeholder="e.g. Student, Engineer"
              />
            </div>
          </div>

          {message && (
            <div className={`p-3 rounded-xl text-xs flex items-center gap-2 ${
              message.type === 'success' ? 'bg-green-50 text-green-700' : 'bg-red-50 text-red-700'
            }`}>
              {message.type === 'success' ? <Check size={14} /> : <ShieldAlert size={14} />}
              {message.text}
            </div>
          )}

          <button
            type="submit" disabled={saving}
            className="px-6 py-3 rounded-xl bg-primaryGreen text-white font-medium hover:bg-darkGreen transition-all shadow-md flex items-center justify-center gap-2"
          >
            {saving ? <Loader2 size={16} className="animate-spin" /> : <Save size={16} />}
            Save Changes
          </button>
        </form>
      </div>

      {/* Privacy Notice & Data Rights */}
      <div className="bg-emerald-50/40 border border-emerald-200/60 rounded-3xl p-6 space-y-3">
        <h3 className="text-sm font-bold uppercase tracking-wider text-emerald-800 flex items-center gap-2">
          <Shield size={16} /> Privacy & Data Rights
        </h3>
        <p className="text-xs text-gray-600 leading-relaxed">
          CalmMind AI stores your display name, check-in mood logs, and chat reflections strictly to personalize supportive wellness conversations.
          We never sell personal data or retain clinical records. Your session is protected by cryptographic tokens, and you retain the absolute right to purge all data at any moment.
        </p>
      </div>

      {/* Danger Zone */}
      <div className="bg-red-50/30 border border-red-200/50 rounded-3xl p-6 space-y-4">
        <h3 className="text-sm font-bold uppercase tracking-wider text-red-600 flex items-center gap-2">
          <AlertTriangle size={16} /> Danger Zone
        </h3>
        <p className="text-xs text-gray-500 leading-relaxed">
          Once you delete your account, it cannot be restored. All conversations, favorited items, mood logs, and wellness planner targets will be instantly wiped out from the database.
        </p>

        <button
          onClick={handleDeleteAccount}
          disabled={deleting}
          className="px-5 py-2.5 rounded-xl bg-red-600 hover:bg-red-700 text-white font-semibold text-xs transition-all shadow-xs"
        >
          {deleting ? 'Deleting Account...' : 'Delete my account and data'}
        </button>
      </div>
    </motion.div>
  );
}
