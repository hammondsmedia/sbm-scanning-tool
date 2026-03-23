import { useCallback, useEffect, useRef, useState } from 'react';
import { leadsService } from '../services/leads';
import { Lead, LeadStatus, TERMINAL_STATUSES } from '../types';

const POLL_INTERVAL_MS = 2000;

interface UseLeadPollingResult {
  lead: Lead | null;
  isPolling: boolean;
  error: string | null;
  refresh: () => void;
}

export function useLeadPolling(
  leadId: string,
  initialStatus?: LeadStatus
): UseLeadPollingResult {
  const [lead, setLead] = useState<Lead | null>(null);
  const [isPolling, setIsPolling] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const isMountedRef = useRef(true);

  const isTerminal = (status?: LeadStatus) =>
    !status || TERMINAL_STATUSES.includes(status);

  const fetchLead = useCallback(async () => {
    try {
      const data = await leadsService.get(leadId);
      if (!isMountedRef.current) return;
      setLead(data);
      setError(null);

      // Stop polling if terminal status reached
      if (isTerminal(data.status)) {
        setIsPolling(false);
        if (intervalRef.current) {
          clearInterval(intervalRef.current);
          intervalRef.current = null;
        }
      }
    } catch (err: unknown) {
      if (!isMountedRef.current) return;
      const msg = err instanceof Error ? err.message : 'Failed to fetch lead';
      setError(msg);
    }
  }, [leadId]);

  const startPolling = useCallback(() => {
    if (intervalRef.current) return;
    setIsPolling(true);
    fetchLead(); // Immediate first fetch
    intervalRef.current = setInterval(fetchLead, POLL_INTERVAL_MS);
  }, [fetchLead]);

  const stopPolling = useCallback(() => {
    setIsPolling(false);
    if (intervalRef.current) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
  }, []);

  const refresh = useCallback(() => {
    fetchLead();
  }, [fetchLead]);

  useEffect(() => {
    isMountedRef.current = true;

    // Start polling if status is not terminal
    if (!isTerminal(initialStatus)) {
      startPolling();
    } else {
      // Just fetch once
      fetchLead();
    }

    return () => {
      isMountedRef.current = false;
      stopPolling();
    };
  }, [leadId, initialStatus]);

  return { lead, isPolling, error, refresh };
}
