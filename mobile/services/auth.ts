import { api } from './api';
import { AuthTokenResponse, User } from '../types';

export const authService = {
  async login(email: string, password: string): Promise<AuthTokenResponse> {
    const response = await api.post<AuthTokenResponse>('/auth/login', { email, password });
    return response.data;
  },

  async me(): Promise<User> {
    const response = await api.get<User>('/auth/me');
    return response.data;
  },
};
