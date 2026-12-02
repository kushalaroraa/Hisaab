import axios from 'axios';
import { Invoice, DashboardStats, User, RecalculateResponse, ReportsSummary } from '../types';

const getApiBaseUrl = (): string => {
  const envUrl = import.meta.env.VITE_API_BASE_URL;
  if (!envUrl) return '/api';
  const clean = envUrl.trim().replace(/\/+$/, '');
  // Automatically ensure /api prefix is present even if user entered bare host
  return clean.endsWith('/api') ? clean : `${clean}/api`;
};

export const apiClient = axios.create({
  baseURL: getApiBaseUrl(),
});

// Attach JWT token to all requests if present
apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('hisab_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Authentication APIs
export const authApi = {
  login: async (email: string, password: string): Promise<{ access_token: string; user: User }> => {
    const response = await apiClient.post('/auth/login', { email, password });
    return response.data;
  },
  register: async (email: string, password: string, full_name: string, business_name?: string): Promise<{ access_token: string; user: User }> => {
    const response = await apiClient.post('/auth/register', { email, password, full_name, business_name });
    return response.data;
  },
  me: async (): Promise<User> => {
    const response = await apiClient.get('/auth/me');
    return response.data;
  },
};

// Invoice APIs
export const invoiceApi = {
  list: async (params?: { search?: string; status?: string; sort_by?: string; include_demo?: boolean }): Promise<Invoice[]> => {
    const response = await apiClient.get('/invoices', { params });
    return response.data;
  },
  getById: async (id: string): Promise<Invoice> => {
    const response = await apiClient.get(`/invoices/${id}`);
    return response.data;
  },
  upload: async (file: File): Promise<Invoice> => {
    const formData = new FormData();
    formData.append('file', file);
    const response = await apiClient.post('/invoices/upload', formData);
    return response.data;
  },
  update: async (id: string, invoiceData: Partial<Invoice>): Promise<Invoice> => {
    const response = await apiClient.put(`/invoices/${id}`, invoiceData);
    return response.data;
  },
  confirmReview: async (id: string, invoiceData?: Partial<Invoice>): Promise<Invoice> => {
    const response = await apiClient.post(`/invoices/${id}/confirm-review`, invoiceData ?? null);
    return response.data;
  },
  fetchFileBlob: async (id: string, download = false): Promise<Blob> => {
    const response = await apiClient.get(`/invoices/${id}/file`, {
      params: download ? { download: true } : undefined,
      responseType: 'blob',
    });
    return response.data;
  },
  delete: async (id: string): Promise<void> => {
    await apiClient.delete(`/invoices/${id}`);
  },
  recalculate: async (id: string): Promise<RecalculateResponse> => {
    const response = await apiClient.post(`/invoices/${id}/recalculate`);
    return response.data;
  },
  recalculatePreview: async (payload: any): Promise<RecalculateResponse> => {
    const response = await apiClient.post('/invoices/recalculate-preview', payload);
    return response.data;
  },
  reprocess: async (id: string, force_overwrite_corrections = false): Promise<Invoice> => {
    const response = await apiClient.post(`/invoices/${id}/reprocess`, {
      force_overwrite_corrections,
    });
    return response.data;
  },
};

// Analytics & Reports APIs
export const analyticsApi = {
  getStats: async (include_demo = true): Promise<DashboardStats> => {
    const response = await apiClient.get('/analytics/stats', { params: { include_demo } });
    return response.data;
  },
  clearDemoData: async (): Promise<{ message: string; deleted_count: number }> => {
    const response = await apiClient.post('/analytics/clear-demo-data');
    return response.data;
  },
  seedDemoData: async (): Promise<{ message: string; created_count: number }> => {
    const response = await apiClient.post('/analytics/seed-demo-data');
    return response.data;
  },
};

export const reportsApi = {
  getSummary: async (params?: { date_range?: string; include_demo?: boolean }): Promise<ReportsSummary> => {
    const response = await apiClient.get('/reports/summary', { params });
    return response.data;
  },
  getTaxSummary: async (include_demo = true): Promise<any> => {
    const response = await apiClient.get('/reports/tax-summary', { params: { include_demo } });
    return response.data;
  },
  export: async (params: { format: 'csv' | 'xlsx'; report_type: string; date_range: string; include_demo?: boolean }): Promise<Blob> => {
    const response = await apiClient.get('/reports/export', {
      params,
      responseType: 'blob',
    });
    return response.data;
  },
};
