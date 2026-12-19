import axios from 'axios';

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/v1',
  headers: { Accept: 'application/json' },
  timeout: 15_000,
});

export function withMocks(): boolean {
  return import.meta.env.VITE_USE_MOCKS === 'true';
}

apiClient.interceptors.request.use((config) => {
  const token = window.localStorage.getItem('firstgear_access_token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (axios.isAxiosError(error) && error.response?.status === 401) {
      window.localStorage.removeItem('firstgear_access_token');
      window.dispatchEvent(new CustomEvent('firstgear:unauthorized'));
    }
    return Promise.reject(error);
  },
);
