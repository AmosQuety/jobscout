export interface Job {
  id: number;
  title: string;
  company: string | null;
  location: string | null;
  link: string;
  description: string | null;
  source: string;
  job_type: string | null;
  pub_date: string | null;
  is_active: boolean;
  is_featured: boolean;
  view_count: number;
  application_count: number;
  created_at: string;
}

export interface JobsResponse {
  jobs: Job[];
  pagination: {
    total: number;
    pages: number;
    current_page: number;
    per_page: number;
    has_next: boolean;
    has_prev: boolean;
  };
}

export interface User {
  id: number;
  email: string;
  first_name: string;
  last_name: string;
  is_admin: boolean;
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

export interface JobApplication {
  id: number;
  job_id: number;
  status: 'applied' | 'interviewing' | 'rejected' | 'accepted';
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
  page?: number;
  per_page?: number;
  sort_by?: string;
  order?: string;
}
