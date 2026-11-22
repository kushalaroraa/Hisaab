import React, { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useLanguage } from '../../context/LanguageContext';
import { FileText, Search, Calculator, CheckCircle2, Sparkles } from 'lucide-react';

interface AnimatedProcessingProps {
  previewUrl?: string | null;
  filename?: string;
  isBackendDone?: boolean;
  onComplete?: () => void;
}

export const AnimatedProcessing: React.FC<AnimatedProcessingProps> = ({
  previewUrl,
  filename,
  isBackendDone = false,
  onComplete,
}) => {
  const { t } = useLanguage();
  const [currentStage, setCurrentStage] = useState(1);
  const minTimePassedRef = useRef(false);
  const isBackendDoneRef = useRef(isBackendDone);
  isBackendDoneRef.current = isBackendDone;

  const stages = [
    {
      id: 1,
      title: t.stage1Title,
      subtitle: t.stage1Subtitle,
      icon: Search,
    },
    {
      id: 2,
      title: t.stage2Title,
      subtitle: t.stage2Subtitle,
      icon: FileText,
    },
    {
      id: 3,
      title: t.stage3Title,
      subtitle: t.stage3Subtitle,
      icon: Calculator,
    },
    {
      id: 4,
      title: t.stage4Title,
      subtitle: t.stage4Subtitle,
      icon: CheckCircle2,
    },
  ];

  useEffect(() => {
    // Stage pacing: minimum 5.0 seconds overall
    // Stage 1: 0 - 1.3s
    // Stage 2: 1.3s - 2.6s
    // Stage 3: 2.6s - 3.9s
    // Stage 4: 3.9s - 5.0s+
    const t2 = setTimeout(() => setCurrentStage(2), 1300);
    const t3 = setTimeout(() => setCurrentStage(3), 2600);
    const t4 = setTimeout(() => setCurrentStage(4), 3900);

    const minTimer = setTimeout(() => {
      minTimePassedRef.current = true;
      // If backend finished earlier, complete now after min 5s
      if (isBackendDoneRef.current && onComplete) {
        onComplete();
      }
    }, 5000);

    return () => {
      clearTimeout(t2);
      clearTimeout(t3);
      clearTimeout(t4);
      clearTimeout(minTimer);
    };
  }, []);

  // When backend finishes, if 5 seconds have already passed, complete immediately
  useEffect(() => {
    if (isBackendDone && minTimePassedRef.current && onComplete) {
      const finishTimer = setTimeout(() => {
        onComplete();
      }, 400);
      return () => clearTimeout(finishTimer);
    }
  }, [isBackendDone, onComplete]);

  return (
    <div className="flex flex-col items-center justify-center p-6 sm:p-10 max-w-lg mx-auto w-full">
      {/* Animated Document Preview with Scanner Beam */}
      <div className="relative w-48 sm:w-56 aspect-[3/4] bg-white rounded-2xl shadow-xl border border-slate-200 overflow-hidden mb-8">
        {previewUrl ? (
          <img
            src={previewUrl}
            alt="Invoice preview"
            className="w-full h-full object-cover opacity-80"
          />
        ) : (
          <div className="w-full h-full p-4 flex flex-col justify-between bg-gradient-to-b from-slate-50 to-white">
            <div className="space-y-2">
              <div className="h-3 w-1/3 bg-slate-200 rounded"></div>
              <div className="h-2 w-2/3 bg-slate-100 rounded"></div>
              <div className="h-2 w-1/2 bg-slate-100 rounded"></div>
            </div>

            <div className="space-y-1.5 py-4 border-y border-dashed border-slate-200">
              <div className="flex justify-between">
                <div className="h-2 w-16 bg-slate-200 rounded"></div>
                <div className="h-2 w-8 bg-slate-200 rounded"></div>
              </div>
              <div className="flex justify-between">
                <div className="h-2 w-20 bg-slate-100 rounded"></div>
                <div className="h-2 w-8 bg-slate-100 rounded"></div>
              </div>
              <div className="flex justify-between">
                <div className="h-2 w-12 bg-slate-100 rounded"></div>
                <div className="h-2 w-8 bg-slate-100 rounded"></div>
              </div>
            </div>

            <div className="flex justify-between items-center pt-2">
              <div className="h-2.5 w-10 bg-slate-300 rounded"></div>
              <div className="h-3.5 w-14 bg-emerald-300 rounded"></div>
            </div>
          </div>
        )}

        {/* Laser Scanner Beam */}
        <motion.div
          className="absolute inset-x-0 h-10 scanner-laser pointer-events-none"
          animate={{
            top: ['0%', '80%', '0%'],
          }}
          transition={{
            duration: 2.2,
            repeat: Infinity,
            ease: 'easeInOut',
          }}
        >
          <div className="absolute bottom-0 inset-x-0 h-0.5 bg-emerald-400 shadow-[0_0_8px_#34d399]"></div>
        </motion.div>

        {/* Floating Recognition Badges */}
        <AnimatePresence>
          {currentStage >= 2 && (
            <motion.div
              initial={{ opacity: 0, scale: 0.8, y: 10 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              className="absolute top-4 left-3 right-3 bg-white/95 backdrop-blur-xs py-1.5 px-2.5 rounded-lg border border-emerald-200 shadow-sm flex items-center gap-1.5 text-[11px] font-medium text-emerald-800"
            >
              <Sparkles className="w-3.5 h-3.5 text-emerald-600 flex-shrink-0" />
              <span className="truncate">{t.detailsIdentified}</span>
            </motion.div>
          )}
        </AnimatePresence>

        <AnimatePresence>
          {currentStage >= 3 && (
            <motion.div
              initial={{ opacity: 0, scale: 0.8, y: 10 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              className="absolute bottom-4 left-3 right-3 bg-emerald-600 py-1.5 px-2.5 rounded-lg shadow-sm flex items-center justify-between text-[11px] font-semibold text-white"
            >
              <span>{t.calculationsChecked}</span>
              <CheckCircle2 className="w-3.5 h-3.5" />
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* Dynamic Status Text */}
      <div className="text-center space-y-2 mb-8 min-h-[72px]">
        <AnimatePresence mode="wait">
          <motion.div
            key={currentStage}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.25 }}
            className="space-y-1"
          >
            <h3 className="text-lg sm:text-xl font-bold text-slate-900 tracking-tight">
              {stages[currentStage - 1].title}
            </h3>
            <p className="text-xs sm:text-sm text-slate-500 max-w-xs mx-auto">
              {stages[currentStage - 1].subtitle}
            </p>
          </motion.div>
        </AnimatePresence>
      </div>

      {/* Multi-Stage Step Trackers */}
      <div className="w-full max-w-sm grid grid-cols-4 gap-2">
        {stages.map((stage) => {
          const isDone = currentStage > stage.id;
          const isCurrent = currentStage === stage.id;

          return (
            <div key={stage.id} className="flex flex-col items-center gap-1.5">
              <div
                className={`w-full h-1.5 rounded-full transition-all duration-300 ${
                  isDone
                    ? 'bg-emerald-600'
                    : isCurrent
                    ? 'bg-emerald-400 animate-pulse'
                    : 'bg-slate-200'
                }`}
              />
              <span
                className={`text-[10px] font-medium hidden sm:block ${
                  isCurrent ? 'text-emerald-700 font-semibold' : 'text-slate-400'
                }`}
              >
                {t.stepLabel} {stage.id}
              </span>
            </div>
          );
        })}
      </div>

      {filename && (
        <p className="text-[11px] text-slate-400 mt-6 truncate max-w-xs text-center font-mono">
          {filename}
        </p>
      )}
    </div>
  );
};
