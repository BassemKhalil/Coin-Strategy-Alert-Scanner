import { API_BASE } from '../config';

export async function api(endpoint, options = {}) {
  const response = await fetch(`${API_BASE}${endpoint}`, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    // Use user-friendly message from backend errors module
    const message = error.message || error.detail || response.statusText;
    const err = new Error(message);
    err.code = error.code || 'UNKNOWN_ERROR';
    err.status = response.status;
    throw err;
  }
  return response.json();
}
