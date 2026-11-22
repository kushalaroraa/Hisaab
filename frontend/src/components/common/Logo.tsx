import React from 'react';

interface LogoProps {
  size?: 'sm' | 'md' | 'lg' | 'xl';
  src?: string;
  alt?: string;
  className?: string;
}

const sizeClasses = {
  sm: 'w-8 h-8 rounded-lg',
  md: 'w-10 h-10 rounded-xl',
  lg: 'w-14 h-14 rounded-2xl',
  xl: 'w-20 h-20 rounded-2xl',
};

/**
 * Official Logo component for Hisaab.
 * Renders the uploaded Hisaab logo asset with subtle border and rounded styling.
 */
export const Logo: React.FC<LogoProps> = ({
  size = 'md',
  src = '/logo.png',
  alt = 'Hisaab',
  className = '',
}) => {
  return (
    <div
      className={`inline-flex items-center justify-center overflow-hidden bg-white border border-slate-200/80 shadow-xs select-none ${sizeClasses[size]} ${className}`}
    >
      <img
        src={src}
        alt={alt}
        className="w-full h-full object-contain p-0.5"
        onError={(e) => {
          // Graceful fallback if image is unreachable
          const target = e.currentTarget;
          target.style.display = 'none';
          if (target.parentElement) {
            target.parentElement.classList.add('bg-emerald-600', 'text-white', 'font-black');
            target.parentElement.innerText = 'H';
          }
        }}
      />
    </div>
  );
};
