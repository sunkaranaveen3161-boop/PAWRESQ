// Every backend endpoint the web app uses, grouped by module. Paths are relative to API_BASE_URL.
import { api, request } from "./client";
import type {
  AdminAssignment, AdminStats, AnimalDetail, AnimalFile, AnimalSummary, Assignment, AuthResponse,
  AvailabilityStatus, AvailableRescuer, ChatResponse, EmergencyDetail, EmergencySummary, HealthRecord,
  KnowledgeSources, LostFoundDetail, LostFoundSummary, Match, NotificationItem, NotifyResult, Page,
  PresignResponse, Reminder, RescuerAssignment, RescuerOut, RescuerProfile, User,
} from "./types";

type Body = Record<string, unknown>;

export const authApi = {
  login: (email: string, password: string) =>
    request<AuthResponse>("/auth/login", { method: "POST", body: { email, password }, auth: false }),
  register: (body: { name: string; email: string; password: string; phone?: string | null }) =>
    request<AuthResponse>("/auth/register", { method: "POST", body, auth: false }),
  registerRescuer: (body: Body) =>
    request<AuthResponse>("/rescuers/register", { method: "POST", body, auth: false }),
  me: () => api.get<User>("/auth/me"),
  logout: () => api.post<{ message: string }>("/auth/logout"),
};

export const usersApi = {
  updateMe: (body: { name?: string; phone?: string | null }) => api.put<User>("/users/me", body),
  changePassword: (current_password: string, new_password: string) =>
    api.put<{ message: string }>("/users/me/password", { current_password, new_password }),
};

export const uploadsApi = {
  presign: (body: Body) => api.post<PresignResponse>("/uploads/presign", body),
  confirm: (upload_id: number) => api.post("/uploads/confirm", { upload_id }),
  downloadUrl: (id: number) => api.get<{ url: string; expires_in: number }>(`/uploads/${id}/download-url`),
  remove: (id: number) => api.del(`/uploads/${id}`),
};

export const emergencyApi = {
  create: (body: Body) => api.post<EmergencyDetail>("/emergency-reports", body),
  mine: (q: { status?: string; page?: number; page_size?: number }) =>
    api.get<Page<EmergencySummary>>("/emergency-reports/my", q),
  get: (id: number) => api.get<EmergencyDetail>(`/emergency-reports/${id}`),
  update: (id: number, body: Body) => api.put<EmergencyDetail>(`/emergency-reports/${id}`, body),
  close: (id: number, note?: string | null) => api.post<EmergencyDetail>(`/emergency-reports/${id}/close`, { note: note || null }),
};

export const notificationsApi = {
  list: (q: { unread_only?: boolean; page?: number; page_size?: number }) =>
    api.get<Page<NotificationItem>>("/notifications", q),
  unreadCount: () => api.get<{ unread: number }>("/notifications/unread-count"),
  markRead: (id: number) => api.put<NotificationItem>(`/notifications/${id}/read`),
  markAllRead: () => api.put<{ message: string }>("/notifications/read-all"),
};

export const rescuerApi = {
  profile: () => api.get<RescuerProfile>("/rescuers/profile"),
  updateProfile: (body: Body) => api.put<RescuerProfile>("/rescuers/profile", body),
  setAvailability: (availability_status: AvailabilityStatus) =>
    api.put<RescuerProfile>("/rescuers/availability", { availability_status }),
  setLocation: (latitude: number, longitude: number) =>
    api.put<RescuerProfile>("/rescuers/location", { latitude, longitude }),
  assignments: (q: { status?: string; page?: number; page_size?: number }) =>
    api.get<Page<RescuerAssignment>>("/rescuers/assignments", q),
  accept: (assignmentId: number) => api.post<EmergencyDetail>(`/rescuers/assignments/${assignmentId}/accept`),
  reject: (assignmentId: number, reason: string) =>
    api.post<Assignment>(`/rescuers/assignments/${assignmentId}/reject`, { reason }),
  cancel: (assignmentId: number, reason: string) =>
    api.post<Assignment>(`/rescuers/assignments/${assignmentId}/cancel`, { reason }),
  updateStatus: (reportId: number, body: { status: string; note?: string | null; completion_image_ids?: number[] }) =>
    api.put<EmergencyDetail>(`/rescuers/emergencies/${reportId}/status`, body),
};

