import { useState } from 'react';
import { DiscIcon } from './icons';

interface Props {
  url: string | null | undefined;
  alt: string;
  size?: 'sm' | 'md' | 'lg';
}

const SIZE = { sm: 'h-11 w-11', md: 'h-16 w-16', lg: 'h-24 w-24' };

/** A cover, or a neutral placeholder when there is none or it fails. */
export function Thumb({ url, alt, size = 'sm' }: Props) {
  const [broken, setBroken] = useState(false);
  const box = `${SIZE[size]} shrink-0 rounded-thumb bg-raised`;
  if (!url || broken) {
    return (
      <span data-placeholder className={`${box} inline-flex items-center justify-center text-faint`}>
        <DiscIcon />
      </span>
    );
  }
  return (
    <img
      src={url}
      alt={alt}
      loading="lazy"
      referrerPolicy="no-referrer"
      onError={() => setBroken(true)}
      className={`${box} object-cover`}
    />
  );
}
