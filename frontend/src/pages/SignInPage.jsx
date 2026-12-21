import { useState } from 'react';
import { ApiError } from '../lib/apiClient.js';
import { useCustomerAuth } from '../auth/CustomerAuthContext.jsx';
import SignInPageUI from '../components/ui/sign-in.tsx';
import { useToast } from '../toast/ToastContext.jsx';
import { queueLoginSuccessToast } from '../toast/toastHandoff.js';

const sampleTestimonials = [
  {
    avatarSrc: 'https://images.unsplash.com/photo-1494790108377-be9c29b29330?auto=format&fit=crop&w=120&h=120&q=80',
    name: 'Sample customer',
    handle: 'Preview profile',
    text: 'A simple way to get help with home repairs and maintenance.',
  },
  {
    avatarSrc: 'https://images.unsplash.com/photo-1500648767791-00dcc994a43e?auto=format&fit=crop&w=120&h=120&q=80',
    name: 'Sample customer',
    handle: 'Preview profile',
    text: 'A clear place to find the right service for your home.',
  },
];

export default function SignInPage() {
  const [status, setStatus] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const { login } = useCustomerAuth();
  const toast = useToast();

  async function handleSignIn(values) {
    if (isSubmitting) return;

    setIsSubmitting(true);
    setStatus('');
    setFieldErrors({});

    try {
      await login(values.email, values.password);
      queueLoginSuccessToast();
      window.location.assign('/');
    } catch (error) {
      if (error instanceof ApiError && error.status === 400) {
        const responseData = error.data || {};
        const nextFieldErrors = {};

        for (const field of ['email', 'password']) {
          const messages = responseData[field];
          if (Array.isArray(messages) && messages.length > 0) {
            nextFieldErrors[field] = String(messages[0]);
          } else if (typeof messages === 'string') {
            nextFieldErrors[field] = messages;
          }
        }

        if (Object.keys(nextFieldErrors).length > 0) {
          setFieldErrors(nextFieldErrors);
          return;
        }

        toast.showError(error.message || 'Check your email and password and try again.');
      } else if (error instanceof ApiError && error.status === 429) {
        toast.showError('Too many sign-in attempts. Please wait and try again.');
      } else if (error instanceof ApiError && error.status === 401) {
        toast.showError(error.message || 'Invalid email or password.');
      } else if (error instanceof TypeError) {
        toast.showError('Unable to connect right now. Check your connection and try again.');
      } else {
        toast.showError('Sign-in could not be completed. Please try again.');
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="bg-background text-foreground">
      <SignInPageUI
        title={<span className="font-light tracking-tighter">Welcome back</span>}
        description="Sign in to continue with Fixora home services."
        heroImageSrc="https://images.unsplash.com/photo-1692735067981-3b06067932b8?auto=format&fit=crop&w=1800&q=85"
        testimonials={sampleTestimonials}
        fieldErrors={fieldErrors}
        onFieldChange={(field) => setFieldErrors((current) => {
          if (!current[field]) return current;
          const next = { ...current };
          delete next[field];
          return next;
        })}
        statusMessage={status || 'Sample testimonials are shown for layout preview.'}
        isSubmitting={isSubmitting}
        onSignIn={handleSignIn}
        onGoogleSignIn={() => setStatus('Google sign-in is not connected yet.')}
        onResetPassword={() => setStatus('Password reset is not connected yet.')}
        onCreateAccount={() => window.location.assign('/signup')}
      />
    </div>
  );
}
