import axios from 'axios';

// Ensure a persistent guest session ID exists in localStorage
export function getOrCreateGuestSessionId() {
  let sid = localStorage.getItem('calmmind_guest_session_id');
  if (!sid) {
    sid = 'guest_' + Math.random().toString(36).substring(2, 15) + '_' + Date.now();
    localStorage.setItem('calmmind_guest_session_id', sid);
  }
  return sid;
}

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '/api',
  headers: {
    'Content-Type': 'application/json',
  },
  withCredentials: true,
});

// Request interceptor: attach Bearer token and Guest Session ID
api.interceptors.request.use(config => {
  try {
    const token = localStorage.getItem('calmmind_access_token');
    if (token) {
      config.headers['Authorization'] = `Bearer ${token}`;
    }

    const guestSid = getOrCreateGuestSessionId();
    config.headers['X-Guest-Session-Id'] = guestSid;

    const user = JSON.parse(localStorage.getItem('calmmind_user') || 'null');
    if (user) {
      if (user.id) {
        config.headers['X-User-Id'] = String(user.id);
      }
      if (user.session_token) {
        config.headers['X-Session-Token'] = String(user.session_token);
      }
    }
  } catch (e) {
    console.error('Error configuring request headers:', e);
  }
  return config;
});

// Response interceptor: silent refresh on 401
let isRefreshing = false;
let failedQueue = [];

const processQueue = (error, token = null) => {
  failedQueue.forEach(prom => {
    if (error) {
      prom.reject(error);
    } else {
      prom.resolve(token);
    }
  });
  failedQueue = [];
};

api.interceptors.response.use(
  response => response,
  async error => {
    const originalRequest = error.config;
    // Only attempt refresh if 401, not already retried, and not an auth endpoint
    if (
      error.response?.status === 401 &&
      !originalRequest._retry &&
      !originalRequest.url?.includes('/auth/login') &&
      !originalRequest.url?.includes('/auth/signup') &&
      !originalRequest.url?.includes('/auth/refresh')
    ) {
      const storedRefreshToken = localStorage.getItem('calmmind_refresh_token');
      if (!storedRefreshToken) {
        return Promise.reject(error);
      }

      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        })
          .then(token => {
            originalRequest.headers['Authorization'] = `Bearer ${token}`;
            return api(originalRequest);
          })
          .catch(err => Promise.reject(err));
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        const res = await axios.post(
          `${import.meta.env.VITE_API_URL || '/api'}/auth/refresh`,
          { refresh_token: storedRefreshToken },
          { withCredentials: true }
        );
        const { access_token, refresh_token: newRefreshToken, user } = res.data;
        if (access_token) {
          localStorage.setItem('calmmind_access_token', access_token);
          if (newRefreshToken) {
            localStorage.setItem('calmmind_refresh_token', newRefreshToken);
          }
          if (user) {
            localStorage.setItem('calmmind_user', JSON.stringify(user));
          }
          api.defaults.headers.common['Authorization'] = `Bearer ${access_token}`;
          originalRequest.headers['Authorization'] = `Bearer ${access_token}`;
          processQueue(null, access_token);
          return api(originalRequest);
        }
      } catch (refreshErr) {
        processQueue(refreshErr, null);
        localStorage.removeItem('calmmind_access_token');
        localStorage.removeItem('calmmind_refresh_token');
        localStorage.removeItem('calmmind_user');
        return Promise.reject(refreshErr);
      } finally {
        isRefreshing = false;
      }
    }
    return Promise.reject(error);
  }
);

export const authAPI = {
  signup: (data) => api.post('/auth/signup', data).then(res => res.data),
  login: (data) => api.post('/auth/login', data).then(res => res.data),
  refresh: (refreshToken) => api.post('/auth/refresh', { refresh_token: refreshToken }).then(res => res.data),
  logout: () => api.post('/auth/logout').then(res => res.data),
  getMe: () => api.get('/auth/me').then(res => res.data),
  forgotPassword: (email) => api.post('/auth/forgot-password', { email }).then(res => res.data),
  resetPassword: (token, new_password) => api.post('/auth/reset-password', { token, new_password }).then(res => res.data),
  verifyEmail: (token) => api.get(`/auth/verify-email?token=${token}`).then(res => res.data),
  importGuestChat: (guestSessionId, title) => api.post('/auth/import-guest-chat', { guest_session_id: guestSessionId, title }).then(res => res.data),
  getProfile: () => api.get('/auth/profile').then(res => res.data),
  saveProfile: (data) => api.post('/auth/profile', data).then(res => res.data),
  deleteProfile: (userId) => api.delete(`/auth/profile/${userId}`).then(res => res.data),
  deleteMyData: () => api.delete('/auth/my-data').then(res => res.data),
  getPrivacyNotice: () => api.get('/auth/privacy-notice').then(res => res.data),
  exportData: (userId) => api.get(`/auth/export/${userId}`).then(res => res.data),
};

export const chatAPI = {
  getConversations: () => api.get('/chat/conversations').then(res => res.data),
  createConversation: (title) => api.post('/chat/conversations', { title }).then(res => res.data),
  deleteConversation: (id) => api.delete(`/chat/conversations/${id}`).then(res => res.data),
  renameConversation: (id, title) => api.post(`/chat/conversations/${id}/rename`, { title }).then(res => res.data),
  pinConversation: (id) => api.post(`/chat/conversations/${id}/pin`).then(res => res.data),
  getMessages: (conversationId) => api.get(conversationId ? `/chat/messages?conversation_id=${conversationId}` : '/chat/messages').then(res => res.data),
  sendMessage: (conversationId, message) => api.post('/chat/message', { conversation_id: conversationId, message }).then(res => res.data),
};

export const moodAPI = {
  logMood: (data) => api.post('/mood/log', data).then(res => res.data),
  getMoodLogs: (days = 30) => api.get(`/mood/logs?days=${days}`).then(res => res.data),
  predictMood: (days = 30) => api.get(`/mood/predict?days=${days}`).then(res => res.data),
};

export const plansAPI = {
  getPlans: () => api.get('/plans').then(res => res.data),
  generatePlan: (planType) => api.post('/plans', { plan_type: planType }).then(res => res.data),
  generatePersonalizedPlan: (data) => api.post('/plans/generate_personalized', data).then(res => res.data),
  updatePlan: (id, tasks) => api.put(`/plans/${id}`, { tasks }).then(res => res.data),
  deletePlan: (id) => api.delete(`/plans/${id}`).then(res => res.data),
};

export const favoritesAPI = {
  getFavorites: () => api.get('/favorites').then(res => res.data),
  addFavorite: (type, content) => api.post('/favorites', { type, content }).then(res => res.data),
  deleteFavorite: (id) => api.delete(`/favorites/${id}`).then(res => res.data),
};

export const voiceAPI = {
  transcribeAudio: (formData) => api.post('/voice/transcribe', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  }).then(res => res.data),
  textToSpeech: (text) => api.post('/voice/tts', { text }, { responseType: 'blob' }).then(res => res.data),
};

export default api;
