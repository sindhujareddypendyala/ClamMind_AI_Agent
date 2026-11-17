import React, { useState, useEffect } from 'react';
import { Loader2 } from 'lucide-react';
import { AuthProvider, useAuth } from './context/AuthContext';
import Sidebar from './components/Sidebar';
import ChatArea from './components/ChatArea';
import Dashboard from './components/Dashboard';
import MoodTracker from './components/MoodTracker';
import Planner from './components/Planner';
import Exercises from './components/Exercises';
import Prediction from './components/Prediction';
import Favorites from './components/Favorites';
import Settings from './components/Settings';
import ExportData from './components/ExportData';
import ProtectedRoute from './components/ProtectedRoute';
import AuthModal from './components/AuthModal';

function AppContent() {
  const { user, loading, logout } = useAuth();
  const [activePage, setActivePage] = useState('chat');
  const [currentConversationId, setCurrentConversationId] = useState(() => {
    try {
      const saved = localStorage.getItem('calmmind_current_conv');
      return saved ? parseInt(saved) : null;
    } catch {
      return null;
    }
  });
  const [refreshTrigger, setRefreshTrigger] = useState(0);

  useEffect(() => {
    if (currentConversationId) {
      localStorage.setItem('calmmind_current_conv', String(currentConversationId));
    } else {
      localStorage.removeItem('calmmind_current_conv');
    }
  }, [currentConversationId]);

  if (loading) {
    return (
      <div className="h-screen w-screen flex flex-col items-center justify-center bg-wellnessBg text-gray-500 gap-3 select-none">
        <Loader2 className="animate-spin text-primaryGreen" size={36} />
        <p className="text-sm font-medium">Starting CalmMind AI...</p>
      </div>
    );
  }

  const renderActivePage = () => {
    switch (activePage) {
      case 'chat':
        return (
          <ChatArea 
            user={user} 
            currentConversationId={currentConversationId}
            setCurrentConversationId={setCurrentConversationId}
            setRefreshTrigger={setRefreshTrigger}
            setActivePage={setActivePage}
          />
        );
      case 'planner':
        return (
          <ProtectedRoute title="Wellness Planner" setActivePage={setActivePage}>
            <Planner user={user} setRefreshTrigger={setRefreshTrigger} />
          </ProtectedRoute>
        );
      case 'tracker':
        return (
          <ProtectedRoute title="Mood Tracker" setActivePage={setActivePage}>
            <MoodTracker user={user} setActivePage={setActivePage} />
          </ProtectedRoute>
        );
      case 'exercises':
        return (
          <ProtectedRoute title="Wellness Exercises" setActivePage={setActivePage}>
            <Exercises />
          </ProtectedRoute>
        );
      case 'prediction':
        return (
          <ProtectedRoute title="Mood Prediction" setActivePage={setActivePage}>
            <Prediction user={user} />
          </ProtectedRoute>
        );
      case 'favorites':
        return (
          <ProtectedRoute title="Favorites" setActivePage={setActivePage}>
            <Favorites />
          </ProtectedRoute>
        );
      case 'profile':
        return (
          <ProtectedRoute title="Edit Profile" setActivePage={setActivePage}>
            <Settings user={user} onLogout={logout} />
          </ProtectedRoute>
        );
      case 'export':
        return (
          <ProtectedRoute title="Export Data" setActivePage={setActivePage}>
            <ExportData user={user} />
          </ProtectedRoute>
        );
      default:
        return (
          <Dashboard 
            user={user} 
            setActivePage={setActivePage} 
            setRefreshTrigger={setRefreshTrigger}
          />
        );
    }
  };

  return (
    <div className="h-screen w-screen flex flex-col md:flex-row overflow-hidden bg-wellnessBg">
      <Sidebar 
        activePage={activePage} 
        setActivePage={setActivePage}
        currentConversationId={currentConversationId}
        setCurrentConversationId={setCurrentConversationId}
        refreshTrigger={refreshTrigger}
        setRefreshTrigger={setRefreshTrigger}
      />
      
      {/* Content Canvas */}
      <main className="flex-1 h-full overflow-hidden relative">
        {renderActivePage()}
      </main>

      {/* Auth Modal (Log in, Sign up, Forgot password, Import guest chat) */}
      <AuthModal 
        onImportComplete={(convId) => {
          setCurrentConversationId(convId);
          setActivePage('chat');
          setRefreshTrigger(prev => prev + 1);
        }}
      />
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
}
