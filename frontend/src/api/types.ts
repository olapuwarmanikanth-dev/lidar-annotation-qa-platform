export type Role = "admin" | "annotator" | "reviewer" | "viewer";
export type FindingStatus = "new" | "in_review" | "accepted" | "rejected" | "fixed" | "waived";
export type Severity = "info" | "warning" | "error" | "critical";

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  /** Signed in through the read-only guest demo. */
  is_guest?: boolean;
}

export interface Project {
  id: number;
  name: string;
  description: string;
  created_at: string;
}

export interface DatasetVersion {
  id: number;
  version_no: number;
  source_filename: string;
  source_sha256: string;
  source_format: string;
  importer_version: string;
  frame_count: number;
  object_count: number;
  created_at: string;
}

export interface Dataset {
  id: number;
  project_id: number;
  name: string;
  is_synthetic: boolean;
  created_at: string;
  latest_version: DatasetVersion | null;
}

export interface ImportSummary {
  frames?: number;
  objects?: number;
  accepted_objects?: number;
  rejected_records?: number;
  classes?: Record<string, number>;
  warnings?: string[];
  rejections?: { frame_index: number | null; object_id: string | null; reason: string }[];
  rejections_truncated?: boolean;
  error?: string;
  source_sha256?: string;
  dataset_version_no?: number;
}

export interface ImportRun {
  id: number;
  dataset_id: number;
  dataset_version_id: number | null;
  status: "running" | "succeeded" | "failed";
  summary: ImportSummary;
  started_at: string;
  finished_at: string | null;
}

export interface Annotation {
  object_id: string;
  track_id: string | null;
  class_name: string;
  center: [number, number, number];
  size: [number, number, number];
  yaw: number;
  confidence: number | null;
  attributes: Record<string, unknown>;
}

export interface FrameData {
  dataset_version_id: number;
  frame_index: number;
  timestamp_us: number;
  frame_indices: number[];
  objects: Annotation[];
}

export interface Rule {
  rule_id: string;
  enabled: boolean;
  severity: Severity;
  params: Record<string, unknown>;
}

export interface RuleSet {
  id: number;
  name: string;
  version_no: number;
  config: Record<string, unknown>;
  is_active: boolean;
  created_at: string;
  rules: Rule[];
}

export interface QaRun {
  id: number;
  dataset_version_id: number;
  rule_set_id: number;
  engine_version: string;
  status: string;
  counts: {
    total?: number;
    by_severity?: Record<string, number>;
    by_rule?: Record<string, number>;
    frames?: number;
    frames_with_findings?: number;
    frame_pass_rate?: number;
  };
  started_at: string;
  finished_at: string | null;
}

export interface Finding {
  id: number;
  qa_run_id: number;
  rule_id: string;
  severity: Severity;
  frame_index: number | null;
  object_key: string | null;
  track_key: string | null;
  class_name: string | null;
  measured_value: string;
  threshold: string;
  explanation: string;
  suggested_action: string;
  is_heuristic: boolean;
  status: FindingStatus;
  assignee_id: number | null;
  is_false_positive: boolean;
  waive_reason: string | null;
  updated_at: string;
}

export interface Review {
  id: number;
  from_status: FindingStatus;
  to_status: FindingStatus;
  reason: string | null;
  actor_id: number;
  created_at: string;
}

export interface Comment {
  id: number;
  finding_id: number;
  author_id: number;
  body: string;
  created_at: string;
}

export interface FindingDetail extends Finding {
  reviews: Review[];
  comments: Comment[];
}

export interface AuditEvent {
  id: number;
  actor_id: number | null;
  action: string;
  entity_type: string;
  entity_id: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface Dashboard {
  total_objects: number;
  dataset_versions: number;
  qa_runs: number;
  run: null | {
    id: number;
    dataset_version_id: number;
    counts: QaRun["counts"];
    by_severity: Record<string, number>;
    by_rule: Record<string, number>;
    by_class: Record<string, number>;
    by_status: Record<string, number>;
    heuristic_note: string;
  };
  reviewer_workload?: Record<string, number>;
  trend?: { run_id: number; dataset_version_id: number; total: number; frame_pass_rate: number | null; started_at: string }[];
}

export interface AiStatus {
  enabled: boolean;
  provider: string;
  model: string | null;
}

export interface AiSuggestion {
  id: number;
  finding_id: number;
  provider: string;
  model: string;
  suggested_status: "accepted" | "rejected" | "in_review";
  likely_false_positive: boolean;
  confidence: "low" | "medium" | "high";
  rationale: string;
  evidence_refs: string[];
  latency_ms: number;
  input_tokens: number | null;
  output_tokens: number | null;
  decision: "pending" | "accepted" | "dismissed";
  decided_by: number | null;
  created_at: string;
}
