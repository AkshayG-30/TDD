/**
 * API client connecting frontend-new to the FastAPI backend (http://localhost:8000).
 */

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export interface EvidenceImportance {
  authority: number;
  relevance: number;
  directness: number;
  recency: number;
  temporal_alignment: number;
  specificity: number;
  provenance: number;
  independence: number;
  corroboration: number;
  freshness: number;
  final_score: number;
}

export interface EvidenceItem {
  evidence_id: string;
  title: string;
  url: string;
  snippet: string;
  source: string;
  retrieved_at?: string;
  source_domain?: string;
  source_type?: string;
  credibility_score?: number;
  importance?: EvidenceImportance;
}

export interface TemporalEvent {
  event_id: string;
  event_type: string;
  subject: string;
  object_value?: string;
  event_date?: string;
  event_date_text?: string;
  source_url?: string;
  source_title?: string;
  confidence: number;
}

export interface DriftAnalysis {
  severity: 'NO_DRIFT' | 'MINOR_DRIFT' | 'SIGNIFICANT_DRIFT' | 'CRITICAL_DRIFT' | 'UNKNOWN';
  drift_score: number;
  description: string;
  previous_state?: string;
  current_state?: string;
  signals?: Record<string, any>;
}

export interface WhatChanged {
  original_claim: string;
  historical_truth?: string;
  last_valid_date?: string;
  change_detected: string;
  change_date?: string;
  current_state: string;
  evidence_summary: string;
  freshness_score: number;
  recommended_action: string;
}

export interface Claim {
  claim_id: string;
  text: string;
  claim_type: string;
  subject?: string;
  predicate?: string;
  object_value?: string;
  model_confidence?: number;
  temporal_sensitivity?: {
    level: 'STATIC' | 'LOW' | 'MEDIUM' | 'HIGH';
    reason: string;
  };
  temporal_status: string;
  verification?: {
    status: string;
    confidence: number;
    reasoning: string;
    evidence_ids: string[];
  };
  freshness?: {
    score: number;
    risk: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
    reason: string;
    signals?: Record<string, any>;
  };
  evidence: EvidenceItem[];
  temporal_events?: TemporalEvent[];
  drift_analysis?: DriftAnalysis;
  what_changed?: WhatChanged;
  predictive_risk?: {
    expected_drift_risk: string;
    knowledge_volatility: string;
    recommended_interval?: {
      category: string;
      reason: string;
    };
  };
}

export interface OverallAssessment {
  answer_confidence: number;
  knowledge_freshness: number;
  temporal_risk: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  model_confidence?: number;
  evidence_confidence?: number;
  drift_detected: number;
  claims_stale: number;
}

export interface AnalyzeResponse {
  query: string;
  generated_answer: string;
  claims: Claim[];
  overall: OverallAssessment;
  final_answer: string;
  metadata: {
    model_used: string;
    timestamp: string;
    pipeline_duration_ms: number;
    mode?: string;
    claims_extracted: number;
    verification_triggered?: number;
    search_count?: number;
    evidence_count?: number;
  };
  frozen_model: {
    model: string;
    answer: string;
  };
  temporal_analysis: {
    intent: string;
    volatility_level: number;
    expected_dates: string[];
    reason: string;
  };
}

export interface EvaluationMetrics {
  total_claims: number;
  claims_count?: number;
  time_sensitive_claims: number;
  verified_claims: number;
  drift_detected: number;
  temporal_status_accuracy?: number;
  claim_accuracy?: number;
  drift_precision: number;
  drift_recall: number;
  drift_f1: number;
  false_freshness_rate: number;
  false_drift_rate: number;
  evidence_coverage: number;
  temporal_accuracy: number;
  conflict_resolution_accuracy: number;
  search_efficiency: number;
  latency?: number;
  confusion_matrix?: Record<string, Record<string, number>>;
  domain_breakdown?: Record<string, { total: number; correct: number; accuracy: number }>;
  ablation?: Record<string, { f1: number; precision: number }>;
  timestamp?: string;
}

export interface SystemStatusData {
  status: string;
  timestamp: string;
  llm_provider: string;
  frozen_model: string;
  current_model: string;
  evidence_provider: string;
  vector_store: string;
  graph_store: string;
  database: string;
  framework_version: string;
  active_modules: string[];
}

/**
 * Execute real question analysis on the backend.
 */
export async function analyzeQuestion(
  question: string,
  referenceDate?: string | null,
  mode: 'fast' | 'think' = 'fast'
): Promise<AnalyzeResponse> {
  const res = await fetch(`${API_BASE_URL}/api/analyze`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      question: question.trim(),
      reference_date: referenceDate?.trim() || null,
      mode: mode,
    }),
  });

  if (!res.ok) {
    let message = `API request failed with status ${res.status}`;
    try {
      const err = await res.json();
      if (err.detail) message = err.detail;
    } catch {
      // ignore
    }
    throw new Error(message);
  }

  return res.json();
}

/**
 * Fetch research benchmark metrics from the backend.
 */
export async function fetchEvaluationMetrics(): Promise<EvaluationMetrics | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/evaluate`);
    if (res.ok) return await res.json();
    return null;
  } catch {
    return null;
  }
}

/**
 * Run evaluation benchmark runner on backend.
 */
export async function runEvaluationBenchmark(): Promise<EvaluationMetrics | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/evaluate/run`, { method: 'POST' });
    if (res.ok) return await res.json();
    return null;
  } catch {
    return null;
  }
}

/**
 * Fetch backend system health and diagnostics.
 */
export async function fetchSystemStatus(): Promise<SystemStatusData | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/system`);
    if (res.ok) return await res.json();
    // Fallback to /api/health
    const resHealth = await fetch(`${API_BASE_URL}/api/health`);
    if (resHealth.ok) return await resHealth.json();
    return null;
  } catch {
    return null;
  }
}
