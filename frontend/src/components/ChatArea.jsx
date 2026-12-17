import React, { useState, useEffect, useRef } from 'react';
import { motion } from 'framer-motion';
import {
  Send,
  Mic,
  Volume2,
  VolumeX,
  Sparkles,
  AlertCircle,
  Loader2,
  Copy,
  Bookmark,
  BookmarkCheck,
  PhoneCall,
} from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { chatAPI, voiceAPI, favoritesAPI, plansAPI } from '../services/api';
import VoiceModal from './VoiceModal';

export default function ChatArea({
  user,
  currentConversationId,
  setCurrentConversationId,
  setRefreshTrigger,
  setActivePage,
}) {
  const [messages, setMessages] = useState([]);
  const [inputText, setInputText] = useState('');
  const [loading, setLoading] = useState(false);
  const [fetchError, setFetchError] = useState('');
  const [sending, setSending] = useState(false);
  const [isVoiceOpen, setIsVoiceOpen] = useState(false);
  const [ttsLoadingId, setTtsLoadingId] = useState(null);
  const [playingMessageId, setPlayingMessageId] = useState(null);
  const [favorites, setFavorites] = useState([]);
  const [latestRecommendation, setLatestRecommendation] = useState(null);
  const [latestStage, setLatestStage] = useState(null);
  const [crisisActive, setCrisisActive] = useState(false);
  const [openingPlan, setOpeningPlan] = useState(false);

  const audioRef = useRef(null);
  const bottomRef = useRef(null);
  const inputRef = useRef(null);

  // Load persisted messages when active conversation changes
  useEffect(() => {
    setLatestRecommendation(null);
    setLatestStage(null);
    setCrisisActive(false);
    setFetchError('');
    if (currentConversationId) {
      fetchMessages();
    } else {
      setMessages([]);
    }
  }, [currentConversationId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

  useEffect(() => {
    if (user) {
      fetchFavorites();
    }
  }, [user]);

  const fetchMessages = async () => {
    if (!currentConversationId) return;
    try {
      setLoading(true);
      setFetchError('');
      const data = await chatAPI.getMessages(currentConversationId);
      setMessages(Array.isArray(data) ? data : []);
      if (Array.isArray(data) && data.some((m) => m.role === 'assistant' && m.content?.includes('14416'))) {
        setCrisisActive(true);
      }
    } catch (err) {
      console.error('Error fetching messages:', err);
      setFetchError('Could not load conversation history. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const fetchFavorites = async () => {
    try {
      const data = await favoritesAPI.getFavorites();
      setFavorites(Array.isArray(data) ? data : []);
    } catch (err) {
      console.error('Error fetching favorites:', err);
    }
  };

  const handleStartChat = async () => {
    try {
      setLoading(true);
      const data = await chatAPI.createConversation('New Chat');
      if (data.status === 'success') {
        setCurrentConversationId(data.conversation.id);
        setRefreshTrigger((prev) => prev + 1);
      }
    } catch (err) {
      console.error('Error starting chat:', err);
    } finally {
      setLoading(false);
    }
  };

  const streamResponseText = (fullText) => {
    return new Promise((resolve) => {
      let currentText = '';
      const words = fullText.split(' ');
      let wordIndex = 0;
      const tempId = `streaming_${Date.now()}`;

      setMessages((prev) => [...prev, { id: tempId, role: 'assistant', content: '' }]);

      const interval = setInterval(() => {
        if (wordIndex < words.length) {
          currentText += (wordIndex === 0 ? '' : ' ') + words[wordIndex];
          setMessages((prev) =>
            prev.map((m) => (m.id === tempId ? { ...m, content: currentText } : m))
          );
          wordIndex++;
        } else {
          clearInterval(interval);
          resolve();
        }
      }, 30);
    });
  };

  const handleSend = async (textToSend = inputText) => {
    const text = textToSend.trim();
    if (!text || sending) return;

    setInputText('');
    setSending(true);
    setLatestRecommendation(null);
    setLatestStage(null);

    const userMsg = {
      id: Date.now(),
      role: 'user',
      content: text,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, userMsg]);

    try {
      const data = await chatAPI.sendMessage(currentConversationId, text);
      const resObj = data?.response;
      if (!resObj) throw new Error('Invalid server response');

      const convId = data.conversation_id || currentConversationId;
      if (convId && !currentConversationId) {
        setCurrentConversationId(convId);
      }

      if (resObj.is_crisis) {
        setCrisisActive(true);
      }

      const stage = resObj.stage || data.stage || null;
      if (!resObj.blocked && !resObj.is_crisis && !resObj.llm_error) {
        setLatestStage(stage);
      }

      // Only show CalmMind Recommended Support buttons when API response says stage == "support"
      if (stage === 'support' && !resObj.blocked && !resObj.is_crisis && !resObj.llm_error && (resObj.exercises || resObj.plan)) {
        setLatestRecommendation({
          emotion: resObj.emotion,
          exercises: resObj.exercises,
          plan: resObj.plan,
        });
      }

      setSending(false);

      if (resObj.llm_error) {
        setMessages((prev) => [
          ...prev,
          {
            id: Date.now() + 2,
            role: 'system',
            content: resObj.content || "I'm having trouble connecting, please try again.",
          },
        ]);
      } else {
        await streamResponseText(resObj.content);
        if (convId) {
          const updated = await chatAPI.getMessages(convId);
          if (Array.isArray(updated) && updated.length > 0) {
            setMessages(updated);
          }
        }
      }
      setRefreshTrigger((prev) => prev + 1);
    } catch (err) {
      console.error('Error sending message:', err);
      setSending(false);
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now() + 1,
          role: 'system',
          content: "I'm having trouble connecting right now. Please check your connection and try again.",
        },
      ]);
    }
  };

  const handleTranscription = (transcript) => {
    if (transcript && transcript.trim()) {
      setInputText(transcript);
      inputRef.current?.focus();
    }
  };

  const handleCopyText = (content) => {
    navigator.clipboard.writeText(content);
  };

  const toggleFavorite = async (message) => {
    const isFav = favorites.find((f) => f.content === message.content);
    try {
      if (isFav) {
        await favoritesAPI.deleteFavorite(isFav.id);
      } else {
        await favoritesAPI.addFavorite('response', message.content);
      }
      fetchFavorites();
    } catch (err) {
      console.error('Error toggling favorite:', err);
    }
  };

  const handleTTS = async (message) => {
    if (playingMessageId === message.id) {
      if (audioRef.current) {
        audioRef.current.pause();
        setPlayingMessageId(null);
      }
      return;
    }

    try {
      setTtsLoadingId(message.id);
      const audioBlob = await voiceAPI.textToSpeech(message.content);
      const audioUrl = URL.createObjectURL(audioBlob);

      if (audioRef.current) {
        audioRef.current.pause();
      }

      const audio = new Audio(audioUrl);
      audioRef.current = audio;
      audio.onended = () => setPlayingMessageId(null);
      setPlayingMessageId(message.id);
      audio.play();
    } catch (err) {
      console.error('TTS Error:', err);
    } finally {
      setTtsLoadingId(null);
    }
  };

  const isFavorite = (content) => favorites.some((f) => f.content === content);

  const openRecommendedPlan = async (planTitle) => {
    if (openingPlan) return;
    setOpeningPlan(true);
    try {
      const existing = await plansAPI.getPlans();
      const hasActive = Array.isArray(existing) && existing.some(
        (p) => p.completed === 0 && (p.title || '').toLowerCase() === planTitle.toLowerCase()
      );
      if (!hasActive) {
        await plansAPI.generatePlan(planTitle);
        setRefreshTrigger((prev) => prev + 1);
      }
      sessionStorage.setItem('highlight_plan_title', planTitle);
      setActivePage('planner');
    } catch (err) {
      console.error('Failed to open recommended plan:', err);
      setActivePage('planner');
    } finally {
      setOpeningPlan(false);
    }
  };

  const openExerciseByName = (exerciseName = '') => {
    const lower = exerciseName.toLowerCase();
    if (lower.includes('pmr') || lower.includes('muscle')) {
      sessionStorage.setItem('active_exercise_tab', 'pmr');
    } else if (lower.includes('gratitude') || lower.includes('confidence')) {
      sessionStorage.setItem('active_exercise_tab', 'gratitude');
    } else if (lower.includes('grounding') || lower.includes('body')) {
      sessionStorage.setItem('active_exercise_tab', 'bodyscan');
    } else {
      sessionStorage.setItem('active_exercise_tab', 'breathing');
      sessionStorage.setItem('auto_start_breathing', 'true');
    }
    setActivePage('exercises');
  };

  const renderRecommendationButtons = () => {
    if (!latestRecommendation) return null;
    const { emotion, exercises, plan } = latestRecommendation;
    const buttons = [];

    // 1. Breathing Exercise button
    const breathingLabel = exercises?.breathing || 'Box Breathing';
    buttons.push({
      label: `🌬 Start ${breathingLabel}`,
      action: () => {
        sessionStorage.setItem('active_exercise_tab', 'breathing');
        sessionStorage.setItem('auto_start_breathing', 'true');
        setActivePage('exercises');
      },
    });

    // 2. Wellness Exercise (PMR / Grounding / Gratitude)
    if (emotion === 'sadness' || emotion === 'sad' || emotion === 'lonely') {
      buttons.push({
        label: '🧘 Start Gratitude Exercise',
        action: () => openExerciseByName('gratitude'),
      });
    } else if (exercises?.wellness) {
      buttons.push({
        label: `🧘 Start ${exercises.wellness}`,
        action: () => openExerciseByName(exercises.wellness),
      });
    }

    // 3. Matching Wellness Plan (creates/ensures plan in DB then navigates to Planner)
    const targetPlan = plan || 'Stress Recovery Plan';
    buttons.push({
      label: openingPlan ? `⏳ Opening ${targetPlan}...` : `📋 Open ${targetPlan}`,
      action: () => openRecommendedPlan(targetPlan),
    });

    // 4. Continue Conversation (focuses input box)
    buttons.push({
      label: '💚 Continue Conversation',
      action: () => {
        setLatestRecommendation(null);
        setTimeout(() => inputRef.current?.focus(), 50);
      },
    });

    return buttons.map((btn, idx) => (
      <button
        key={idx}
        type="button"
        disabled={openingPlan}
        onClick={btn.action}
        className="px-4 py-2 text-xs font-semibold rounded-xl bg-white border border-borderGreen/50 text-darkGreen hover:bg-primaryGreen hover:text-white hover:border-primaryGreen transition-all shadow-xs flex items-center gap-1.5 disabled:opacity-60"
      >
        {btn.label}
      </button>
    ));
  };

  // Hero view when no active conversation is selected
  if (!currentConversationId) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center p-6 md:p-12 bg-wellnessBg overflow-y-auto h-full select-none">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6 }}
          className="w-full max-w-5xl grid grid-cols-1 lg:grid-cols-12 gap-12 items-center"
        >
          <div className="lg:col-span-7 space-y-6 text-left">
            <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-lightGreen border border-borderGreen/50 text-primaryGreen text-xs font-semibold">
              🧠 CalmMind AI
            </div>
            <h1 className="text-4xl md:text-5xl font-serif text-darkGreen font-extrabold leading-tight">
              Your Personal Mental Wellness Companion
            </h1>
            <p className="text-gray-600 text-sm md:text-base leading-relaxed">
              CalmMind AI helps you manage stress, anxiety, overthinking, emotional wellness, motivation, and daily wellbeing through context-aware conversations and personalized recommendations.
            </p>

            <div className="grid grid-cols-2 gap-3 text-sm text-gray-700 font-medium">
              <div className="flex items-center gap-2">🟢 Manage Stress</div>
              <div className="flex items-center gap-2">🟢 Relieve Anxiety</div>
              <div className="flex items-center gap-2">🟢 Stop Overthinking</div>
              <div className="flex items-center gap-2">🟢 Emotional Guidance</div>
              <div className="flex items-center gap-2">🟢 High Motivation</div>
              <div className="flex items-center gap-2">🟢 Daily Wellbeing</div>
            </div>

            <div className="pt-4">
              <button
                onClick={handleStartChat}
                className="inline-flex items-center justify-center gap-2.5 px-8 py-4 rounded-2xl bg-primaryGreen text-white text-base font-semibold hover:bg-darkGreen transition-all shadow-lg hover:shadow-xl hover:translate-y-[-1px]"
              >
                🚀 Start Chat
              </button>
            </div>
          </div>

          <div className="lg:col-span-5 flex justify-center">
            <motion.div
              animate={{ y: [0, -10, 0] }}
              transition={{ repeat: Infinity, duration: 5, ease: 'easeInOut' }}
              className="relative w-72 h-72 md:w-80 md:h-80 rounded-3xl bg-white border border-borderGreen/60 p-6 flex flex-col items-center justify-center text-center shadow-xl overflow-hidden"
            >
              <div className="absolute inset-0 bg-gradient-to-tr from-lightGreen/50 to-white -z-10" />
              <span className="text-6xl mb-4 z-10">🌿</span>
              <h3 className="text-xl font-serif text-darkGreen font-bold z-10">Mindful Awareness</h3>
              <p className="text-xs text-gray-500 max-w-[200px] mt-2 leading-relaxed z-10">
                A calm workspace designed to help you breathe, record your moods, and reflect safely.
              </p>
            </motion.div>
          </div>
        </motion.div>
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col h-full bg-white relative">
      {/* Chat header */}
      <div className="px-6 py-4 border-b border-borderGreen/40 flex items-center justify-between bg-wellnessBg/60 backdrop-blur-md">
        <div>
          <h2 className="text-sm font-bold text-darkGreen uppercase tracking-wider flex items-center gap-1.5">
            <Sparkles size={14} className="text-primaryGreen" /> AI Wellness Companion
          </h2>
          <p className="text-xs text-gray-400">Multi-agent empathetic support active</p>
        </div>
      </div>

      {/* Persistent Safety & Medical Disclaimer Banner */}
      <div className="bg-amber-50/90 border-b border-amber-200/70 px-4 py-2 text-[11px] text-amber-900 flex items-center justify-between gap-2 shadow-xs">
        <div className="flex items-center gap-1.5 leading-snug">
          <span className="font-semibold text-amber-800">⚠️ Disclaimer:</span>
          <span>
            CalmMind AI is for emotional wellness only, not medical care. If in crisis, call{' '}
            <strong>Tele-MANAS (14416)</strong> or <strong>112</strong> immediately.
          </span>
        </div>
        <a
          href="tel:14416"
          className="shrink-0 font-bold bg-amber-700 text-white px-2.5 py-0.5 rounded-full hover:bg-amber-800 transition-colors text-[10px]"
        >
          Call 14416
        </a>
      </div>

      {/* High-Visibility Crisis Intervention Banner when crisis detected */}
      {crisisActive && (
        <div className="bg-red-50 border-b-2 border-red-300 px-5 py-3 text-xs text-red-900 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start gap-2">
            <PhoneCall size={18} className="text-red-600 shrink-0 mt-0.5" />
            <div>
              <p className="font-bold text-red-800">Immediate Crisis Support Is Available 24/7</p>
              <p className="text-[11px] text-red-700 mt-0.5">
                You are not alone. Free, confidential trained counselors are available right now at Tele-MANAS (14416) and Emergency (112).
              </p>
            </div>
          </div>
          <div className="flex gap-2 shrink-0">
            <a
              href="tel:14416"
              className="px-3 py-1.5 rounded-xl bg-red-600 text-white font-bold text-xs hover:bg-red-700 transition-colors"
            >
              Call 14416
            </a>
            <a
              href="tel:112"
              className="px-3 py-1.5 rounded-xl bg-white border border-red-300 text-red-700 font-bold text-xs hover:bg-red-100 transition-colors"
            >
              Emergency 112
            </a>
          </div>
        </div>
      )}

      {/* Messages viewport */}
      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        {loading ? (
          <div className="h-full flex flex-col items-center justify-center text-gray-400 gap-2">
            <Loader2 className="animate-spin text-primaryGreen" size={28} />
            <p className="text-xs">Loading dialogue history...</p>
          </div>
        ) : fetchError ? (
          <div className="h-full flex flex-col items-center justify-center text-center gap-3">
            <AlertCircle size={28} className="text-red-500" />
            <p className="text-xs text-red-600 font-medium">{fetchError}</p>
            <button
              onClick={fetchMessages}
              className="px-4 py-2 rounded-xl bg-primaryGreen text-white text-xs font-semibold hover:bg-darkGreen"
            >
              Retry Loading
            </button>
          </div>
        ) : messages.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center text-gray-400 text-center select-none px-4">
            <span className="text-4xl mb-3">🌿</span>
            <h4 className="text-base font-serif text-darkGreen font-semibold">
              Start your companion session
            </h4>
            <p className="text-xs text-gray-500 max-w-sm mt-1">
              Share what's on your mind or pick a quick starter below.
            </p>
          </div>
        ) : (
          <div className="space-y-6 max-w-3xl mx-auto">
            {messages.map((msg) => {
              const isUser = msg.role === 'user';
              const isSys = msg.role === 'system';

              if (isSys) {
                return (
                  <div key={msg.id} className="flex justify-center">
                    <div className="flex items-center gap-2 bg-red-50 border border-red-200 text-red-700 px-4 py-2.5 rounded-2xl text-xs font-medium">
                      <AlertCircle size={14} className="shrink-0" />
                      <span>{msg.content}</span>
                    </div>
                  </div>
                );
              }

              return (
                <div key={msg.id} className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}>
                  <div className={`flex gap-3 max-w-[85%] ${isUser ? 'flex-row-reverse' : 'flex-row'}`}>
                    <div
                      className={`w-8 h-8 rounded-full flex items-center justify-center text-xs font-semibold shrink-0 ${
                        isUser
                          ? 'bg-primaryGreen text-white'
                          : 'bg-lightGreen text-primaryGreen border border-borderGreen'
                      }`}
                    >
                      {isUser ? 'ME' : 'AI'}
                    </div>

                    <div className="space-y-1">
                      <div
                        className={`px-4 py-3 rounded-2xl shadow-xs text-sm leading-relaxed ${
                          isUser
                            ? 'bg-primaryGreen text-white rounded-tr-none'
                            : 'bg-wellnessBg text-gray-800 border border-borderGreen/50 rounded-tl-none'
                        }`}
                      >
                        {isUser ? (
                          <span className="whitespace-pre-wrap">{msg.content}</span>
                        ) : (
                          <div
                            className="space-y-2
                              [&_p]:leading-relaxed [&_p]:mb-2 [&_p:last-child]:mb-0
                              [&_strong]:font-semibold [&_strong]:text-darkGreen
                              [&_ul]:list-disc [&_ul]:pl-5 [&_ul]:space-y-1 [&_ul]:my-1.5
                              [&_ol]:list-decimal [&_ol]:pl-5 [&_ol]:space-y-1 [&_ol]:my-1.5
                              [&_li]:leading-relaxed
                              [&_blockquote]:border-l-2 [&_blockquote]:border-primaryGreen [&_blockquote]:pl-3 [&_blockquote]:italic [&_blockquote]:text-gray-600
                              [&_code]:bg-white/70 [&_code]:px-1.5 [&_code]:py-0.5 [&_code]:rounded [&_code]:text-xs"
                          >
                            <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content}</ReactMarkdown>
                          </div>
                        )}
                      </div>

                      {!isUser && (
                        <div className="flex items-center gap-3 px-1 text-gray-400 text-xs">
                          <button
                            onClick={() => handleTTS(msg)}
                            className="hover:text-primaryGreen flex items-center gap-0.5"
                            title="Listen to response"
                          >
                            {ttsLoadingId === msg.id ? (
                              <Loader2 size={12} className="animate-spin" />
                            ) : playingMessageId === msg.id ? (
                              <VolumeX size={12} className="text-red-500" />
                            ) : (
                              <Volume2 size={12} />
                            )}
                            <span className="text-[10px]">Speech</span>
                          </button>

                          <button
                            onClick={() => toggleFavorite(msg)}
                            className="hover:text-primaryGreen flex items-center gap-0.5"
                            title="Add to Favorites"
                          >
                            {isFavorite(msg.content) ? (
                              <BookmarkCheck size={12} className="text-primaryGreen" />
                            ) : (
                              <Bookmark size={12} />
                            )}
                            <span className="text-[10px]">Save</span>
                          </button>

                          <button
                            onClick={() => handleCopyText(msg.content)}
                            className="hover:text-primaryGreen text-[10px] flex items-center gap-0.5"
                          >
                            <Copy size={11} /> Copy
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {sending && (
          <div className="space-y-6 max-w-3xl mx-auto">
            <div className="flex justify-start">
              <div className="flex gap-3 max-w-[85%] flex-row">
                <div className="w-8 h-8 rounded-full bg-lightGreen text-primaryGreen border border-borderGreen flex items-center justify-center text-xs font-semibold">
                  AI
                </div>
                <div className="px-4 py-3 rounded-2xl bg-wellnessBg text-gray-800 border border-borderGreen/50 rounded-tl-none flex items-center gap-2">
                  <span className="text-xs text-accentGreen font-semibold animate-pulse">
                    🌿 CalmMind is thinking
                  </span>
                  <div className="flex gap-1 items-center">
                    <span className="w-1 h-1 bg-accentGreen rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                    <span className="w-1 h-1 bg-accentGreen rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                    <span className="w-1 h-1 bg-accentGreen rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {latestStage === 'listen' && !sending && (
          <div className="max-w-3xl mx-auto mt-3 flex flex-wrap gap-2">
            {['Work / Studies', 'Relationships', 'Health', 'Something else'].map((chip) => (
              <button
                key={chip}
                type="button"
                onClick={() => handleSend(chip)}
                className="px-3.5 py-1.5 rounded-full border border-borderGreen/70 bg-wellnessBg text-xs font-medium text-darkGreen hover:bg-lightGreen hover:border-primaryGreen transition-all shadow-xs"
              >
                {chip}
              </button>
            ))}
          </div>
        )}

        {latestRecommendation && latestStage === 'support' && !sending && (
          <div className="max-w-3xl mx-auto mt-4 p-5 rounded-2xl bg-lightGreen/30 border border-borderGreen/40 space-y-3">
            <p className="text-xs font-bold text-accentGreen uppercase tracking-wider flex items-center gap-1.5 select-none">
              <Sparkles size={12} className="text-primaryGreen" /> CalmMind Recommended Support
            </p>
            <div className="flex flex-wrap gap-2">{renderRecommendationButtons()}</div>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Chat input bar */}
      <div className="p-4 border-t border-borderGreen/40 bg-white sticky bottom-0">
        {messages.length === 0 && (
          <div className="max-w-3xl mx-auto flex flex-wrap gap-2 mb-3 justify-center">
            {[
              { text: "😰 I'm Stressed", msg: 'I am feeling stressed and need support.' },
              { text: "🤯 I'm Overthinking", msg: 'I am overthinking and want to calm my thoughts.' },
              { text: '😴 Help Me Sleep', msg: 'I am having trouble sleeping and need help to relax.' },
              { text: '💪 Motivate Me', msg: 'I am feeling unmotivated and need a boost.' },
              { text: '❤️ Emotional Support', msg: 'I need some emotional support and validation.' },
            ].map((btn, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => handleSend(btn.msg)}
                className="px-4 py-2 rounded-full border border-borderGreen/60 bg-wellnessBg text-xs font-semibold text-darkGreen hover:bg-lightGreen/50 hover:border-primaryGreen/50 transition-all shadow-xs"
              >
                {btn.text}
              </button>
            ))}
          </div>
        )}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend();
          }}
          className="max-w-3xl mx-auto flex items-center gap-3"
        >
          <div className="relative flex-1 flex items-center bg-wellnessBg border border-borderGreen/60 rounded-2xl px-4 py-2 hover:border-primaryGreen/40 transition-colors shadow-xs">
            <input
              ref={inputRef}
              type="text"
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              placeholder="How are you feeling today?"
              className="flex-1 bg-transparent text-sm text-gray-800 focus:outline-none pr-10"
              disabled={sending}
            />
            <button
              type="button"
              onClick={() => setIsVoiceOpen(true)}
              className="absolute right-3 text-gray-400 hover:text-primaryGreen transition-colors p-1 rounded-full hover:bg-lightGreen/50"
              title="Record Voice"
            >
              <Mic size={18} />
            </button>
          </div>

          <button
            type="submit"
            disabled={sending || !inputText.trim()}
            className={`p-3 rounded-2xl text-white shadow-md transition-all flex items-center justify-center ${
              !inputText.trim() || sending
                ? 'bg-gray-300 cursor-not-allowed shadow-none'
                : 'bg-primaryGreen hover:bg-darkGreen hover:shadow-lg'
            }`}
          >
            <Send size={18} />
          </button>
        </form>
      </div>

      {isVoiceOpen && (
        <VoiceModal
          isOpen={isVoiceOpen}
          onClose={() => setIsVoiceOpen(false)}
          onTranscriptionComplete={handleTranscription}
        />
      )}
    </div>
  );
}
