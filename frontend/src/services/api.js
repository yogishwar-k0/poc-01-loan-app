import axios from 'axios';

export const API_BASE_URL =
  import.meta.env.REACT_APP_API_BASE_URL || import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

const TOKEN_KEY = 'token';
const USER_KEY = 'user';

export const authStorage = {
  getToken: () => localStorage.getItem(TOKEN_KEY),
  getUser: () => {
    try {
      return JSON.parse(localStorage.getItem(USER_KEY));
    } catch {
      return null;
    }
  },
  save: (token, user) => {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  },
  clear: () => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  },
};

const api = axios.create({ baseURL: API_BASE_URL, timeout: 15000 });

api.interceptors.request.use((config) => {
  const token = authStorage.getToken();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    // Expired/invalid session: drop credentials and bounce to login.
    if (error.response?.status === 401 && authStorage.getToken()) {
      authStorage.clear();
      window.location.assign('/login');
    }
    return Promise.reject(error);
  },
);

/** Turn a FastAPI error (string detail or 422 list) into a readable message. */
export function errorMessage(error) {
  if (!error.response) return `Cannot reach the API at ${API_BASE_URL}.`;
  const detail = error.response.data?.detail;
  if (Array.isArray(detail)) {
    return detail.map((e) => `${e.loc.slice(1).join('.')}: ${e.msg}`).join('; ');
  }
  return detail || `Request failed (${error.response.status})`;
}

export const authApi = {
  login: (email, password) => api.post('/auth/login', { email, password }).then((r) => r.data),
  register: (payload) => api.post('/auth/register', payload).then((r) => r.data),
};

export const applicantsApi = {
  list: (params) => api.get('/applicants', { params }).then((r) => r.data),
  create: (payload) => api.post('/applicants', payload).then((r) => r.data),
};

export const applicationsApi = {
  list: (params) => api.get('/applications', { params }).then((r) => r.data),
  get: (id) => api.get(`/applications/${id}`).then((r) => r.data),
  create: (payload) => api.post('/applications', payload).then((r) => r.data),
  updateStatus: (id, payload) => api.patch(`/applications/${id}/status`, payload).then((r) => r.data),
  addDocument: (id, payload) => api.post(`/applications/${id}/documents`, payload).then((r) => r.data),
  verifyDocument: (id, docId) => api.patch(`/applications/${id}/documents/${docId}/verify`).then((r) => r.data),
};

export const dashboardApi = {
  summary: () => api.get('/dashboard/summary').then((r) => r.data),
};

export default api;
