import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { ApiError, registerTokenHandlers } from '../lib/apiClient.js';
import { clearRefreshToken, getRefreshToken, saveRefreshToken } from '../lib/authStorage.js';
import { getCustomerProfile, loginCustomer, logoutCustomer, verifyCustomerRegistration } from '../services/customerAuthApi.js';
import { queueLogoutToast } from '../toast/toastHandoff.js';

const CustomerAuthContext = createContext(null);

export function CustomerAuthProvider({ children }) {
  const [customer, setCustomer] = useState(null);
  const [accessToken, setAccessTokenState] = useState(null);
  const [isInitializing, setIsInitializing] = useState(true);
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const accessTokenRef = useRef(null);

  const setAccessToken = useCallback((token) => {
    accessTokenRef.current = token;
    setAccessTokenState(token);
  }, []);

  const clearAuthentication = useCallback(() => {
    accessTokenRef.current = null;
    setAccessTokenState(null);
    setCustomer(null);
    setIsAuthenticated(false);
  }, []);

  const getAccessToken = useCallback(() => accessTokenRef.current, []);

  useEffect(() => registerTokenHandlers({
    getAccessToken,
    setAccessToken,
    clearAuthentication,
  }), [getAccessToken, setAccessToken, clearAuthentication]);

  useEffect(() => {
    let isCurrent = true;

    async function restoreSession() {
      if (!getRefreshToken()) {
        if (isCurrent) setIsInitializing(false);
        return;
      }

      try {
        // A protected profile request performs the shared refresh, then retries with the new access token.
        const profile = await getCustomerProfile();
        if (isCurrent) {
          setCustomer(profile);
          setIsAuthenticated(true);
        }
      } catch (error) {
        if (isCurrent) {
          // The refresh client already clears state on an invalid refresh. Clear here only
          // when a stored token remains, such as a profile request rejected after refresh.
          if (error instanceof ApiError && error.status === 401 && getRefreshToken()) {
            clearRefreshToken();
            clearAuthentication();
          } else if (!(error instanceof ApiError && error.status === 401)) {
            clearAuthentication();
          }
        }
      } finally {
        if (isCurrent) setIsInitializing(false);
      }
    }

    restoreSession();
    return () => {
      isCurrent = false;
    };
  }, [clearAuthentication]);

  const login = useCallback(async (email, password) => {
    const data = await loginCustomer(email, password);
    saveRefreshToken(data.tokens.refresh);
    setAccessToken(data.tokens.access);
    setCustomer(data.user);
    setIsAuthenticated(true);
    return data.user;
  }, [setAccessToken]);

  const verifyRegistration = useCallback(async (email, otp) => {
    const data = await verifyCustomerRegistration(email, otp);
    saveRefreshToken(data.tokens.refresh);
    setAccessToken(data.tokens.access);
    setCustomer(data.user);
    setIsAuthenticated(true);
    return data.user;
  }, [setAccessToken]);

  const logout = useCallback(async () => {
    const currentAccessToken = accessTokenRef.current;
    const currentRefreshToken = getRefreshToken();
    let backendLogoutSucceeded = false;

    try {
      if (currentAccessToken && currentRefreshToken) {
        await logoutCustomer(currentAccessToken, currentRefreshToken);
        backendLogoutSucceeded = true;
      }
      queueLogoutToast(backendLogoutSucceeded);
    } catch {
      queueLogoutToast(false);
    } finally {
      clearRefreshToken();
      clearAuthentication();
      window.location.assign('/login');
    }
  }, [clearAuthentication]);

  const value = useMemo(() => ({
    customer,
    accessToken,
    isAuthenticated,
    isInitializing,
    login,
    verifyRegistration,
    logout,
  }), [customer, accessToken, isAuthenticated, isInitializing, login, verifyRegistration, logout]);

  return <CustomerAuthContext.Provider value={value}>{children}</CustomerAuthContext.Provider>;
}

export function useCustomerAuth() {
  const context = useContext(CustomerAuthContext);
  if (!context) {
    throw new Error('useCustomerAuth must be used inside CustomerAuthProvider.');
  }
  return context;
}
