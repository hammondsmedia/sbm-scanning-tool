import { useEffect } from 'react';
import { useAuthStore } from '../store/auth';

export function useAuth() {
  const { token, user, isLoading, setAuth, clearAuth, loadAuth } = useAuthStore();

  useEffect(() => {
    loadAuth();
  }, []);

  const isAuthenticated = !!token && !!user;

  return {
    token,
    user,
    isLoading,
    isAuthenticated,
    setAuth,
    logout: clearAuth,
  };
}