export const adminApi = {
  stats: () => api.get<AdminStats>("/admin/stats"),
  users: (q: { role?: string; status?: string; search?: string; page?: number; page_size?: number }) =>
    api.get<Page<User>>("/admin/users", q),
  setUserStatus: (id: number, account_status: string) => api.put<User>(`/admin/users/${id}/status`, { account_status }),
  emergencies: (q: { status?: string; animal_type?: string; emergency_type?: string; search?: string; page?: number; page_size?: number }) =>
    api.get<Page<EmergencySummary>>("/admin/emergency-reports", q),
  rescuers: (q: { approval_status?: string; availability_status?: string; page?: number; page_size?: number }) =>
    api.get<Page<RescuerOut>>("/admin/rescuers", q),
  setApproval: (userId: number, approval_status: string, note?: string | null) =>
    api.put<RescuerOut>(`/admin/rescuers/${userId}/approval`, { approval_status, note: note || null }),
  availableRescuers: (emergency_id: number) => api.get<AvailableRescuer[]>("/admin/available-rescuers", { emergency_id }),
  assign: (reportId: number, rescuer_id: number, note?: string | null) =>
    api.post<EmergencyDetail>(`/admin/emergency-reports/${reportId}/assign`, { rescuer_id, note: note || null }),
  reassign: (reportId: number, rescuer_id: number, note?: string | null) =>
    api.post<EmergencyDetail>(`/admin/emergency-reports/${reportId}/reassign`, { rescuer_id, note: note || null }),
  notifyRescuers: (reportId: number, radius_km?: number | null) =>
    api.post<NotifyResult>(`/admin/emergency-reports/${reportId}/notify-rescuers`, { radius_km: radius_km ?? null }),
  assignmentHistory: (reportId: number) =>
    api.get<AdminAssignment[]>(`/admin/emergency-reports/${reportId}/assignment-history`),
};

export const lostFoundApi = {
  search: (q: {
    report_type?: string; animal_type?: string; status?: string; breed?: string; colour?: string;
    lat?: number; lng?: number; radius_km?: number; page?: number; page_size?: number;
  }) => api.get<Page<LostFoundSummary>>("/lost-found", q),
  mine: (q: { status?: string; page?: number; page_size?: number }) => api.get<Page<LostFoundSummary>>("/lost-found/my", q),
  create: (body: Body) => api.post<LostFoundDetail>("/lost-found", body),
  get: (id: number) => api.get<LostFoundDetail>(`/lost-found/${id}`),
  update: (id: number, body: Body) => api.put<LostFoundDetail>(`/lost-found/${id}`, body),
  resolve: (id: number, status: "REUNITED" | "RESOLVED", match_id?: number) =>
    api.put<LostFoundDetail>(`/lost-found/${id}/resolve`, { status, match_id: match_id ?? null }),
  matches: (id: number) => api.get<Match[]>(`/lost-found/${id}/potential-matches`),
  refreshMatches: (id: number) => api.post<LostFoundDetail>(`/lost-found/${id}/refresh-matches`),
  dismissMatch: (matchId: number) => api.post<void>(`/lost-found/matches/${matchId}/dismiss`),
};

export const animalsApi = {
  list: (q: { animal_type?: string; page?: number; page_size?: number }) => api.get<Page<AnimalSummary>>("/animals", q),
  create: (body: Body) => api.post<AnimalDetail>("/animals", body),
  get: (id: number) => api.get<AnimalDetail>(`/animals/${id}`),
  update: (id: number, body: Body) => api.put<AnimalDetail>(`/animals/${id}`, body),
  remove: (id: number) => api.del(`/animals/${id}`),
  files: (id: number, q: { purpose?: string; health_record_id?: number } = {}) =>
    api.get<AnimalFile[]>(`/animals/${id}/files`, q),
  attachFiles: (id: number, upload_ids: number[], health_record_id?: number | null) =>
    api.post<AnimalFile[]>(`/animals/${id}/files`, { upload_ids, health_record_id: health_record_id ?? null }),
  records: (id: number, q: { record_type?: string; page?: number; page_size?: number }) =>
    api.get<Page<HealthRecord>>(`/animals/${id}/health-records`, q),
  createRecord: (id: number, body: Body) => api.post<HealthRecord>(`/animals/${id}/health-records`, body),
  updateRecord: (recordId: number, body: Body) => api.put<HealthRecord>(`/health-records/${recordId}`, body),
  deleteRecord: (recordId: number) => api.del(`/health-records/${recordId}`),
  reminders: (id: number, status?: string) => api.get<Reminder[]>(`/animals/${id}/reminders`, { status }),
  createReminder: (id: number, body: Body) => api.post<Reminder>(`/animals/${id}/reminders`, body),
  updateReminder: (reminderId: number, body: Body) => api.put<Reminder>(`/reminders/${reminderId}`, body),
  reminderDone: (reminderId: number) => api.put<Reminder>(`/reminders/${reminderId}/done`),
  deleteReminder: (reminderId: number) => api.del(`/reminders/${reminderId}`),
  upcoming: (days = 30) => api.get<Reminder[]>("/reminders/upcoming", { days }),
};

export const assistantApi = {
  chat: (question: string, animal_type?: string | null) =>
    api.post<ChatResponse>("/assistant/chat", { question, animal_type: animal_type || null }),
  sources: () => api.get<KnowledgeSources>("/assistant/sources"),
};
