import { useEffect, useState } from 'react';
import CustomerHomePage from './pages/CustomerHomePage.jsx';
import SignInPage from './pages/SignInPage.jsx';
import SignUpPage from './pages/SignUpPage.jsx';
import VerifyEmailPage from './pages/VerifyEmailPage.jsx';
import { readVerificationContext } from './pages/verificationContext.js';

export default function App() {
  const [currentPath, setCurrentPath] = useState(() => window.location.pathname.replace(/\/+$/, '') || '/');
  useEffect(() => {
    const updatePath = () => setCurrentPath(window.location.pathname.replace(/\/+$/, '') || '/');
    window.addEventListener('popstate', updatePath);
    return () => window.removeEventListener('popstate', updatePath);
  }, []);

  if (currentPath === '/login') return <SignInPage />;
  if (currentPath === '/signup') return <SignUpPage />;
  if (currentPath === '/verify-email') return <VerifyEmailPage signupContext={readVerificationContext() || window.history.state?.signupContext || null} />;
  return <CustomerHomePage />;
}
