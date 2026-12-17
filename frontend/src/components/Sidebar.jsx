import React, { useState, useEffect } from 'react';
import {
  MessageSquare,
  Calendar,
  LineChart,
  Wind,
  Sparkles,
  Star,
  User,
  Download,
  LogOut,
  Plus,
  Trash2,
  Edit2,
  Pin,
  Check,
  X,
  Menu,
  Loader2,
  AlertCircle,
} from 'lucide-react';
import { chatAPI } from '../services/api';
import { useAuth } from '../context/AuthContext';

const PAGE_SIZE = 20;

export default function Sidebar({
  activePage,
  setActivePage,
  currentConversationId,
  setCurrentConversationId,
  refreshTrigger,
  setRefreshTrigger,
}) {
  const { user, logout } = useAuth();
  const [conversations, setConversations] = useState([]);
  const [hasMore, setHasMore] = useState(false);
  const [loadingList, setLoadingList] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [listError, setListError] = useState('');
  const [editingId, setEditingId] = useState(null);
  const [editTitle, setEditTitle] = useState('');
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    if (user) {
      fetchConversations(true);
    } else {
      setConversations([]);
      setHasMore(false);
    }
  }, [user, refreshTrigger]);

  const fetchConversations = async (reset = true) => {
    const offset = reset ? 0 : conversations.length;
    try {
      if (reset) {
        setLoadingList(true);
      } else {
        setLoadingMore(true);
      }
      setListError('');
      const { sessions, hasMore: more } = await chatAPI.getConversations(PAGE_SIZE, offset);
      if (reset) {
        setConversations(sessions);
      } else {
        setConversations((prev) => {
          const existingIds = new Set(prev.map((c) => c.id));
          const merged = [...prev];
          sessions.forEach((s) => {
            if (!existingIds.has(s.id)) merged.push(s);
          });
          return merged;
        });
      }
      setHasMore(more);
    } catch (err) {
      console.error('Error fetching conversations:', err);
      setListError('Could not load chat history.');
    } finally {
      setLoadingList(false);
      setLoadingMore(false);
    }
  };

  const handleNewChat = async () => {
    try {
      const data = await chatAPI.createConversation();
      if (data.status === 'success') {
        setCurrentConversationId(data.conversation.id);
        setActivePage('chat');
        setRefreshTrigger((prev) => prev + 1);
        setMobileOpen(false);
      }
    } catch (err) {
      console.error('Error creating conversation:', err);
      setListError('Could not start a new chat. Please try again.');
    }
  };

  const handleDelete = async (id, e) => {
    e.stopPropagation();
    if (window.confirm('Delete this conversation?')) {
      try {
        await chatAPI.deleteConversation(id);
        if (currentConversationId === id) {
          setCurrentConversationId(null);
        }
        setRefreshTrigger((prev) => prev + 1);
      } catch (err) {
        console.error('Error deleting conversation:', err);
        setListError('Could not delete conversation.');
      }
    }
  };

  const handlePin = async (id, e) => {
    e.stopPropagation();
    try {
      await chatAPI.pinConversation(id);
      setRefreshTrigger((prev) => prev + 1);
    } catch (err) {
      console.error('Error pinning conversation:', err);
      setListError('Could not update pin status.');
    }
  };

  const startRename = (conv, e) => {
    e.stopPropagation();
    setEditingId(conv.id);
    setEditTitle(conv.title);
  };

  const saveRename = async (id, e) => {
    e.stopPropagation();
    if (!editTitle.trim()) return;
    try {
      await chatAPI.renameConversation(id, editTitle.trim());
      setEditingId(null);
      setRefreshTrigger((prev) => prev + 1);
    } catch (err) {
      console.error('Error renaming conversation:', err);
      setListError('Could not rename conversation.');
    }
  };

  const getGroupedConversations = () => {
    const pinned = conversations.filter((c) => c.pinned === 1);
    const unpinned = conversations.filter((c) => c.pinned !== 1);

    const groups = {
      Today: [],
      Yesterday: [],
      Earlier: [],
    };

    const today = new Date();
    today.setHours(0, 0, 0, 0);

    const yesterday = new Date(today);
    yesterday.setDate(yesterday.getDate() - 1);

    unpinned.forEach((conv) => {
      const dateStr = (conv.created_at || '').replace(' ', 'T');
      const convDate = new Date(dateStr);
      if (!isNaN(convDate.getTime())) {
        if (convDate >= today) {
          groups.Today.push(conv);
        } else if (convDate >= yesterday) {
          groups.Yesterday.push(conv);
        } else {
          groups.Earlier.push(conv);
        }
      } else {
        groups.Earlier.push(conv);
      }
    });

    return { pinned, groups };
  };

  const { pinned, groups } = getGroupedConversations();

  const handleSelectConv = (id) => {
    setCurrentConversationId(id);
    setActivePage('chat');
    setMobileOpen(false);
  };

  const navItems = [
    { id: 'chat', label: 'AI Companion', icon: MessageSquare },
    { id: 'planner', label: 'Wellness Planner', icon: Calendar },
    { id: 'tracker', label: 'Mood Tracker', icon: LineChart },
    { id: 'exercises', label: 'Wellness Exercises', icon: Wind },
    { id: 'prediction', label: 'Mood Prediction', icon: Sparkles },
    { id: 'favorites', label: 'Favorites', icon: Star },
  ];

  const handleNavClick = (item) => {
    setActivePage(item.id);
    setMobileOpen(false);
  };

  const sidebarContent = (
    <div className="flex flex-col h-full bg-wellnessBg border-r border-borderGreen text-gray-800 select-none">
      {/* Brand Header */}
      <div className="p-6 pb-4 border-b border-borderGreen/50">
        <div className="flex items-center justify-between gap-2">
          <h1 className="text-2xl font-serif font-bold text-primaryGreen flex items-center gap-2">
            <span>🌿</span> CalmMind AI
          </h1>
          {user?.is_guest && (
            <span className="px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 text-[10px] font-bold">
              Demo 24h
            </span>
          )}
        </div>
        <p className="text-xs text-accentGreen mt-1 font-medium truncate">
          Welcome back, {user?.name || 'Friend'} 👋
        </p>
      </div>

      {/* Action Area */}
      <div className="px-4 py-3">
        <button
          onClick={handleNewChat}
          className="flex items-center justify-center gap-2 w-full py-3 rounded-xl bg-primaryGreen text-white font-medium hover:bg-darkGreen transition-all duration-200 shadow-sm"
        >
          <Plus size={18} /> New Chat
        </button>
      </div>

      {/* Navigation List */}
      <div className="flex-1 overflow-y-auto px-3 py-2 space-y-6">
        <div className="space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = activePage === item.id;
            return (
              <button
                key={item.id}
                onClick={() => handleNavClick(item)}
                className={`flex items-center gap-3 w-full px-3 py-2.5 rounded-xl text-sm font-medium transition-all ${
                  active
                    ? 'bg-lightGreen text-primaryGreen'
                    : 'text-gray-600 hover:bg-lightGreen/50 hover:text-darkGreen'
                }`}
              >
                <Icon size={18} className={active ? 'text-primaryGreen' : 'text-gray-400'} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </div>

        {/* History Section */}
        <div>
          <h3 className="px-3 text-xs font-bold uppercase tracking-wider text-accentGreen mb-2">
            History
          </h3>

          {loadingList ? (
            <div className="flex items-center gap-2 px-3 py-2 text-xs text-gray-400">
              <Loader2 size={14} className="animate-spin text-primaryGreen" />
              <span>Loading history...</span>
            </div>
          ) : listError ? (
            <div className="mx-2 p-2.5 rounded-xl bg-red-50 text-red-600 text-[11px] flex items-center justify-between gap-2">
              <span className="flex items-center gap-1">
                <AlertCircle size={12} /> {listError}
              </span>
              <button
                onClick={() => fetchConversations(true)}
                className="underline font-semibold shrink-0"
              >
                Retry
              </button>
            </div>
          ) : (
            <>
              {pinned.length > 0 && (
                <div className="mb-4">
                  <p className="px-3 text-[10px] font-semibold text-gray-400 mb-1">📌 Pinned</p>
                  <div className="space-y-0.5">{pinned.map((conv) => renderHistoryItem(conv))}</div>
                </div>
              )}

              {Object.entries(groups).map(([groupName, items]) => {
                if (items.length === 0) return null;
                return (
                  <div key={groupName} className="mb-4">
                    <p className="px-3 text-[10px] font-semibold text-gray-400 mb-1">{groupName}</p>
                    <div className="space-y-0.5">{items.map((conv) => renderHistoryItem(conv))}</div>
                  </div>
                );
              })}

              {conversations.length === 0 && (
                <p className="px-3 text-xs text-gray-400 italic">No conversations yet.</p>
              )}

              {hasMore && (
                <button
                  onClick={() => fetchConversations(false)}
                  disabled={loadingMore}
                  className="w-full mt-2 py-2 px-3 rounded-xl border border-borderGreen/60 bg-white/70 hover:bg-lightGreen/40 text-xs font-semibold text-primaryGreen transition-colors flex items-center justify-center gap-1.5"
                >
                  {loadingMore ? <Loader2 size={12} className="animate-spin" /> : null}
                  {loadingMore ? 'Loading...' : 'Load earlier chats'}
                </button>
              )}
            </>
          )}
        </div>
      </div>

      {/* Settings & Footer Profile */}
      <div className="p-4 border-t border-borderGreen/50 bg-white/40 space-y-1">
        <button
          onClick={() => {
            setActivePage('profile');
            setMobileOpen(false);
          }}
          className={`flex items-center gap-3 w-full px-3 py-2 rounded-xl text-sm font-medium transition-all ${
            activePage === 'profile'
              ? 'bg-lightGreen text-primaryGreen'
              : 'text-gray-600 hover:bg-lightGreen/50'
          }`}
        >
          <User size={18} className="text-gray-400" />
          Edit Profile
        </button>
        <button
          onClick={() => {
            setActivePage('export');
            setMobileOpen(false);
          }}
          className={`flex items-center gap-3 w-full px-3 py-2 rounded-xl text-sm font-medium transition-all ${
            activePage === 'export'
              ? 'bg-lightGreen text-primaryGreen'
              : 'text-gray-600 hover:bg-lightGreen/50'
          }`}
        >
          <Download size={18} className="text-gray-400" />
          Export Data
        </button>
        <button
          onClick={logout}
          className="flex items-center gap-3 w-full px-3 py-2 rounded-xl text-sm font-medium text-red-600 hover:bg-red-50/50 transition-all"
        >
          <LogOut size={18} className="text-red-500" />
          Logout
        </button>

        <div className="mt-2 pt-2 border-t border-borderGreen/40 text-[10px] text-gray-500 leading-tight select-none">
          <p className="font-semibold text-gray-600">Crisis Support (24/7):</p>
          <p className="mt-0.5">
            Tele-MANAS:{' '}
            <a href="tel:14416" className="text-primaryGreen font-bold underline">
              14416
            </a>
          </p>
          <p>
            Emergency:{' '}
            <a href="tel:112" className="text-primaryGreen font-bold underline">
              112
            </a>
          </p>
        </div>
      </div>
    </div>
  );

  function renderHistoryItem(conv) {
    const isActive = activePage === 'chat' && currentConversationId === conv.id;
    const isEditing = editingId === conv.id;

    return (
      <div
        key={conv.id}
        onClick={() => !isEditing && handleSelectConv(conv.id)}
        className={`group relative flex items-center justify-between px-3 py-2 rounded-xl text-xs font-medium cursor-pointer transition-all ${
          isActive
            ? 'bg-lightGreen text-primaryGreen'
            : 'text-gray-600 hover:bg-lightGreen/40 hover:text-darkGreen'
        }`}
      >
        {isEditing ? (
          <div className="flex items-center gap-1 w-full mr-8">
            <input
              type="text"
              value={editTitle}
              onChange={(e) => setEditTitle(e.target.value)}
              className="bg-white border border-borderGreen rounded px-1.5 py-0.5 text-xs w-full focus:outline-none focus:border-primaryGreen text-gray-800"
              onClick={(e) => e.stopPropagation()}
            />
            <button
              onClick={(e) => saveRename(conv.id, e)}
              className="text-primaryGreen p-0.5 hover:bg-white rounded"
            >
              <Check size={14} />
            </button>
            <button
              onClick={(e) => {
                e.stopPropagation();
                setEditingId(null);
              }}
              className="text-red-500 p-0.5 hover:bg-white rounded"
            >
              <X size={14} />
            </button>
          </div>
        ) : (
          <div className="truncate pr-16 select-none font-normal">💬 {conv.title}</div>
        )}

        {!isEditing && (
          <div className="absolute right-2 top-1.5 flex md:hidden md:group-hover:flex items-center gap-0.5 bg-wellnessBg/95 p-0.5 rounded shadow-xs">
            <button
              onClick={(e) => handlePin(conv.id, e)}
              className={`p-0.5 rounded hover:bg-lightGreen/80 ${
                conv.pinned === 1 ? 'text-primaryGreen' : 'text-gray-400'
              }`}
              title={conv.pinned === 1 ? 'Unpin conversation' : 'Pin conversation'}
            >
              <Pin size={12} className={conv.pinned === 1 ? 'fill-current' : ''} />
            </button>
            <button
              onClick={(e) => startRename(conv, e)}
              className="p-0.5 rounded text-gray-400 hover:text-darkGreen hover:bg-lightGreen/80"
              title="Rename"
            >
              <Edit2 size={12} />
            </button>
            <button
              onClick={(e) => handleDelete(conv.id, e)}
              className="p-0.5 rounded text-gray-400 hover:text-red-500 hover:bg-red-50"
              title="Delete"
            >
              <Trash2 size={12} />
            </button>
          </div>
        )}
      </div>
    );
  }

  return (
    <>
      {/* Mobile Header */}
      <div className="md:hidden flex items-center justify-between bg-wellnessBg border-b border-borderGreen p-4 w-full sticky top-0 z-40">
        <h1 className="text-xl font-serif font-bold text-primaryGreen flex items-center gap-2">
          <span>🌿</span> CalmMind AI
        </h1>
        <button
          onClick={() => setMobileOpen(!mobileOpen)}
          className="p-2 rounded-xl border border-borderGreen/50 text-gray-600 bg-white/80"
        >
          <Menu size={20} />
        </button>
      </div>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="md:hidden fixed inset-0 z-40 flex">
          <div
            className="fixed inset-0 bg-black/30 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative w-72 h-full z-10 shadow-2xl">{sidebarContent}</div>
        </div>
      )}

      {/* Desktop Sidebar */}
      <div className="hidden md:block w-72 h-screen flex-shrink-0">{sidebarContent}</div>
    </>
  );
}
