"use client";

import { useBooking } from "@/context/booking-context";
import { useEffect, useState, useCallback } from "react";
import { X } from "lucide-react";

interface BookingToastProps {
  className?: string;
}

export function BookingToasts({ className }: BookingToastProps) {
  const { events } = useBooking();
  const [visible, setVisible] = useState(false);
  const [currentEvent, setCurrentEvent] = useState<(typeof events)[0] | null>(
    null
  );

  const handleClose = useCallback(() => {
    setVisible(false);
    setCurrentEvent(null);
  }, []);

  // Show toast when new booking event is added
  useEffect(() => {
    if (events.length > 0 && !currentEvent) {
      setCurrentEvent(events[0]);
      setVisible(true);

      // Auto-hide after 5 seconds
      const timer = setTimeout(() => {
        setVisible(false);
        setCurrentEvent(null);
      }, 5000);

      return () => clearTimeout(timer);
    }
  }, [events, currentEvent]);

  if (!visible || !currentEvent) return null;

  const isSuccess = currentEvent.type === "created";
  const isCancelled = currentEvent.type === "cancelled";

  return (
    <div
      className={`fixed right-6 bottom-6 z-50 w-full max-w-md transition-all duration-300 ${visible ? "translate-y-0 opacity-100" : "pointer-events-none translate-y-4 opacity-0"} ${className} `}
    >
      <div
        className={`rounded-lg border border-zinc-700 bg-zinc-900 p-4 shadow-lg ${isSuccess ? "border-emerald-500/50" : ""} ${isCancelled ? "border-red-500/50" : ""} `}
      >
        <div className="flex items-start gap-3">
          <div
            className={`rounded-full p-2 ${isSuccess ? "bg-emerald-500 text-black" : "bg-red-500 text-white"} `}
          >
            {isSuccess ? (
              <X className="h-5 w-5" />
            ) : isCancelled ? (
              <X className="h-5 w-5" />
            ) : (
              <X className="h-5 w-5" />
            )}
          </div>
          <div className="flex-1">
            {isSuccess ? (
              <p className="text-sm font-medium text-white">
                Booking Confirmed
              </p>
            ) : isCancelled ? (
              <p className="text-sm font-medium text-white">
                Booking Cancelled
              </p>
            ) : (
              <p className="text-sm font-medium text-white">Booking Update</p>
            )}
            <p className="text-xs text-zinc-400">
              {currentEvent.email || "Someone"}{" "}
              {isSuccess ? "booked" : isCancelled ? "cancelled" : "updated"} a{" "}
              {currentEvent.type === "created" ? "call" : "consultation"}
            </p>
          </div>
          <button
            type="button"
            aria-label="Close"
            onClick={handleClose}
            className="text-zinc-400 transition-colors hover:text-white"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      </div>
    </div>
  );
}
