import React, { createContext, useCallback, useContext, useState } from 'react';
import { api } from '../api/client';
import type { AnalysisDetail } from '../types/formguard';

interface AppContextValue {
  activeAnalysis: AnalysisDetail | null;
  setActiveAnalysis: (analysis: AnalysisDetail | null) => void;
  refreshAnalysis: (analysisId: string) => Promise<AnalysisDetail | null>;
  toast: { message: string; type: 'info' | 'success' | 'error' } | null;
  showToast: (message: string, type?: 'info' | 'success' | 'error') => void;
  clearToast: () => void;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [activeAnalysis, setActiveAnalysis] = useState<AnalysisDetail | null>(null);
  const [toast, setToast] = useState<{ message: string; type: 'info' | 'success' | 'error' } | null>(null);

  const showToast = useCallback((message: string, type: 'info' | 'success' | 'error' = 'info') => {
    setToast({ message, type });
    window.setTimeout(() => {
      setToast((prev) => (prev?.message === message ? null : prev));
    }, 4000);
  }, []);

  const clearToast = useCallback(() => setToast(null), []);

  const refreshAnalysis = useCallback(async (analysisId: string) => {
    try {
      const updated = await api.getAnalysis(analysisId);
      setActiveAnalysis(updated);
      return updated;
    } catch {
      return null;
    }
  }, []);

  return (
    <AppContext.Provider
      value={{
        activeAnalysis,
        setActiveAnalysis,
        refreshAnalysis,
        toast,
        showToast,
        clearToast,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useAppContext() {
  const ctx = useContext(AppContext);
  if (!ctx) {
    throw new Error('useAppContext must be used inside AppProvider');
  }
  return ctx;
}
