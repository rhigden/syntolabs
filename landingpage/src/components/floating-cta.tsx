"use client";

import { useState, useEffect, useCallback } from "react";
import { ArrowUpRight, Loader2 } from "lucide-react";
import { openCalModal } from "./cal-provider";

export function FloatingCTA() {
  const [isVisible, setIsVisible] = useState(false);
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    const handleScroll = () => {
      setIsVisible(window.scrollY > 500);
    };

    window.addEventListener("scroll", handleScroll);
    return () => window.removeEventListener("scroll", handleScroll);
  }, []);

  const handleClick = useCallback(async () => {
    setIsLoading(true);
    try {
      await openCalModal();
    } finally {
      setIsLoading(false);
    }
  }, []);

  return (
    <div
      className={`fixed right-6 bottom-6 z-50 transition-all duration-300 ${
        isVisible
          ? "translate-y-0 opacity-100"
          : "pointer-events-none translate-y-4 opacity-0"
      }`}
    >
      <button
        type="button"
        onClick={handleClick}
        disabled={isLoading}
        className="flex cursor-pointer items-center gap-2 rounded-full bg-white px-6 py-3 text-sm font-medium text-black transition-all duration-200 hover:scale-[1.02] hover:bg-zinc-200 hover:shadow-[0_8px_30px_rgba(255,255,255,0.25)] disabled:cursor-not-allowed disabled:opacity-70"
      >
        {isLoading ? (
          <>
            <Loader2 className="h-4 w-4 animate-spin" />
            Loading...
          </>
        ) : (
          <>
            Book Audit
            <ArrowUpRight className="h-4 w-4" />
          </>
        )}
      </button>
    </div>
  );
}
