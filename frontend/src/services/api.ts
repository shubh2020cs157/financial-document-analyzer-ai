import axios from "axios";

const API_BASE_URL = "http://localhost:8000/api/v1";

// Create axios instance
const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

// Add request interceptor to include auth token
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem("token");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Add response interceptor to handle auth errors
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem("token");
      localStorage.removeItem("user");
      window.location.href = "/login";
    }
    return Promise.reject(error);
  }
);

// Types
export interface User {
  id: string;
  email: string;
  username: string;
  role: string;
  is_active: boolean;
  created_at: string;
  last_login?: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  username: string;
  password: string;
  role: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user_info: User;
}

export interface Document {
  id: string;
  filename: string;
  original_filename: string;
  file_size: number;
  file_type: string;
  uploaded_at: string;
  metadata: Record<string, any>;
}

export interface Analysis {
  id: string;
  document_id: string;
  query: string;
  status: string;
  result?: Record<string, any>;
  error_message?: string;
  created_at: string;
  completed_at?: string;
  processing_time?: number;
}

// Auth API
export const authAPI = {
  login: async (data: LoginRequest): Promise<LoginResponse> => {
    const response = await api.post("/auth/login", data);
    return response.data;
  },

  register: async (data: RegisterRequest): Promise<User> => {
    const response = await api.post("/auth/register", data);
    return response.data;
  },

  getProfile: async (): Promise<User> => {
    const response = await api.get("/users/profile");
    return response.data;
  },
};

// Documents API
export const documentsAPI = {
  upload: async (file: File): Promise<Document> => {
    const formData = new FormData();
    formData.append("file", file);

    const response = await api.post("/documents/upload", formData, {
      headers: {
        "Content-Type": "multipart/form-data",
      },
    });
    return response.data;
  },

  list: async (): Promise<Document[]> => {
    const response = await api.get("/documents");
    return response.data;
  },
};

// Analysis API
export const analysisAPI = {
  analyze: async (documentId: string, query: string): Promise<Analysis> => {
    const formData = new FormData();
    formData.append("query", query);

    const response = await api.post(
      `/documents/${documentId}/analyze`,
      formData,
      {
        headers: {
          "Content-Type": "multipart/form-data",
        },
      }
    );
    return response.data;
  },

  list: async (): Promise<Analysis[]> => {
    const response = await api.get("/analyses");
    return response.data;
  },

  get: async (analysisId: string): Promise<Analysis> => {
    const response = await api.get(`/analyses/${analysisId}`);
    return response.data;
  },

  delete: async (
    analysisId: string
  ): Promise<{ message: string; deleted_items: string[] }> => {
    const response = await api.delete(`/analyses/${analysisId}`);
    return response.data;
  },
};

// Health check
export const healthAPI = {
  check: async (): Promise<{ status: string; timestamp: string }> => {
    const response = await api.get("/health");
    return response.data;
  },
};

export default api;
