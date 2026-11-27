export interface Statistic {
  value: number; unit: string; population: string; definition: string
  denominator: { value: number; unit: string; population: string }
}
export interface Envelope<T> { status: string; kind: string; generated_at: string; data: T }
export interface DashboardData {
  population: string; source: string; target_definition: string; interpretation: string
  statistics: Record<string, Statistic>
  target_distribution: { target_value: number; count: Statistic; percentage: Statistic }[]
}
export interface MissingValue { column: string; missing_count: Statistic; missing_percentage: Statistic }
export interface QualityData {
  stage_2: { population: string; statistics: Record<string, Statistic>; missing_values: MissingValue[] }
  stage_3: {
    population: string; selected_features: string[]; statistics: Record<string, Statistic>
    cleaning_counts: {
      numeric_outliers_deleted_or_capped: number; negative_relative_days_recoded: number
      unknown_category_labels_recoded: number; missing_before: Record<string, number>
      missing_after_deterministic_correction: Record<string, number>
    }
    partitions: Record<string, { rows: Statistic; sentinel_to_missing: Statistic; missing_cells_to_impute: Statistic }>
  }
  interpretation: string
}
export interface Feature {
  original_column: string; meaning: string; definition_source: string; definition_status: string
  unverified_details: string; units: string; data_type: 'number' | 'category' | 'binary_integer'
  required: boolean; allowed_categories: (number | string)[] | null; transformations: string[]
}
export interface FeatureContract {
  schema: { schema_version: string; purpose: string; features: Feature[]; target: { meaning: string } }
  api_input_policy: Record<string, string>
}
export interface ModelInfo {
  status: string; name: string; model_version: string; threshold: number; selected_features: string[]
  target_definition: { meaning: string }; limitations: string[]; score_kind: string; threshold_status: string
}
export interface Health {
  api: { available: boolean }; model: { ready: boolean; reason: string | null; version: string | null }
  authentication: { implemented: boolean; scope: string }
}
export interface Metrics {
  threshold: number; average_precision: number; roc_auc: number; precision: number
  precision_defined: boolean; recall: number; f1: number; tn: number; fp: number; fn: number; tp: number
  flagged_count: number; flagged_percentage: number; positive_count: number
  sample_count?: number; validation_rows?: number; target_prevalence_percentage?: number
}
export interface Comparison extends Metrics { model: string }
export interface Performance {
  status: string
  validation: { population: string; comparisons_at_0_5: Comparison[]; threshold_comparison: Comparison[] }
  final_test: {
    population: string; model: string; threshold: number; metrics: Metrics
    corresponding_validation: Metrics
    dummy_prior_reference: { training_prior: number; test: Metrics }
  }
}
export interface Prediction {
  model_score: number; score_kind: string; calibrated_probability: boolean; threshold: number
  review_flag: boolean; model_version: string; schema_version: string; interpretation: string; input_units: string
}
export interface FieldError { loc: (string | number)[]; msg: string; type: string }
export type ApplicantPayload = Record<string, string | number | null>
