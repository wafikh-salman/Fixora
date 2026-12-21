import { apiRequest } from '../lib/apiClient.js';

export async function loginCustomer(email, password) {
  const response = await apiRequest('/accounts/login/', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  });

  return response.data;
}

export async function registerCustomer(registrationData) {
  return apiRequest('/accounts/register/', {
    method: 'POST',
    body: JSON.stringify(registrationData),
  });
}

export async function verifyCustomerRegistration(email, otp) {
  const response = await apiRequest('/accounts/verify-otp/', {
    method: 'POST',
    body: JSON.stringify({ email, otp }),
  });

  return response.data;
}

export async function resendCustomerRegistrationOtp(email) {
  return apiRequest('/accounts/resend-otp/', {
    method: 'POST',
    body: JSON.stringify({ email }),
  });
}

export async function getCustomerProfile() {
  const response = await apiRequest('/accounts/profile/', { protectedRequest: true });
  return response.data;
}

export async function logoutCustomer(accessToken, refreshToken) {
  return apiRequest('/accounts/logout/', {
    method: 'POST',
    headers: { Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify({ refresh: refreshToken }),
  });
}
