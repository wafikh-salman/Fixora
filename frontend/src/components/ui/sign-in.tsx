import React, { useRef, useState } from 'react';
import { Eye, EyeOff } from 'lucide-react';
import '../../styles/sign-in.css';

export interface Testimonial {
  avatarSrc: string;
  name: string;
  handle: string;
  text: string;
}

type LoginField = 'email' | 'password';
type SignupField = 'full_name' | 'email' | 'phone' | 'password' | 'confirm_password';
type OtpField = 'otp';
type FormField = LoginField | SignupField | OtpField;
type FormValues = Partial<Record<FormField, string>>;

interface SharedPageProps {
  title?: React.ReactNode;
  description?: React.ReactNode;
  heroImageSrc?: string;
  testimonials?: Testimonial[];
  statusMessage?: React.ReactNode;
  isSubmitting?: boolean;
  fieldErrors?: Partial<Record<FormField, string>>;
  onFieldChange?: (field: FormField) => void;
  onGoogleSignIn?: () => void;
  onResetPassword?: () => void;
  onCreateAccount?: () => void;
  onNavigateLogin?: () => void;
  onNavigateLabel?: string;
  onSubmit?: (values: FormValues) => void;
}

interface SignInPageProps extends SharedPageProps {
  onSignIn?: (values: { email: string; password: string }) => void;
}

interface SignUpPageProps extends SharedPageProps {
  onSignUp?: (values: Record<SignupField, string>) => void;
}

interface VerifyEmailPageProps extends SharedPageProps {
  email: string;
  expiresAt?: string;
  resendAvailableAt?: string;
  isResending?: boolean;
  onResend?: () => void;
  onVerify?: (otp: string) => void;
}

function validateEmail(value: string) {
  if (!value.trim()) return 'This field may not be blank.';
  const normalizedEmail = value.trim();
  const atIndex = normalizedEmail.indexOf('@');
  return atIndex > 0 && atIndex < normalizedEmail.length - 1 && !/\s/.test(normalizedEmail)
    ? ''
    : 'Enter a valid email address.';
}

