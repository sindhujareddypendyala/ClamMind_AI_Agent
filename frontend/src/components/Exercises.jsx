import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Play, Square, Heart, Sparkles, CheckCircle2 } from 'lucide-react';

export default function Exercises() {
  const [activeExercise, setActiveExercise] = useState('breathing'); // 'breathing', 'pmr', 'bodyscan', 'gratitude'
  const [breathingActive, setBreathingActive] = useState(false);
  const [phase, setPhase] = useState('inhale'); // 'inhale', 'hold1', 'exhale', 'hold2'
  const [countdown, setCountdown] = useState(4);
  const [gratitudeItems, setGratitudeItems] = useState(['', '', '']);
  const [gratitudeSaved, setGratitudeSaved] = useState(false);

  // Auto-trigger exercises from chat recommendations
  useEffect(() => {
    const activeTab = sessionStorage.getItem('active_exercise_tab');
    if (activeTab && ['breathing', 'pmr', 'bodyscan', 'gratitude'].includes(activeTab)) {
      setActiveExercise(activeTab);
      sessionStorage.removeItem('active_exercise_tab');
    }

    const autoStart = sessionStorage.getItem('auto_start_breathing');
    if (autoStart === 'true') {
      setActiveExercise('breathing');
      setBreathingActive(true);
      sessionStorage.removeItem('auto_start_breathing');
    }
  }, []);

  // Box Breathing cycle: Inhale 4s -> Hold 4s -> Exhale 4s -> Hold 4s
  useEffect(() => {
    let interval = null;
    if (breathingActive) {
      interval = setInterval(() => {
        setCountdown((prev) => {
          if (prev === 1) {
            setPhase((currPhase) => {
              if (currPhase === 'inhale') return 'hold1';
              if (currPhase === 'hold1') return 'exhale';
              if (currPhase === 'exhale') return 'hold2';
              return 'inhale';
            });
            return 4;
          }
          return prev - 1;
        });
      }, 1000);
    } else {
      setCountdown(4);
      setPhase('inhale');
    }
    return () => clearInterval(interval);
  }, [breathingActive]);

  const handleStart = () => {
    setBreathingActive(true);
    setPhase('inhale');
    setCountdown(4);
  };

  const handleStop = () => {
    setBreathingActive(false);
  };

  const getPhaseText = () => {
    if (phase === 'inhale') return '🫁 Breathe In';
    if (phase === 'hold1') return '⏸ Hold';
    if (phase === 'exhale') return '🌬 Breathe Out';
    return '⏸ Hold';
  };

  const getPhaseColor = () => {
    if (phase === 'inhale') return 'bg-emerald-500 text-white';
    if (phase === 'hold1') return 'bg-teal-500 text-white';
    if (phase === 'exhale') return 'bg-sky-500 text-white';
    return 'bg-indigo-500 text-white';
  };

  const getCircleScale = () => {
    if (!breathingActive) return 'scale-100';
    if (phase === 'inhale' || phase === 'hold1') return 'scale-130';
    return 'scale-95';
  };

  const getCircleTransition = () => {
    if (!breathingActive) return 'transition-all duration-500';
    if (phase === 'inhale') return 'transition-transform duration-[4000ms] ease-out';
    if (phase === 'exhale') return 'transition-transform duration-[4000ms] ease-in-out';
    return 'transition-transform duration-500';
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 15 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4 }}
      className="p-6 md:p-8 space-y-8 max-w-5xl mx-auto overflow-y-auto h-full pb-16"
    >
      <div className="border-b border-borderGreen/50 pb-5">
        <h2 className="text-3xl font-serif font-bold text-darkGreen">Wellness Exercises</h2>
        <p className="text-gray-500 text-sm">
          Regulate your autonomic nervous system with guided mindfulness activities.
        </p>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap border-b border-borderGreen/20 gap-4">
        <button
          onClick={() => {
            handleStop();
            setActiveExercise('breathing');
          }}
          className={`pb-3 text-sm font-semibold transition-all border-b-2 ${
            activeExercise === 'breathing'
              ? 'border-primaryGreen text-primaryGreen'
              : 'border-transparent text-gray-400 hover:text-gray-600'
          }`}
        >
          Box Breathing
        </button>
        <button
          onClick={() => {
            handleStop();
            setActiveExercise('pmr');
          }}
          className={`pb-3 text-sm font-semibold transition-all border-b-2 ${
            activeExercise === 'pmr'
              ? 'border-primaryGreen text-primaryGreen'
              : 'border-transparent text-gray-400 hover:text-gray-600'
          }`}
        >
          Muscle Relaxation (PMR)
        </button>
        <button
          onClick={() => {
            handleStop();
            setActiveExercise('bodyscan');
          }}
          className={`pb-3 text-sm font-semibold transition-all border-b-2 ${
            activeExercise === 'bodyscan'
              ? 'border-primaryGreen text-primaryGreen'
              : 'border-transparent text-gray-400 hover:text-gray-600'
          }`}
        >
          Body Scan & Grounding
        </button>
        <button
          onClick={() => {
            handleStop();
            setActiveExercise('gratitude');
          }}
          className={`pb-3 text-sm font-semibold transition-all border-b-2 ${
            activeExercise === 'gratitude'
              ? 'border-primaryGreen text-primaryGreen'
              : 'border-transparent text-gray-400 hover:text-gray-600'
          }`}
        >
          Gratitude Reflection
        </button>
      </div>

      {/* Main viewport */}
      <div className="bg-white border border-borderGreen/50 rounded-3xl p-6 md:p-8 shadow-xs min-h-[500px] flex flex-col items-center justify-center">
        {/* VIEW 1: BOX BREATHING */}
        {activeExercise === 'breathing' && (
          <div className="flex flex-col items-center justify-center space-y-8 w-full max-w-lg">
            <div className="text-center space-y-2">
              <h3 className="text-xl font-serif text-darkGreen font-bold">Guided Box Breathing</h3>
              <p className="text-xs text-gray-500 leading-relaxed max-w-sm">
                Box Breathing helps restore cognitive clarity and calm your nervous system across four steady 4-second phases.
              </p>
            </div>

            <div className="w-80 h-80 flex items-center justify-center relative">
              <div
                className={`w-60 h-60 rounded-full flex flex-col items-center justify-center text-center shadow-lg border border-white/20 select-none ${getCircleTransition()} ${getCircleScale()} ${
                  breathingActive ? getPhaseColor() : 'bg-lightGreen text-primaryGreen'
                }`}
              >
                <div className="text-2xl font-bold font-serif mb-1">
                  {breathingActive ? getPhaseText() : '🫁 Calm'}
                </div>
                <div className="text-4xl font-extrabold font-serif">
                  {breathingActive ? countdown : 'Ready'}
                </div>
              </div>
            </div>

            <div className="flex gap-4">
              {!breathingActive ? (
                <button
                  onClick={handleStart}
                  className="flex items-center gap-2 px-6 py-3 rounded-full bg-primaryGreen hover:bg-darkGreen text-white font-semibold transition-all shadow-md"
                >
                  <Play size={16} fill="currentColor" /> Start Breathing
                </button>
              ) : (
                <button
                  onClick={handleStop}
                  className="flex items-center gap-2 px-6 py-3 rounded-full bg-red-500 hover:bg-red-600 text-white font-semibold transition-all shadow-md"
                >
                  <Square size={16} fill="currentColor" /> Stop Exercise
                </button>
              )}
            </div>
          </div>
        )}

        {/* VIEW 2: PROGRESSIVE MUSCLE RELAXATION */}
        {activeExercise === 'pmr' && (
          <div className="w-full max-w-2xl space-y-6 text-left">
            <div className="text-center md:text-left">
              <h3 className="text-2xl font-serif text-darkGreen font-bold mb-2">
                Progressive Muscle Relaxation (PMR)
              </h3>
              <p className="text-xs text-gray-500">
                PMR is a somatic technique of gently tensing and releasing muscle groups to relieve physical tension.
              </p>
            </div>

            <div className="space-y-4">
              <div className="p-4 rounded-2xl bg-wellnessBg border border-borderGreen/40 flex items-start gap-4">
                <span className="w-6 h-6 rounded-full bg-primaryGreen text-white font-bold flex items-center justify-center text-xs flex-shrink-0 mt-0.5">
                  1
                </span>
                <div>
                  <h4 className="text-sm font-semibold text-gray-800">Breath & Prepare</h4>
                  <p className="text-xs text-gray-500 mt-1 leading-relaxed">
                    Sit comfortably, close your eyes, and take three slow abdominal breaths. Allow your shoulders to drop.
                  </p>
                </div>
              </div>

              <div className="p-4 rounded-2xl bg-wellnessBg border border-borderGreen/40 flex items-start gap-4">
                <span className="w-6 h-6 rounded-full bg-primaryGreen text-white font-bold flex items-center justify-center text-xs flex-shrink-0 mt-0.5">
                  2
                </span>
                <div>
                  <h4 className="text-sm font-semibold text-gray-800">Tense Muscle Groups</h4>
                  <p className="text-xs text-gray-500 mt-1 leading-relaxed">
                    Starting with your forehead, squeeze the muscles gently for 5 seconds. Then proceed to your jaw, shoulders, fists, thighs, and feet.
                  </p>
                </div>
              </div>

              <div className="p-4 rounded-2xl bg-wellnessBg border border-borderGreen/40 flex items-start gap-4">
                <span className="w-6 h-6 rounded-full bg-primaryGreen text-white font-bold flex items-center justify-center text-xs flex-shrink-0 mt-0.5">
                  3
                </span>
                <div>
                  <h4 className="text-sm font-semibold text-gray-800">Release & Notice Warmth</h4>
                  <p className="text-xs text-gray-500 mt-1 leading-relaxed">
                    Exhale as you release the tension suddenly. Notice the heavy, calm sensation in your muscles for 15 seconds before moving to the next group.
                  </p>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* VIEW 3: BODY SCAN & 5-4-3-2-1 GROUNDING */}
        {activeExercise === 'bodyscan' && (
          <div className="w-full max-w-2xl space-y-6 text-left">
            <div className="text-center md:text-left">
              <h3 className="text-2xl font-serif text-darkGreen font-bold mb-2">
                Body Scan & 5-4-3-2-1 Grounding
              </h3>
              <p className="text-xs text-gray-500">
                Anchor yourself in the present moment by observing physical sensations without judgment.
              </p>
            </div>

            <div className="space-y-4">
              <div className="p-4 rounded-2xl bg-wellnessBg border border-borderGreen/40 flex items-start gap-4">
                <span className="w-6 h-6 rounded-full bg-primaryGreen text-white font-bold flex items-center justify-center text-xs flex-shrink-0 mt-0.5">
                  1
                </span>
                <div>
                  <h4 className="text-sm font-semibold text-gray-800">5-4-3-2-1 Sensory Check</h4>
                  <p className="text-xs text-gray-500 mt-1 leading-relaxed">
                    Name 5 things you can see, 4 things you can touch, 3 sounds you can hear, 2 scents you notice, and 1 slow deep breath.
                  </p>
                </div>
              </div>

              <div className="p-4 rounded-2xl bg-wellnessBg border border-borderGreen/40 flex items-start gap-4">
                <span className="w-6 h-6 rounded-full bg-primaryGreen text-white font-bold flex items-center justify-center text-xs flex-shrink-0 mt-0.5">
                  2
                </span>
                <div>
                  <h4 className="text-sm font-semibold text-gray-800">Scan from Feet to Torso</h4>
                  <p className="text-xs text-gray-500 mt-1 leading-relaxed">
                    Feel your feet flat on the floor. Gradually move awareness up your calves, knees, and belly as you breathe steadily.
                  </p>
                </div>
              </div>

              <div className="p-4 rounded-2xl bg-wellnessBg border border-borderGreen/40 flex items-start gap-4">
                <span className="w-6 h-6 rounded-full bg-primaryGreen text-white font-bold flex items-center justify-center text-xs flex-shrink-0 mt-0.5">
                  3
                </span>
                <div>
                  <h4 className="text-sm font-semibold text-gray-800">Soften Jaw & Shoulders</h4>
                  <p className="text-xs text-gray-500 mt-1 leading-relaxed">
                    Unclench your jaw, drop your shoulders away from your ears, and exhale slowly.
                  </p>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* VIEW 4: GRATITUDE REFLECTION */}
        {activeExercise === 'gratitude' && (
          <div className="w-full max-w-xl space-y-6 text-left">
            <div className="text-center md:text-left">
              <h3 className="text-2xl font-serif text-darkGreen font-bold mb-2 flex items-center gap-2">
                <Heart size={22} className="text-primaryGreen" /> Gratitude Reflection
              </h3>
              <p className="text-xs text-gray-500">
                Write down 3 small things — big or tiny — that you appreciate or felt proud of today.
              </p>
            </div>

            <div className="space-y-3">
              {gratitudeItems.map((val, idx) => (
                <div key={idx} className="flex items-center gap-3">
                  <span className="w-7 h-7 rounded-full bg-lightGreen text-primaryGreen font-bold flex items-center justify-center text-xs shrink-0">
                    {idx + 1}
                  </span>
                  <input
                    type="text"
                    value={val}
                    onChange={(e) => {
                      const next = [...gratitudeItems];
                      next[idx] = e.target.value;
                      setGratitudeItems(next);
                      setGratitudeSaved(false);
                    }}
                    placeholder="e.g. A quiet cup of tea, finishing a tough task..."
                    className="flex-1 bg-wellnessBg border border-borderGreen/60 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:border-primaryGreen text-gray-800"
                  />
                </div>
              ))}
            </div>

            <div className="flex items-center justify-between pt-2">
              {gratitudeSaved ? (
                <span className="text-xs font-semibold text-primaryGreen flex items-center gap-1.5">
                  <CheckCircle2 size={16} /> Reflection noted! Take a slow breath and let that warmth settle.
                </span>
              ) : (
                <span />
              )}
              <button
                type="button"
                onClick={() => setGratitudeSaved(true)}
                className="px-6 py-2.5 rounded-xl bg-primaryGreen text-white text-xs font-semibold hover:bg-darkGreen transition-all flex items-center gap-1.5"
              >
                <Sparkles size={14} /> Complete Reflection
              </button>
            </div>
          </div>
        )}
      </div>
    </motion.div>
  );
}
