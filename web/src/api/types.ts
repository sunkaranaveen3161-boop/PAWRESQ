// Types mirroring the backend's OpenAPI schemas (docs/api/openapi.json).
// Timestamps (*_at) are UTC without a "Z"; dates (YYYY-MM-DD) are local calendar dates.

export const ANIMAL_TYPES = ["DOG", "CAT", "COW", "BIRD", "GOAT", "SHEEP", "OTHER"] as const;
export type AnimalType = (typeof ANIMAL_TYPES)[number];

export const EMERGENCY_TYPES = ["INJURED", "ACCIDENT", "SICK", "TRAPPED", "ABANDONED", "IN_DANGER", "OTHER"] as const;
export type EmergencyType = (typeof EMERGENCY_TYPES)[number];

export const EMERGENCY_STATUSES = [
  "SUBMITTED", "AWAITING_RESCUER", "UNDER_REVIEW", "ASSIGNED", "ACCEPTED",
  "ON_THE_WAY", "RESCUED", "UNABLE_TO_RESCUE", "CLOSED",
] as const;
export type EmergencyStatus = (typeof EMERGENCY_STATUSES)[number];

export const ASSIGNMENT_STATUSES = ["PENDING", "NOTIFIED", "ACCEPTED", "REJECTED", "EXPIRED", "CANCELLED", "COMPLETED"] as const;
export type AssignmentStatus = (typeof ASSIGNMENT_STATUSES)[number];

export type UserRole = "USER" | "RESCUER" | "ADMIN";
export type AccountStatus = "ACTIVE" | "INACTIVE";
export type ApprovalStatus = "PENDING" | "APPROVED" | "REJECTED";
export type AvailabilityStatus = "AVAILABLE" | "UNAVAILABLE";
export type AIDescriptionStatus = "PENDING" | "DONE" | "UNCLEAR" | "FAILED" | "DISABLED";
export type LostFoundType = "LOST" | "FOUND";
export type LostFoundStatus = "ACTIVE" | "REUNITED" | "RESOLVED";
export type MatchingStatus = "PENDING" | "DONE" | "FAILED" | "NOT_SUPPORTED" | "DISABLED";
export const GENDERS = ["MALE", "FEMALE", "UNKNOWN"] as const;
export type Gender = (typeof GENDERS)[number];
export const HEALTH_RECORD_TYPES = [
  "VACCINATION", "DEWORMING", "ILLNESS", "TREATMENT", "MEDICATION", "VETERINARY_VISIT", "CHECKUP", "OTHER",
] as const;
export type HealthRecordType = (typeof HEALTH_RECORD_TYPES)[number];
export const REMINDER_TYPES = ["VACCINATION", "DEWORMING", "CHECKUP", "FOLLOW_UP", "CUSTOM"] as const;
export type ReminderType = (typeof REMINDER_TYPES)[number];
export type ReminderStatus = "SCHEDULED" | "SENT" | "DONE";
export const DOCUMENT_TYPES = ["VACCINATION_CERTIFICATE", "PRESCRIPTION", "MEDICAL_REPORT", "VET_VISIT_DOCUMENT", "OTHER"] as const;
export type DocumentType = (typeof DOCUMENT_TYPES)[number];
export type UploadPurpose =
  | "EMERGENCY_IMAGE" | "LOST_FOUND_IMAGE" | "RESCUE_COMPLETION_IMAGE" | "ANIMAL_PHOTO" | "ANIMAL_DOCUMENT";

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface User {
  id: number;
  name: string;
  email: string;
  phone: string | null;
  role: UserRole;
  account_status: AccountStatus;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  expires_in: number;
}

export interface PresignResponse {
  upload_id: number;
  upload_url: string;
  method: string;
  headers: Record<string, string>;
  expires_in: number;
  max_bytes: number;
}

export interface ReportImage {
  upload_id: number;
  purpose: string;
  content_type: string;
  url: string;
  expires_in: number;
}

export interface PersonOut {
  id: number;
  name: string;
  phone: string | null;
}

export interface StatusHistory {
  from_status: EmergencyStatus | null;
  to_status: EmergencyStatus;
  changed_by_user_id: number | null;
  note: string | null;
  created_at: string;
}

export interface EmergencySummary {
  id: number;
  report_code: string;
  animal_type: AnimalType;
  emergency_type: EmergencyType;
  address: string;
  latitude: number;
  longitude: number;
  status: EmergencyStatus;
  assigned_rescuer_id: number | null;
  created_at: string;
  updated_at: string;
}

export interface EmergencyDetail extends EmergencySummary {
  description: string | null;
  contact_phone: string | null;
  ai_description: string | null;
  ai_description_status: AIDescriptionStatus;
  closed_at: string | null;
  reporter: PersonOut;
  assigned_rescuer: PersonOut | null;
  images: ReportImage[];
  history: StatusHistory[];
}

