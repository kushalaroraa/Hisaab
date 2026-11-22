import React from 'react';

interface LogoProps {
  size?: 'sm' | 'md' | 'lg';
  src?: string;
  alt?: string;
  className?: string;
}

const sizeClasses = {
  sm: 'w-7 h-7 text-xs rounded-lg',
  md: 'w-10 h-10 text-lg rounded-xl',
  lg: 'w-12 h-12 text-2xl rounded-2xl',
};

const imgSizes = {
  sm: 'h-7 w-auto',
  md: 'h-10 w-auto',
  lg: 'h-12 w-auto',
};

/**
 * Configurable Logo component for Hisaab.
 * Easily swaps to an uploaded image asset via the `src` prop.
 */
export const Logo: React.FC<LogoProps> = ({
  size = 'md',
  src,
  alt = 'Hisaab',
  className = '',
}) => {
  if (src) {
    return (
      <img
        src={src}
        alt={alt}
        className={`${imgSizes[size]} object-contain ${className}`}
      />
    );
  }

  return (
    <div
      className={`${sizeClasses[size]} bg-emerald-600 text-white font-extrabold flex items-center justify-center shadow-xs select-none ${className}`}
      aria-label="Hisaab Logo"
    >
      H
    </div>
  );
};
