const STORAGE_KEY = 'fixora_signup_verification';
const OTP_LIFETIME_SECONDS = 300;
const OTP_RESEND_COOLDOWN_SECONDS = 60;

function isValidContext(context) {
  return Boolean(
    context &&
    typeof context.email === 'string' &&
    context.email &&
    typeof context.expiresAt === 'string' &&
    Number.isFinite(Date.parse(context.expiresAt)),
  );
}

export function saveVerificationContext(context) {
  if (!isValidContext(context)) return;

  const createdAt = new Date(
    Date.parse(context.expiresAt) - OTP_LIFETIME_SECONDS * 1000,
  ).toISOString();
  const resendAvailableAt = context.resendAvailableAt || new Date(
    Date.parse(createdAt) + OTP_RESEND_COOLDOWN_SECONDS * 1000,
  ).toISOString();
  const nextContext = { ...context, createdAt, resendAvailableAt };
  window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(nextContext));
  return nextContext;
}

export function readVerificationContext() {
  try {
    const savedContext = JSON.parse(window.sessionStorage.getItem(STORAGE_KEY) || 'null');
    return isValidContext(savedContext) ? savedContext : null;
  } catch {
    return null;
  }
}

export function clearVerificationContext() {
  window.sessionStorage.removeItem(STORAGE_KEY);
}
