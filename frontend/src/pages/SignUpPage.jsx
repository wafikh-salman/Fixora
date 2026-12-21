import { useState } from 'react';
import { ApiError } from '../lib/apiClient.js';
import { registerCustomer } from '../services/customerAuthApi.js';
import { SignUpPage as SignUpPageUI } from '../components/ui/sign-in.tsx';
import { useToast } from '../toast/ToastContext.jsx';
import { navigateTo } from '../lib/navigation.js';
import { saveVerificationContext } from './verificationContext.js';

const sampleTestimonials = [
  { avatarSrc: 'https://images.unsplash.com/photo-1494790108377-be9c29b29330?auto=format&fit=crop&w=120&h=120&q=80', name: 'Sample customer', handle: 'Preview profile', text: 'A simple way to get help with home repairs and maintenance.' },
  { avatarSrc: 'https://images.unsplash.com/photo-1500648767791-00dcc994a43e?auto=format&fit=crop&w=120&h=120&q=80', name: 'Sample customer', handle: 'Preview profile', text: 'A clear place to find the right service for your home.' },
];

const SIGNUP_FIELDS = ['full_name', 'email', 'phone', 'password', 'confirm_password'];

function readFieldErrors(error) {
  if (!(error instanceof ApiError) || error.status !== 400) return {};
  const responseData = error.data || {};
  const fieldErrors = {};
  for (const field of SIGNUP_FIELDS) {
    const messages = responseData[field];
    if (Array.isArray(messages) && messages.length) fieldErrors[field] = String(messages[0]);
    else if (typeof messages === 'string') fieldErrors[field] = messages;
  }
  if (!fieldErrors.email && error.message === 'An account with this email already exists.') {
    fieldErrors.email = error.message;
  }
  return fieldErrors;
}

export default function SignUpPage() {
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const toast = useToast();

  async function handleSignUp(values) {
    if (isSubmitting) return;
    setIsSubmitting(true);
    setFieldErrors({});
    try {
      const response = await registerCustomer(values);
      const signupContext = saveVerificationContext({ email: response.data.email, expiresAt: response.data.expires_at });
      navigateTo('/verify-email', { signupContext });
    } catch (error) {
      const nextFieldErrors = readFieldErrors(error);
      if (Object.keys(nextFieldErrors).length) {
        setFieldErrors(nextFieldErrors);
      } else if (error instanceof TypeError) {
        toast.showError('Unable to connect right now. Check your connection and try again.');
      } else if (error instanceof ApiError && error.status === 429) {
        toast.showError(error.message || 'Please wait before trying again.');
      } else {
        toast.showError(error instanceof ApiError ? error.message : 'Account creation could not be completed. Please try again.');
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="bg-background text-foreground">
      <SignUpPageUI
        title={<span className="font-light tracking-tighter">Create your account</span>}
        description="Join Fixora to get reliable help for your home."
        heroImageSrc="https://images.unsplash.com/photo-1692735067981-3b06067932b8?auto=format&fit=crop&w=1800&q=85"
        testimonials={sampleTestimonials}
        fieldErrors={fieldErrors}
        onFieldChange={(field) => setFieldErrors((current) => {
          if (!current[field]) return current;
          const next = { ...current };
          delete next[field];
          return next;
        })}
        isSubmitting={isSubmitting}
        onSignUp={handleSignUp}
        onNavigateLogin={() => window.location.assign('/login')}
      />
    </div>
  );
}
