import React from 'react';
import { HelpCircle } from 'lucide-react';

interface WhyButtonProps {
  traceId: number | null | undefined;
  onOpen: (traceId: number) => void;
  label?: string;
}

export const WhyButton: React.FC<WhyButtonProps> = ({ traceId, onOpen, label = 'WHY?' }) => {
  if (!traceId) return null;
  return (
    <button
      type="button"
      onClick={() => onOpen(traceId)}
      className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-semibold tracking-wide bg-blue-50 text-blue-700 hover:bg-blue-100 dark:bg-blue-950/60 dark:text-blue-300 dark:hover:bg-blue-900/70 border border-blue-200 dark:border-blue-800/70 transition-colors cursor-pointer"
      title="Inspect full calculation derivation and assumptions"
    >
      <HelpCircle className="w-3 h-3" />
      {label}
    </button>
  );
};