export interface NotificationItem {
  id: number;
  title: string;
  message: string;
  notification_type: string;
  related_entity_type: string | null;
  related_entity_id: number | null;
  is_read: boolean;
  created_at: string;
}

export interface RescuerProfile {
  user_id: number;
  experience: string | null;
  supported_animal_types: AnimalType[];
  address: string | null;
  latitude: number | null;
  longitude: number | null;
  last_location_updated_at: string | null;
  availability_status: AvailabilityStatus;
  approval_status: ApprovalStatus;
  rejection_note: string | null;
  created_at: string;
}

export interface RescuerOut extends RescuerProfile {
  user: User;
}

export interface Assignment {
  id: number;
  emergency_report_id: number;
  rescuer_id: number;
  assignment_status: AssignmentStatus;
  distance_km: number | null;
  assignment_round: number;
  assigned_by_admin_id: number | null;
  notified_at: string;
  responded_at: string | null;
  accepted_at: string | null;
  rejection_reason: string | null;
}

export interface RescuerAssignment extends Assignment {
  report: EmergencySummary;
}

export interface AdminAssignment extends Assignment {
  rescuer_name: string;
}

export interface AvailableRescuer {
  user_id: number;
  name: string;
  phone: string | null;
  distance_km: number | null;
  availability_status: AvailabilityStatus;
  supports_animal_type: boolean;
  location_fresh: boolean;
  busy: boolean;
  eligible: boolean;
}

export interface NotifyResult {
  notified: number;
  radius_km: number;
  status: EmergencyStatus;
}

export interface AdminStats {
  generated_at: string;
  users: { total: number; by_role: Record<UserRole, number>; inactive: number; new_last_7_days: number };
  rescuers: { by_approval: Record<ApprovalStatus, number>; available_now: number };
  emergencies: {
    total: number;
    open: number;
    needs_admin: number;
    by_status: Record<EmergencyStatus, number>;
    last_24_hours: number;
    last_7_days: number;
  };
  lost_found: { active_lost: number; active_found: number; reunited: number; resolved: number; matches_suggested: number };
}

export interface LostFoundSummary {
  id: number;
  report_code: string;
  user_id: number;
  report_type: LostFoundType;
  animal_type: AnimalType;
  animal_name: string | null;
  breed: string | null;
  colour: string | null;
  location_description: string;
  latitude: number;
  longitude: number;
  incident_date: string;
  status: LostFoundStatus;
  created_at: string;
  distance_km?: number | null;
  thumbnail?: ReportImage | null;
}

export interface LostFoundDetail extends LostFoundSummary {
  identifying_marks: string | null;
  description: string | null;
  contact_details: string | null;
  reporter_name: string;
  matching_status: MatchingStatus;
  resolved_at: string | null;
  updated_at: string;
  images: ReportImage[];
}

export interface Match {
  id: number;
  image_score: number;
  final_score: number;
  distance_km: number;
  created_at: string;
  other_report: LostFoundSummary;
  note?: string;
}

export interface AnimalFile {
  upload_id: number;
  purpose: UploadPurpose;
  document_type: DocumentType | null;
  filename: string;
  content_type: string;
  file_size: number;
  health_record_id: number | null;
  created_at: string;
  url: string;
  expires_in: number;
}

export interface Reminder {
  id: number;
  animal_profile_id: number;
  animal_name: string;
  health_record_id: number | null;
  reminder_type: ReminderType;
  title: string;
  notes: string | null;
  due_date: string;
  remind_days_before: number;
  remind_at: string;
  status: ReminderStatus;
  notified_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface AnimalSummary {
  id: number;
  animal_code: string;
  animal_name: string;
  animal_type: AnimalType;
  breed: string | null;
  gender: Gender;
  date_of_birth: string | null;
  estimated_age: string | null;
  profile_photo: AnimalFile | null;
  next_reminder?: Reminder | null;
  created_at: string;
}

export interface AnimalDetail extends AnimalSummary {
  colour: string | null;
  identifying_marks: string | null;
  general_notes: string | null;
  updated_at: string;
  health_record_count: number;
  photo_count: number;
  document_count: number;
}

export interface HealthRecord {
  id: number;
  animal_profile_id: number;
  record_type: HealthRecordType;
  title: string;
  description: string | null;
  record_date: string;
  next_reminder_date: string | null;
  documents: AnimalFile[];
  reminder: Reminder | null;
  created_at: string;
  updated_at: string;
  note?: string;
}

export interface SourceRef {
  ref: number;
  title: string;
  source: string;
  section: string;
  category: string;
  animal_type: string;
  excerpt: string;
  score: number;
}

export interface ChatResponse {
  answer: string;
  mode: "generated" | "retrieval_only" | "no_information" | string;
  urgent: boolean;
  safety_notes: string[];
  sources: SourceRef[];
  disclaimer?: string;
}

export interface KnowledgeSources {
  available: boolean;
  total_chunks: number;
  documents: { source: string; title: string; category: string; animal_type: string; chunks: number }[];
}
