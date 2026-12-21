import { useEffect, useState } from 'react';
import { ApiError } from '../lib/apiClient.js';
import { useCustomerAuth } from '../auth/CustomerAuthContext.jsx';
import { navigateTo } from '../lib/navigation.js';
import { useToast } from '../toast/ToastContext.jsx';
import { resendCustomerRegistrationOtp } from '../services/customerAuthApi.js';
import { clearVerificationContext, saveVerificationContext } from './verificationContext.js';
import { VerifyEmailPage as VerifyEmailPageUI } from '../components/ui/sign-in.tsx';

const sampleTestimonials = [
  { avatarSrc: 'https://images.unsplash.com/photo-1494790108377-be9c29b29330?auto=format&fit=crop&w=120&h=120&q=80', name: 'Sample customer', handle: 'Preview profile', text: 'A simple way to get help with home repairs and maintenance.' },
  { avatarSrc: 'https://images.unsplash.com/photo-1500648767791-00dcc994a43e?auto=format&fit=crop&w=120&h=120&q=80', name: 'Sample customer', handle: 'Preview profile', text: 'A clear place to find the right service for your home.' },
];

export default function VerifyEmailPage({ signupContext }) {
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const [isResending, setIsResending] = useState(false);
  const [verification, setVerification] = useState(() => signupContext ? saveVerificationContext(signupContext) : null);
  const { verifyRegistration } = useCustomerAuth();
  const toast = useToast();

  useEffect(() => {
    if (signupContext) setVerification(saveVerificationContext(signupContext));
  }, [signupContext]);

  async function handleVerify(otp) {
    if (isSubmitting || !verification) return;
    setIsSubmitting(true);
    setFieldErrors({});
    try {
      await verifyRegistration(verification.email, otp);
      clearVerificationContext();
      toast.showSuccess('Your email is verified and your account is ready.');
      navigateTo('/');
    } catch (error) {
      if (error instanceof ApiError && error.status === 400) {
        const responseData = error.data || {};
        const messages = responseData.otp;
        const fieldMessage = Array.isArray(messages) ? messages[0] : messages;
        setFieldErrors({ otp: String(fieldMessage || error.message || 'The verification code could not be accepted.') });
      } else if (error instanceof TypeError) {
        toast.showError('Unable to connect right now. Check your connection and try again.');
      } else {
        toast.showError(error instanceof ApiError ? error.message : 'Email verification could not be completed. Please try again.');
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleResend() {
    if (isResending || !verification) return;
    setIsResending(true);
    try {
      const response = await resendCustomerRegistrationOtp(verification.email);
      if (!response.data?.expires_at) {
        toast.showInfo('If this account can receive a code, a verification email will be sent.');
        return;
      }
      const nextContext = saveVerificationContext({
        email: response.data.email || verification.email,
        expiresAt: response.data.expires_at,
        resendAvailableAt: response.data.resend_available_at,
      });
      setVerification(nextContext);
      setFieldErrors({});
      toast.showSuccess('A new verification code has been sent.');
    } catch (error) {
      if (error instanceof ApiError && error.status === 429) {
        const timing = error.data?.data || {};
        if (timing.expires_at) {
          setVerification(saveVerificationContext({
            email: verification.email,
            expiresAt: timing.expires_at,
            resendAvailableAt: timing.resend_available_at,
          }));
        } else if (timing.resend_available_at) {
          setVerification(saveVerificationContext({ ...verification, resendAvailableAt: timing.resend_available_at }));
        }
        toast.showWarning(error.message || 'A new code cannot be sent yet. Please try again later.');
      } else if (error instanceof TypeError) {
        toast.showError('Unable to connect right now. Check your connection and try again.');
      } else {
        toast.showError(error instanceof ApiError ? error.message : 'A new verification code could not be sent. Please try again.');
      }
    } finally {
      setIsResending(false);
    }
  }

  if (!verification) {
    return <div className="bg-background text-foreground"><VerifyEmailPageUI title={<span className="font-light tracking-tighter">Verification details unavailable</span>} description="Start signup again to request a new verification code." email="" onNavigateLabel="Return to signup" onNavigateLogin={() => window.location.assign('/signup')} /></div>;
  }

  return (
    <div className="bg-background text-foreground">
      <VerifyEmailPageUI
        title={<span className="font-light tracking-tighter">Verify your email</span>}
        description="One last step to activate your Fixora account."
        email={verification.email}
        expiresAt={verification.expiresAt}
        resendAvailableAt={verification.resendAvailableAt}
        isResending={isResending}
        onResend={handleResend}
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
        onVerify={handleVerify}
        onNavigateLogin={() => window.location.assign('/login')}
      />
    </div>
  );
}
