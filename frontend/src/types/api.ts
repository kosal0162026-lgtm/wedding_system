// Shapes returned by the FastAPI backend (backend/app/schemas).

export type WeddingStatus = "draft" | "published" | "archived";
export type PlanName = "normal" | "pro";
export type Language = "km" | "en" | "bilingual";
export type TemplateKey = "traditional" | "floral" | "minimal";

export interface ApiErrorDetail {
  field: string;
  message: string;
}

export interface ApiErrorBody {
  error: { code: string; message: string; details?: ApiErrorDetail[] };
}

export interface User {
  id: string;
  name: string;
  email: string;
  role: string;
}

export interface Session {
  user: User;
  /** Send this in the X-CSRF-Token header on every state-changing request. */
  csrf_token: string;
}

export interface Stats {
  total: number;
  by_status: Record<WeddingStatus, number>;
  by_plan: Record<PlanName, number>;
}

export interface LocalizedText {
  en?: string | null;
  km?: string | null;
}

export interface EventItem {
  title: LocalizedText;
  starts_at?: string | null;
  venue_name?: string | null;
  address?: string | null;
  map_url?: string | null;
}

export interface WeddingContent {
  couple_names_km?: string | null;
  greeting?: LocalizedText | null;
  families?: LocalizedText | null;
  closing_note?: LocalizedText | null;
  hero_photo?: string | null;
  gallery?: string[];
  events?: EventItem[];
}

/** What GET /public/weddings/{slug} and /public/guests/{token} return. */
export interface PublicInvitation {
  slug: string;
  template_key: TemplateKey;
  couple_names: string;
  wedding_date: string | null;
  venue_name: string | null;
  venue_address: string | null;
  map_url: string | null;
  language: Language;
  content: WeddingContent;
  /** Only set on a personal guest link. */
  guest_name: string | null;
}
