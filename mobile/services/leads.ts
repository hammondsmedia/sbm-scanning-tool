import { api } from './api';
import {
  CropRect,
  ExtractedInfo,
  Lead,
  LeadListItem,
  Message,
  SMSDraft,
} from '../types';

export const leadsService = {
  async list(params?: { status?: string; search?: string }): Promise<LeadListItem[]> {
    const response = await api.get<LeadListItem[]>('/leads', { params });
    return response.data;
  },

  async get(id: string): Promise<Lead> {
    const response = await api.get<Lead>(`/leads/${id}`);
    return response.data;
  },

  async create(
    imageUri: string,
    crop?: CropRect,
    onUploadProgress?: (progress: number) => void
  ): Promise<Lead> {
    const formData = new FormData();

    // Determine file type from URI
    const uriParts = imageUri.split('.');
    const fileType = uriParts[uriParts.length - 1]?.toLowerCase() || 'jpg';
    const mimeType = fileType === 'png' ? 'image/png' : 'image/jpeg';

    // Append image
    formData.append('image', {
      uri: imageUri,
      name: `scan.${fileType}`,
      type: mimeType,
    } as unknown as Blob);

    // Append crop coordinates if provided
    if (crop) {
      formData.append('crop_x', String(crop.x));
      formData.append('crop_y', String(crop.y));
      formData.append('crop_width', String(crop.width));
      formData.append('crop_height', String(crop.height));
    }

    const response = await api.post<Lead>('/leads', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      onUploadProgress: (progressEvent) => {
        if (onUploadProgress && progressEvent.total) {
          const progress = Math.round((progressEvent.loaded * 100) / progressEvent.total);
          onUploadProgress(progress);
        }
      },
    });

    return response.data;
  },

  async patch(id: string, data: { edited_json?: ExtractedInfo }): Promise<Lead> {
    const response = await api.patch<Lead>(`/leads/${id}`, data);
    return response.data;
  },

  async approve(id: string, chosenCandidateId?: string): Promise<Lead> {
    const response = await api.post<Lead>(`/leads/${id}/approve`, {
      action: 'approve',
      chosen_candidate_id: chosenCandidateId || null,
    });
    return response.data;
  },

  async reject(id: string): Promise<Lead> {
    const response = await api.post<Lead>(`/leads/${id}/approve`, {
      action: 'reject',
    });
    return response.data;
  },

  async rerun(id: string): Promise<Lead> {
    const response = await api.post<Lead>(`/leads/${id}/rerun`);
    return response.data;
  },

  async draftSMS(id: string): Promise<SMSDraft> {
    const response = await api.post<SMSDraft>(`/leads/${id}/draft-sms`);
    return response.data;
  },

  async sendSMS(id: string, to: string, body: string): Promise<Message> {
    const response = await api.post<Message>(`/leads/${id}/send-sms`, { to, body });
    return response.data;
  },

  async getMessages(id: string): Promise<Message[]> {
    const response = await api.get<Message[]>(`/leads/${id}/messages`);
    return response.data;
  },
};
