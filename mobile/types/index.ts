export interface User {
  id: string;
  email: string;
  name: string;
  role: 'admin' | 'user';
}

export type LeadStatus =
  | 'pending'
  | 'ocr_processing'
  | 'ocr_complete'
  | 'enriching'
  | 'enrichment_complete'
  | 'approved'
  | 'rejected'
  | 'error';

export const PROCESSING_STATUSES: LeadStatus[] = [
  'pending',
  'ocr_processing',
  'ocr_complete',
  'enriching',
];

export const TERMINAL_STATUSES: LeadStatus[] = [
  'enrichment_complete',
  'approved',
  'rejected',
  'error',
];

export interface ExtractedInfo {
  name?: string;
  phones: string[];
  urls: string[];
  emails: string[];
  address?: string;
  socials: Record<string, string>;
}

export type ConfidenceLevel = 'high' | 'medium' | 'low';

export interface EvidenceJson {
  phones?: string[];
  name?: string;
  address?: string;
  socials?: Record<string, string>;
  bullets?: string[];
}

export interface CandidateSite {
  id: string;
  url: string;
  source_type: 'places' | 'search' | 'manual';
  score: number;
  confidence: ConfidenceLevel;
  evidence_json?: EvidenceJson;
  extracted_site_json?: Record<string, unknown>;
  created_at: string;
}

export interface Lead {
  id: string;
  created_at: string;
  status: LeadStatus;
  status_detail?: string;
  image_url?: string;
  extracted_json?: ExtractedInfo;
  edited_json?: ExtractedInfo;
  chosen_candidate_id?: string;
  do_not_contact: boolean;
  candidate_sites: CandidateSite[];
}

export interface LeadListItem {
  id: string;
  created_at: string;
  status: LeadStatus;
  image_url?: string;
  extracted_name?: string;
  do_not_contact: boolean;
}

export type MessageDirection = 'outbound' | 'inbound';
export type MessageStatus = 'queued' | 'sent' | 'delivered' | 'failed' | 'replied';
export type MessageChannel = 'sms' | 'email';

export interface Message {
  id: string;
  direction: MessageDirection;
  channel: MessageChannel;
  to_value: string;
  from_value: string;
  body: string;
  status: MessageStatus;
  provider_message_id?: string;
  created_at: string;
}

export interface SMSDraft {
  to?: string;
  from_: string;
  body: string;
  template_vars: Record<string, string>;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface CropRect {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface ApiError {
  detail: string;
}
