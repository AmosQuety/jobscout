export interface Job {
  id: number;
  title: string;
  company: string | null;
  location: string | null;
  link: string;
  description: string | null;
  source: string;
  source_label?: string;
  country?: string | null;
  is_remote?: boolean;
  category?: string | null;
  salary?: string | null;
  job_type: string | null;
  pub_date: string | null;
  expiry_date?: string | null;
  is_active: boolean;
  is_featured: boolean;
  view_count: number;
  application_count: number;
  created_at: string;
  is_saved?: boolean;
  is_applied?: boolean;
  application_status?: ApplicationStatus;
  application_id?: number;
}

export interface Pagination {
  total: number;
  pages: number;
  current_page: number;
  per_page: number;
  has_next?: boolean;
  has_prev?: boolean;
}

export interface JobsResponse {
  jobs: Job[];
  pagination: Pagination;
}

export interface User {
  id: number;
  email: string;
  first_name: string;
  last_name: string;
  is_admin: boolean;
  created_at?: string;
}

export interface AuthTokens {
  access_token: string;
  refresh_token: string;
  user: User;
}

export interface SavedJob {
  id: number;
  job_id: number;
  notes: string | null;
  created_at: string;
  job: Job;
}

export type ApplicationStatus =
  | 'saved' | 'applied' | 'interviewing' | 'offer' | 'rejected' | 'accepted' | 'withdrawn';

export interface JobApplication {
  id: number;
  job_id: number;
  status: ApplicationStatus;
  notes: string | null;
  applied_date: string;
  updated_at: string;
  job: Job;
}

export interface JobFilters {
  search?: string;
  country?: string;
  location?: string;
  job_type?: string;
  source?: string;
  remote?: string;
  days?: string;
  page?: number;
  per_page?: number;
  sort_by?: string;
  order?: string;
}

export interface FacetValue {
  value: string;
  count: number;
  label?: string;
}

export interface Facets {
  total: number;
  remote: number;
  countries: FacetValue[];
  job_types: FacetValue[];
  sources: FacetValue[];
  known_job_types: string[];
}

export type AlertFrequency = 'daily' | 'weekly' | 'off';

export interface JobAlert {
  id: number;
  name: string;
  filters: Partial<Record<'search' | 'country' | 'location' | 'job_type' | 'source' | 'remote' | 'category', string | boolean>>;
  frequency: AlertFrequency;
  last_sent_at: string | null;
  created_at: string;
  matching_jobs?: number;
}

export interface JobStats {
  total_jobs: number;
  recent_jobs_7_days: number;
  companies: number;
  remote_jobs: number;
  by_source: { source: string; label: string; count: number }[];
  by_country: { country: string; count: number }[];
  top_locations: { location: string; count: number }[];
}