function validateSignupField(field: SignupField, value: string, values: FormValues) {
  if (field === 'email') return validateEmail(value);
  if (field === 'full_name') {
    const name = value.trim().replace(/\s+/g, ' ');
    if (!name) return 'This field may not be blank.';
    if (name.length > 150) return 'Ensure this field has no more than 150 characters.';
    if (name.length < 2) return 'Full name must contain at least 2 characters.';
    return [...name].every((character) => /[\p{L}\s.'’\-]/u.test(character))
      ? ''
      : 'Full name contains invalid characters.';
  }
  if (field === 'phone') {
    if (!value.trim()) return 'This field may not be blank.';
    let phone = value.trim();
    if (phone.startsWith('+91')) phone = phone.slice(3);
    else if (phone.startsWith('91') && phone.length === 12) phone = phone.slice(2);
    return /^[6-9]\d{9}$/.test(phone) ? '' : 'Enter a valid 10-digit Indian mobile number.';
  }
  if (field === 'password') {
    if (!value) return 'This field may not be blank.';
    if (value.length < 8) return 'Password must contain at least 8 characters.';
    if (!/[A-Z]/.test(value)) return 'Password must contain an uppercase letter.';
    if (!/[a-z]/.test(value)) return 'Password must contain a lowercase letter.';
    if (!/\d/.test(value)) return 'Password must contain a number.';
    if (!/[^A-Za-z0-9]/.test(value)) return 'Password must contain a special character.';
    return '';
  }
  if (!value) return 'This field may not be blank.';
  return value === values.password ? '' : 'Passwords do not match.';
}

function validateOtp(value: string) {
  if (!value) return 'This field may not be blank.';
  return /^\d{6}$/.test(value) ? '' : 'Enter the 6-digit verification code.';
}

const GoogleIcon = () => (
  <svg xmlns="http://www.w3.org/2000/svg" className="h-5 w-5" viewBox="0 0 48 48" aria-hidden="true">
    <path fill="#FFC107" d="M43.611 20.083H42V20H24v8h11.303c-1.649 4.657-6.08 8-11.303 8-6.627 0-12-5.373-12-12s5.373-12 12-12c3.059 0 5.842 1.154 7.961 3.039l5.657-5.657C34.046 6.053 29.268 4 24 4 12.955 4 4 12.955 4 24s8.955 20 20 20 20-8.955 20-20c0-2.641-.21-5.236-.611-7.743z" />
    <path fill="#FF3D00" d="M6.306 14.691l6.571 4.819C14.655 15.108 18.961 12 24 12c3.059 0 5.842 1.154 7.961 3.039l5.657-5.657C34.046 6.053 29.268 4 24 4 16.318 4 9.656 8.337 6.306 14.691z" />
    <path fill="#4CAF50" d="M24 44c5.166 0 9.86-1.977 13.409-5.192l-6.19-5.238C29.211 35.091 26.715 36 24 36c-5.202 0-9.619-3.317-11.283-7.946l-6.522 5.025C9.505 39.556 16.227 44 24 44z" />
    <path fill="#1976D2" d="M43.611 20.083H42V20H24v8h11.303c-.792 2.237-2.231 4.166-4.087 5.571l6.19 5.238C42.022 35.026 44 30.038 44 24c0-2.641-.21-5.236-.611-7.743z" />
  </svg>
);

function GlassInputWrapper({ children, invalid = false }: { children: React.ReactNode; invalid?: boolean }) {
  return <div className={invalid ? 'sign-in-glass-input sign-in-glass-input--invalid' : 'sign-in-glass-input'}>{children}</div>;
}

function TestimonialCard({ testimonial, delay }: { testimonial: Testimonial; delay: string }) {
  return (
    <article className={`sign-in-testimonial animate-testimonial ${delay} flex w-64 items-start gap-3 rounded-3xl border p-5 shadow-lg backdrop-blur-xl`}>
      <img src={testimonial.avatarSrc} className="h-10 w-10 rounded-2xl object-cover" alt="" />
      <div className="text-sm leading-snug">
        <p className="mb-1 font-medium">{testimonial.name}</p>
        <p className="text-muted-foreground">{testimonial.handle}</p>
        <p className="mt-1 text-foreground/80">{testimonial.text}</p>
        <span className="mt-2 inline-block text-[10px] font-semibold uppercase tracking-wide text-primary">Demo testimonial</span>
      </div>
    </article>
  );
}

function SharedAuthPage({
  mode,
  title,
  description,
  heroImageSrc,
  testimonials = [],
  statusMessage,
  isSubmitting = false,
  fieldErrors = {},
  email = '',
  onSubmit,
  onFieldChange,
  onGoogleSignIn,
  onResetPassword,
  onCreateAccount,
  onNavigateLogin,
  onNavigateLabel = 'Back to sign in',
  expiresAt,
  resendAvailableAt,
  isResending = false,
  onResend,
}: SharedPageProps & { mode: 'login' | 'signup' | 'verify'; email?: string; expiresAt?: string; resendAvailableAt?: string; isResending?: boolean; onResend?: () => void }) {
  const [values, setValues] = useState<FormValues>(mode === 'login' ? { email: '', password: '' } : mode === 'signup' ? { full_name: '', email: '', phone: '', password: '', confirm_password: '' } : { otp: '' });
  const [touched, setTouched] = useState<Partial<Record<FormField, boolean>>>({});
  const [submitted, setSubmitted] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const otpInputRefs = useRef<Array<HTMLInputElement | null>>([]);
  const [currentTime, setCurrentTime] = useState(Date.now());

  React.useEffect(() => {
    if (mode !== 'verify') return undefined;
    const timer = window.setInterval(() => setCurrentTime(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [mode]);

  const fields: FormField[] = mode === 'login'
    ? ['email', 'password']
    : mode === 'signup'
      ? ['full_name', 'email', 'phone', 'password', 'confirm_password']
      : [];

  const otpValue = values.otp || '';
  const otpError = mode === 'verify' && (touched.otp || submitted)
    ? fieldErrors.otp || validateOtp(otpValue)
    : fieldErrors.otp || '';
  const secondsUntilExpiry = expiresAt ? Math.max(0, Math.ceil((Date.parse(expiresAt) - currentTime) / 1000)) : 0;
  const secondsUntilResend = resendAvailableAt ? Math.max(0, Math.ceil((Date.parse(resendAvailableAt) - currentTime) / 1000)) : 0;
  const isExpired = Boolean(expiresAt) && secondsUntilExpiry === 0;

  function updateOtp(nextOtp: string) {
    const digits = nextOtp.replace(/\D/g, '').slice(0, 6);
    setValues((current) => ({ ...current, otp: digits }));
    onFieldChange?.('otp');
  }

  function handleOtpBoxChange(index: number, rawValue: string) {
    const digits = rawValue.replace(/\D/g, '');
    if (digits.length > 1) {
      const nextOtp = (values.otp || '').split('');
      digits.split('').forEach((digit, offset) => { if (index + offset < 6) nextOtp[index + offset] = digit; });
      updateOtp(nextOtp.join(''));
      otpInputRefs.current[Math.min(index + digits.length, 5)]?.focus();
      return;
    }
    const nextOtp = (values.otp || '').split('');
    nextOtp[index] = digits;
    updateOtp(nextOtp.join(''));
    if (digits && index < 5) otpInputRefs.current[index + 1]?.focus();
  }

  function handleOtpKeyDown(index: number, event: React.KeyboardEvent<HTMLInputElement>) {
    if (event.key === 'Backspace' && !otpValue[index] && index > 0) {
      otpInputRefs.current[index - 1]?.focus();
    } else if (event.key === 'ArrowLeft' && index > 0) {
      event.preventDefault();
      otpInputRefs.current[index - 1]?.focus();
    } else if (event.key === 'ArrowRight' && index < 5) {
      event.preventDefault();
      otpInputRefs.current[index + 1]?.focus();
    }
  }

  function getFieldError(field: FormField) {
    const value = values[field] || '';
    let localError = '';
    if (touched[field] || submitted) {
      if (mode === 'login') {
        localError = field === 'email' ? validateEmail(value) : value ? '' : 'This field may not be blank.';
      } else if (mode === 'signup') {
        localError = validateSignupField(field as SignupField, value, values);
      } else {
        localError = validateOtp(value);
      }
    }
    return fieldErrors[field] || localError;
  }

  function updateField(field: FormField, value: string) {
    const nextValues = { ...values, [field]: value };
    setValues(nextValues);
    onFieldChange?.(field);
    if ((touched[field] || submitted) && mode === 'signup' && field === 'password') {
      setTouched((current) => ({ ...current, confirm_password: true }));
    }
  }

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitted(true);
    setTouched(Object.fromEntries(fields.map((field) => [field, true])));
    const hasError = mode === 'verify' ? Boolean(validateOtp(otpValue)) : fields.some((field) => {
      if (mode === 'login') return field === 'email' ? validateEmail(values.email || '') : !(values.password || '');
      if (mode === 'signup') return Boolean(validateSignupField(field as SignupField, values[field] || '', values));
      return Boolean(validateOtp(values.otp || ''));
    });
    if (hasError) return;
    onSubmit?.(mode === 'verify' ? { ...values, otp: otpValue } : values);
  }

  function renderField(field: FormField, index: number) {
    const error = getFieldError(field);
    const value = values[field] || '';
    const id = mode === 'login'
      ? `sign-in-${field}`
      : `auth-${mode}-${field.replace('_', '-')}`;
    const errorId = `${id}-error`;
    const labels: Record<FormField, string> = {
      full_name: 'Full name', email: 'Email address', phone: 'Phone number',
      password: 'Password', confirm_password: 'Confirm password', otp: 'Verification code',
    };
    const placeholders: Record<FormField, string> = {
      full_name: 'Enter your full name', email: 'Enter your email address', phone: 'Enter your 10-digit mobile number',
      password: mode === 'login' ? 'Enter your password' : 'Create a password',
      confirm_password: 'Re-enter your password', otp: 'Enter the 6-digit code',
    };
    const type = field === 'email' ? 'email' : field === 'phone' || field === 'otp' ? 'tel' : field === 'password' || field === 'confirm_password' ? 'password' : 'text';
    const actualType = field === 'password' && showPassword || field === 'confirm_password' && showConfirmPassword ? 'text' : type;
    const animationDelayClass = [
      'animate-delay-300', 'animate-delay-400', 'animate-delay-500',
      'animate-delay-600', 'animate-delay-700', 'animate-delay-800',
    ][Math.min(index, 5)];

    return (
      <div className={`animate-element ${animationDelayClass}`} key={field}>
        <label htmlFor={id} className="mb-2 block text-sm font-medium text-muted-foreground">{labels[field]}</label>
        <GlassInputWrapper invalid={Boolean(error)}>
          <div className={field === 'password' || field === 'confirm_password' ? 'relative' : undefined}>
            <input
              id={id}
              name={field}
              type={actualType}
              inputMode={field === 'phone' || field === 'otp' ? 'numeric' : undefined}
              autoComplete={field === 'password' ? (mode === 'login' ? 'current-password' : 'new-password') : field === 'confirm_password' ? 'new-password' : field === 'otp' ? 'one-time-code' : field}
              maxLength={field === 'full_name' ? 150 : field === 'email' ? 254 : field === 'phone' ? 16 : field === 'otp' ? 6 : undefined}
              value={value}
              onChange={(event) => updateField(field, event.target.value)}
              onBlur={() => setTouched((current) => ({ ...current, [field]: true }))}
              aria-invalid={Boolean(error)}
              aria-describedby={error ? errorId : undefined}
              placeholder={placeholders[field]}
              className={`w-full rounded-2xl bg-transparent p-4 text-sm focus:outline-none ${field === 'password' || field === 'confirm_password' ? 'pr-12' : ''}`}
            />
            {(field === 'password' || field === 'confirm_password') && (
              <button
                type="button"
                aria-label={(field === 'password' ? showPassword : showConfirmPassword) ? `Hide ${field === 'password' ? 'password' : 'confirm password'}` : `Show ${field === 'password' ? 'password' : 'confirm password'}`}
                aria-pressed={field === 'password' ? showPassword : showConfirmPassword}
                onClick={() => field === 'password' ? setShowPassword((visible) => !visible) : setShowConfirmPassword((visible) => !visible)}
                className="absolute inset-y-0 right-3 flex items-center text-muted-foreground transition-colors hover:text-foreground"
              >
                {(field === 'password' ? showPassword : showConfirmPassword) ? <EyeOff className="h-5 w-5" aria-hidden="true" /> : <Eye className="h-5 w-5" aria-hidden="true" />}
              </button>
            )}
          </div>
        </GlassInputWrapper>
        {field === 'password' && mode === 'signup' && <p className="mt-2 text-xs text-muted-foreground">Use at least 8 characters with uppercase and lowercase letters, a number, and a special character.</p>}
        {error && <p className="sign-in-field-error" id={errorId}><span aria-hidden="true">!</span>{error}</p>}
      </div>
    );
  }

  return (
    <main className="flex min-h-dvh w-full flex-col font-sans md:flex-row">
      <section className={`flex flex-1 items-center justify-center p-6 sm:p-8 ${mode === 'signup' ? 'signup-compact' : ''}`} aria-labelledby={`auth-${mode}-title`}>
        <div className="w-full max-w-md">
          <a className="brand-capsule mb-7" href="/" aria-label="Fixora home"><img src="/assets/fixora-logo-white.png" alt="Fixora" /></a>
          <div className={`flex flex-col ${mode === 'signup' ? 'gap-3' : 'gap-6'}`}>
            <h1 id={`auth-${mode}-title`} className="animate-element animate-delay-100 text-4xl font-semibold leading-tight md:text-5xl">{title}</h1>
            <p className="animate-element animate-delay-200 text-muted-foreground">{description}</p>
            <form className={mode === 'signup' ? 'signup-compact-form space-y-3' : 'space-y-5'} onSubmit={handleSubmit} noValidate>
              {mode === 'verify' && <p className="text-sm text-muted-foreground">Enter the six-digit code sent to <strong>{email}</strong>.</p>}
              {mode === 'verify' ? <div className="animate-element animate-delay-300">
                <label className="mb-2 block text-sm font-medium text-muted-foreground" id="auth-verify-otp-label">Verification code</label>
                <div className="flex justify-between gap-2 sm:gap-3" role="group" aria-labelledby="auth-verify-otp-label" aria-describedby={otpError ? 'auth-verify-otp-error' : undefined}>
                  {Array.from({ length: 6 }, (_, index) => (
                    <input
                      key={index}
                      ref={(element) => { otpInputRefs.current[index] = element; }}
                      id={`auth-verify-otp-${index + 1}`}
                      aria-label={`Verification code digit ${index + 1}`}
                      aria-invalid={Boolean(otpError)}
                      autoComplete={index === 0 ? 'one-time-code' : 'off'}
                      inputMode="numeric"
                      pattern="[0-9]*"
                      type="text"
                      maxLength={index === 0 ? 6 : 1}
                      value={otpValue[index] || ''}
                      onChange={(event) => handleOtpBoxChange(index, event.target.value)}
                      onKeyDown={(event) => handleOtpKeyDown(index, event)}
                      onPaste={(event) => {
                        event.preventDefault();
                        const pasted = event.clipboardData.getData('text').replace(/\D/g, '').slice(0, 6);
                        updateOtp(pasted);
                        otpInputRefs.current[Math.min(pasted.length, 5)]?.focus();
                      }}
                      onBlur={() => setTouched((current) => ({ ...current, otp: true }))}
                      className={`otp-digit-input h-14 min-w-0 flex-1 rounded-xl border bg-transparent text-center text-xl font-semibold text-foreground focus:outline-none focus-visible:ring-2 focus-visible:ring-primary ${otpError ? 'otp-digit-input--invalid' : ''}`}
                    />
                  ))}
                </div>
                {otpError && <p className="sign-in-field-error" id="auth-verify-otp-error"><span aria-hidden="true">!</span>{otpError}</p>}
              </div> : fields.map(renderField)}
              {mode === 'login' && <div className="animate-element animate-delay-500 flex justify-end text-sm"><button type="button" onClick={onResetPassword} className="text-primary transition-colors hover:underline">Reset password</button></div>}
              <button type="submit" disabled={isSubmitting || (mode === 'verify' && isExpired)} aria-busy={isSubmitting} className="sign-in-submit-btn animate-element animate-delay-600 w-full"><span>{mode === 'login' ? 'Sign in' : mode === 'signup' ? 'Create account' : 'Verify email'}</span></button>
              {mode === 'verify' && <div className="mt-4 flex flex-col items-center gap-4">
                <p className="text-center text-xs text-muted-foreground" aria-live="polite">
                  {isExpired ? 'This verification code has expired.' : `Code expires in ${Math.floor(secondsUntilExpiry / 60)}:${String(secondsUntilExpiry % 60).padStart(2, '0')}.`}
                </p>
                <button type="button" onClick={onResend} disabled={isResending || secondsUntilResend > 0} className="text-sm font-medium text-primary transition-colors hover:underline disabled:cursor-not-allowed disabled:opacity-60">
                  {isResending ? 'Sending code…' : secondsUntilResend > 0 ? `Resend code in ${Math.floor(secondsUntilResend / 60)}:${String(secondsUntilResend % 60).padStart(2, '0')}` : 'Resend code'}
                </button>
              </div>}
            </form>
            <p role="status" aria-live="polite" className="min-h-5 text-center text-xs text-muted-foreground">{statusMessage}</p>
            {mode === 'login' && <>
              <div className="animate-element animate-delay-700 relative flex items-center justify-center" aria-hidden="true"><span className="w-full border-t border-border" /><span className="absolute bg-background px-4 text-sm text-muted-foreground">Or continue with</span></div>
              <button type="button" onClick={onGoogleSignIn} className="animate-element animate-delay-800 flex w-full items-center justify-center gap-3 rounded-2xl border border-border py-4 transition-colors hover:bg-secondary"><GoogleIcon />Continue with Google</button>
              <p className="animate-element animate-delay-900 text-center text-sm text-muted-foreground">New to Fixora?{' '}<button type="button" onClick={onCreateAccount} className="text-primary transition-colors hover:underline">Create account</button></p>
            </>}
            {mode === 'signup' && <p className="text-center text-sm text-muted-foreground">Already have an account?{' '}<a href="/login" className="text-primary transition-colors hover:underline">Sign in</a></p>}
            {mode === 'verify' && <p className="text-center text-sm text-muted-foreground">Wrong email? <a href="/signup" className="text-primary transition-colors hover:underline">Return to signup</a></p>}
            {mode !== 'login' && <button type="button" onClick={onNavigateLogin} className="text-center text-sm text-primary transition-colors hover:underline">{onNavigateLabel}</button>}
          </div>
        </div>
      </section>
      {heroImageSrc && <section className="relative hidden flex-1 p-4 md:block" aria-label="Fixora home service welcome image">
        <img src={heroImageSrc} alt="Bright, comfortable home interior" className="animate-slide-right animate-delay-300 absolute inset-4 h-[calc(100%-2rem)] w-[calc(100%-2rem)] rounded-3xl object-cover" />
        {testimonials.length > 0 && <div className="absolute bottom-8 left-1/2 flex w-full -translate-x-1/2 justify-center gap-4 px-8">
          <TestimonialCard testimonial={testimonials[0]} delay="animate-delay-1000" />
          {testimonials[1] && <div className="hidden xl:flex"><TestimonialCard testimonial={testimonials[1]} delay="animate-delay-1200" /></div>}
          {testimonials[2] && <div className="hidden 2xl:flex"><TestimonialCard testimonial={testimonials[2]} delay="animate-delay-1400" /></div>}
        </div>}
      </section>}
    </main>
  );
}

export const SignInPage: React.FC<SignInPageProps> = (props) => (
  <SharedAuthPage
    mode="login"
    {...props}
    title={props.title ?? <span className="font-light tracking-tighter">Welcome</span>}
    description={props.description ?? 'Access your account and continue with Fixora.'}
    onSubmit={(values) => props.onSignIn?.({ email: values.email || '', password: values.password || '' })}
  />
);

export const SignUpPage: React.FC<SignUpPageProps> = (props) => (
  <SharedAuthPage
    mode="signup"
    {...props}
    title={props.title ?? <span className="font-light tracking-tighter">Create your account</span>}
    description={props.description ?? 'Join Fixora to get reliable help for your home.'}
    onSubmit={(values) => props.onSignUp?.({ full_name: values.full_name || '', email: values.email || '', phone: values.phone || '', password: values.password || '', confirm_password: values.confirm_password || '' })}
  />
);

export const VerifyEmailPage: React.FC<VerifyEmailPageProps> = (props) => (
  <SharedAuthPage
    mode="verify"
    {...props}
    title={props.title ?? <span className="font-light tracking-tighter">Verify your email</span>}
    description={props.description ?? 'One last step to activate your Fixora account.'}
    expiresAt={props.expiresAt}
    resendAvailableAt={props.resendAvailableAt}
    isResending={props.isResending}
    onResend={props.onResend}
    onSubmit={(values) => props.onVerify?.(values.otp || '')}
  />
);

export default SignInPage;
