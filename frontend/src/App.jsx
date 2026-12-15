import React, { useState, useEffect } from 'react';
import { Loader2, WifiOff } from 'lucide-react';
import { AuthProvider, useAuth } from './context/AuthContext';
import AuthScreen from './components/AuthScreen';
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

function AppContent() {
  const { user, loading, wakingUp, networkStatus, logout } = useAuth();
  const [activePage, setActivePage] = useState('chat');
  const [currentConversationId, setCurrentConversationId] = useState(() => {
    try {
      const saved = localStorage.getItem('calmmind_current_conv');
      return saved ? parseInt(saved, 10) : null;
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
      <div className="h-screen w-screen flex flex-col items-center justify-center bg-wellnessBg text-gray-600 gap-3 select-none p-6 text-center">
        <Loader2 className="animate-spin text-primaryGreen" size={38} />
        <p className="text-sm font-semibold text-darkGreen">Starting CalmMind AI...</p>
        {wakingUp && (
          <p className="text-xs text-gray-500 max-w-xs">
            Server is waking up, please wait a moment while we reconnect securely...
          </p>
        )}
      </div>
    );
  }

  // Require login / signup / temporary demo account
  if (!user) {
    return <AuthScreen />;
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
        return <Planner user={user} setRefreshTrigger={setRefreshTrigger} />;
      case 'tracker':
        return <MoodTracker user={user} setActivePage={setActivePage} />;
      case 'exercises':
        return <Exercises />;
      case 'prediction':
        return <Prediction user={user} />;
      case 'favorites':
        return <Favorites />;
      case 'profile':
        return <Settings user={user} onLogout={logout} />;
      case 'export':
        return <ExportData user={user} />;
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
    <div className="h-screen w-screen flex flex-col md:flex-row overflow-hidden bg-wellnessBg relative">
      <Sidebar
        activePage={activePage}
        setActivePage={setActivePage}
        currentConversationId={currentConversationId}
        setCurrentConversationId={setCurrentConversationId}
        refreshTrigger={refreshTrigger}
        setRefreshTrigger={setRefreshTrigger}
      />

      {/* Content Canvas */}
      <main className="flex-1 h-full overflow-hidden relative">{renderActivePage()}</main>

      {/* Global "Reconnecting..." Toast on Network / Proxy Failures */}
      {networkStatus === 'reconnecting' && (
        <div className="fixed bottom-4 right-4 z-50 bg-amber-900 text-white px-4 py-2.5 rounded-2xl shadow-lg text-xs font-semibold flex items-center gap-2 animate-pulse">
          <WifiOff size={14} />
          <span>Reconnecting...</span>
        </div>
      )}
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
