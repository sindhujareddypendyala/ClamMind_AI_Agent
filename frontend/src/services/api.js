import axios from 'axios';

// Short-lived JWT access token stored strictly in JS memory (never localStorage)
let inMemoryAccessToken = null;
let onAuthExpiredCallback = null;
const networkListeners = new Set();

export function setAccessToken(token) {
  inMemoryAccessToken = token || null;
}

export function getAccessToken() {
  return inMemoryAccessToken;
}

export function setOnAuthExpired(cb) {
  onAuthExpiredCallback = cb;
}

export function subscribeNetworkStatus(listener) {
  networkListeners.add(listener);
  return () => networkListeners.delete(listener);
}

function notifyNetworkStatus(status) {
  networkListeners.forEach((fn) => {
    try {
      fn(status);
    } catch {
      // ignore listener errors
    }
  });
}

const API_BASE = import.meta.env.VITE_API_URL || '/api';

const api = axios.create({
  baseURL: API_BASE,
  headers: {
    'Content-Type': 'application/json',
  },
  withCredentials: true,
  timeout: 35000,
});

// Request interceptor: attach in-memory Bearer token
api.interceptors.request.use((config) => {
  if (inMemoryAccessToken) {
    config.headers['Authorization'] = `Bearer ${inMemoryAccessToken}`;
  }
  return config;
});

// Response interceptor: network status & silent httpOnly-cookie refresh on 401
let isRefreshing = false;
let failedQueue = [];

const processQueue = (error, token = null) => {
  failedQueue.forEach((prom) => {
    if (error) {
      prom.reject(error);
    } else {
      prom.resolve(token);
    }
  });
  failedQueue = [];
};

api.interceptors.response.use(
  (response) => {
    notifyNetworkStatus('ok');
    return response;
  },
  async (error) => {
    const originalRequest = error.config || {};
    const status = error.response?.status;

    // Detect transient network failures or cold-start proxy errors
    if (!error.response || status === 502 || status === 503 || status === 504) {
      notifyNetworkStatus('reconnecting');
    }

    const url = originalRequest.url || '';
    const isAuthEndpoint =
      url.includes('/auth/login') ||
      url.includes('/auth/register') ||
      url.includes('/auth/signup') ||
      url.includes('/auth/demo') ||
      url.includes('/auth/refresh');

    if (status === 401 && !originalRequest._retry && !isAuthEndpoint) {
      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        })
          .then((token) => {
            originalRequest.headers['Authorization'] = `Bearer ${token}`;
            return api(originalRequest);
          })
          .catch((err) => Promise.reject(err));
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        const res = await axios.post(
          `${API_BASE}/auth/refresh`,
          {},
          { withCredentials: true, timeout: 30000 }
        );
        const { access_token } = res.data || {};
        if (access_token) {
          setAccessToken(access_token);
          notifyNetworkStatus('ok');
          originalRequest.headers['Authorization'] = `Bearer ${access_token}`;
          processQueue(null, access_token);
          return api(originalRequest);
        }
        throw new Error('No access token returned');
      } catch (refreshErr) {
        processQueue(refreshErr, null);
        setAccessToken(null);
        if (onAuthExpiredCallback) {
          onAuthExpiredCallback();
        }
        return Promise.reject(refreshErr);
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject(error);
  }
);

export const authAPI = {
  register: (data) => api.post('/auth/register', data).then((res) => res.data),
  login: (data) => api.post('/auth/login', data).then((res) => res.data),
  demo: () => api.post('/auth/demo').then((res) => res.data),
  refresh: () => api.post('/auth/refresh').then((res) => res.data),
  logout: () => api.post('/auth/logout').then((res) => res.data),
  getMe: () => api.get('/auth/me').then((res) => res.data),
  forgotPassword: (email) => api.post('/auth/forgot-password', { email }).then((res) => res.data),
  resetPassword: (token, new_password) =>
    api.post('/auth/reset-password', { token, new_password }).then((res) => res.data),
  saveProfile: (data) => api.put('/auth/profile', data).then((res) => res.data),
  deleteMyData: () => api.delete('/auth/my-data').then((res) => res.data),
  getPrivacyNotice: () => api.get('/auth/privacy-notice').then((res) => res.data),
  exportData: (userId) => api.get(`/auth/export/${userId}`).then((res) => res.data),
};

export const chatAPI = {
  getConversations: (limit = 20, offset = 0) =>
    api.get(`/chat/conversations?limit=${limit}&offset=${offset}`).then((res) => {
      const sessions = Array.isArray(res.data) ? res.data : [];
      const total = parseInt(res.headers['x-total-count'] || String(sessions.length), 10);
      const hasMore = res.headers['x-has-more'] === 'true';
      return { sessions, total, hasMore };
    }),
  createConversation: (title) => api.post('/chat/conversations', { title }).then((res) => res.data),
  deleteConversation: (id) => api.delete(`/chat/conversations/${id}`).then((res) => res.data),
  renameConversation: (id, title) =>
    api.post(`/chat/conversations/${id}/rename`, { title }).then((res) => res.data),
  pinConversation: (id) => api.post(`/chat/conversations/${id}/pin`).then((res) => res.data),
  getMessages: (conversationId) =>
    api.get(`/chat/messages?conversation_id=${conversationId}`).then((res) => res.data),
  sendMessage: (conversationId, message) =>
    api.post('/chat/message', { conversation_id: conversationId, message }).then((res) => res.data),
};

export const moodAPI = {
  logMood: (data) => api.post('/mood/log', data).then((res) => res.data),
  getMoodLogs: (days = 30) => api.get(`/mood/logs?days=${days}`).then((res) => res.data),
  predictMood: (days = 30) => api.get(`/mood/predict?days=${days}`).then((res) => res.data),
};

export const plansAPI = {
  getPlans: () => api.get('/plans').then((res) => res.data),
  generatePlan: (planType) => api.post('/plans', { plan_type: planType }).then((res) => res.data),
  generatePersonalizedPlan: (data) =>
    api.post('/plans/generate_personalized', data).then((res) => res.data),
  updatePlan: (id, tasks) => api.put(`/plans/${id}`, { tasks }).then((res) => res.data),
  deletePlan: (id) => api.delete(`/plans/${id}`).then((res) => res.data),
};

export const favoritesAPI = {
  getFavorites: () => api.get('/favorites').then((res) => res.data),
  addFavorite: (type, content) => api.post('/favorites', { type, content }).then((res) => res.data),
  deleteFavorite: (id) => api.delete(`/favorites/${id}`).then((res) => res.data),
};

export const voiceAPI = {
  transcribeAudio: (formData) =>
    api
      .post('/voice/transcribe', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      .then((res) => res.data),
  textToSpeech: (text) =>
    api.post('/voice/tts', { text }, { responseType: 'blob' }).then((res) => res.data),
};

export default api;
