export type Severity = 'ERROR' | 'WARNING' | 'INFO' | 'SUCCESS';

export type AnalysisCategory =
  | 'Scholarship'
  | 'University Admission'
  | 'Job Application'
  | 'Government Application'
  | 'General Form';

export interface HealthStatus {
  status: string;
  app: string;
  version: string;
  gemini_configured: boolean;
  gemini_model: string;
  ocr_tesseract_available: boolean;
  database_dialect: string;
}

export interface DocumentItem {
  id: string;
  analysis_id?: string | null;
  filename: string;
  mime_type: string;
  extension: string;
  file_size: number;
  document_type: string;
  document_role: string;
  classification_confidence: number;
  page_count: number;
  extraction_method: string;
  extraction_confidence: number;
  headings: string[];
  extracted_text_preview: string;
  temp_cleaned: boolean;
  created_at: string;
}

export interface UploadResponse {
  session_id: string;
  documents: DocumentItem[];
  privacy_notice: string;
}

export interface PipelineStage {
  stage: number;
  key: string;
  label: string;
  status: 'pending' | 'in_progress' | 'completed' | 'skipped' | 'failed';
  detail: string;
}

export interface ExtractedField {
  id: string;
  document_id: string;
  document_name: string;
  field_label: string;
  field_value: string;
  is_required: boolean;
  semantic_type: string;
  section: string;
  page_number: number;
  conditional_instruction?: string | null;
  validation_requirement?: string | null;
  confidence: number;
  source_excerpt: string;
}

export interface ComparisonEvidence {
  document_id?: string | null;
  document_name: string;
  field_label: string;
  value: string;
  page_number: number;
  excerpt: string;
}

export interface ComparisonGroup {
  entity_type: string;
  label: string;
  status: 'MATCH' | 'WARNING' | 'ERROR';
  summary: string;
  values: ComparisonEvidence[];
}

export interface IssueItem {
  id: string;
  analysis_id: string;
  document_id?: string | null;
  document_name: string;
  title: string;
  severity: Severity;
  category: string;
  source_engine: string;
  field_name: string;
  detected_value: string;
  expected_value: string;
  explanation: string;
  why_it_matters: string;
  suggested_correction: string;
  needs_user_verification: boolean;
  confidence_score: number;
  evidence_reference: string;
  comparison_evidence: ComparisonEvidence[];
  review_status: 'unresolved' | 'resolved' | 'dismissed' | 'accepted_fix';
  resolved_value?: string | null;
  created_at: string;
  updated_at: string;
}

export interface CorrectionItem {
  id: string;
  analysis_id: string;
  issue_id: string;
  field_name: string;
  original_value: string;
  new_value: string;
  action_type: string;
  previous_status: string;
  is_active: boolean;
  confirmed_by_user: boolean;
  created_at: string;
}

export interface ValidationResultItem {
  id: string;
  rule_id: string;
  rule_name: string;
  engine: string;
  status: string;
  details: string;
}

export interface ChecklistItem {
  id: string;
  analysis_id: string;
  title: string;
  description: string;
  category: string;
  is_required: boolean;
  is_completed: boolean;
  source: string;
  sort_order: number;
}

export interface AnalysisDetail {
  id: string;
  title: string;
  category: AnalysisCategory | string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  current_stage: number;
  current_stage_label: string;
  stages: PipelineStage[];
  ai_consent_granted: boolean;
  ai_used: boolean;
  is_demo: boolean;
  readiness_score: number;
  error_count: number;
  warning_count: number;
  info_count: number;
  passed_count: number;
  recommended_actions: string[];
  comparison_summary: ComparisonGroup[];
  documents: DocumentItem[];
  extracted_fields: ExtractedField[];
  issues: IssueItem[];
  corrections: CorrectionItem[];
  validation_results: ValidationResultItem[];
  checklist: ChecklistItem[];
  error_message?: string | null;
  created_at: string;
  updated_at: string;
  completed_at?: string | null;
}

export interface AnalysisSummary {
  id: string;
  title: string;
  category: string;
  status: string;
  is_demo: boolean;
  ai_used: boolean;
  readiness_score: number;
  error_count: number;
  warning_count: number;
  info_count: number;
  passed_count: number;
  resolved_count: number;
  document_count: number;
  created_at: string;
  completed_at?: string | null;
}

export interface DashboardMetrics {
  total_documents_analysed: number;
  total_analyses: number;
  issues_detected: number;
  issues_resolved: number;
  average_readiness_score: number;
  recent_analyses: AnalysisSummary[];
  recent_activity: Array<{
    analysis_id: string;
    title: string;
    category: string;
    status: string;
    is_demo: boolean;
    readiness_score: number;
    timestamp: string;
    summary: string;
  }>;
}
