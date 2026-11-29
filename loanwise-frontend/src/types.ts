export interface Statistic {
  value: number; unit: string; population: string; definition: string
  denominator: { value: number; unit: string; population: string }
}
export interface Envelope<T> { status: string; kind: string; generated_at: string; data: T }
export interface DatasetPopulation {
  population: string; rows: number; original_columns: number; employment_indicators: number; missing_cells: number; columns_with_missing_values: number
  target_distribution: {target_value: number; count: number; percentage: number}[]
}
export interface DashboardData {
  dataset_versions?: {modified_raw: DatasetPopulation; cleaned: DatasetPopulation}; active_model_version?: string; disclosure?: string
  population: string; source: string; target_definition: string; interpretation: string
  statistics: Record<string, Statistic>
  target_distribution: { target_value: number; count: Statistic; percentage: Statistic }[]
}
export interface MissingValue { column: string; missing_count: Statistic; missing_percentage: Statistic }
export interface ModifiedQualityAvailable {
  status: 'available'; rules_version: string; run_id: string; disclosure: string; benchmark_context: string
  modified_before: { population: string; rows: number; original_columns: number; exact_duplicate_rows: number; missing_cells: number; columns_with_missing_values: number; source_sha256: string }
  cleaning: { population: string; duplicate_rows_removed: number; conflicting_applicant_records: number; category_labels_corrected: number; formatted_numerical_values_parsed: number; invalid_negative_values_to_missing: number; documented_extreme_values_to_missing: number; employment_placeholders_handled: number; retained_missing_before: number; details: Record<string,number> }
  cleaned: { population: string; unique_applications: number; original_columns: number; employment_indicators: number; total_columns: number; missing_cells: number; columns_with_missing_values: number; unknown_codes: {column: string; kind: string; count: number}[]; unresolved_issues: string[]; imputation: string; source_sha256: string }
  missing_values: {column: string; present_in_raw: boolean; raw_missing_count: number | null; raw_missing_percentage: number | null; retained_before_missing_count: number | null; cleaned_missing_count: number; cleaned_missing_percentage: number}[]
  provenance: {cleaning_report_sha256: string; missing_values_sha256: string; original_benchmark_sha256: string}
}
export type ModifiedQuality = ModifiedQualityAvailable | {status: 'unavailable'; code: string; message: string; benchmark_context: string}
export interface QualityData {
  active_workflow?: string
  modified_workflow?: ModifiedQuality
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
  dataset_version?: string; explanation_method?: string
  status: string; name: string; model_version: string; threshold: number; selected_features: string[]
  target_definition: { meaning: string }; limitations: string[]; score_kind: string; threshold_status: string
}
export interface Health { api: { available: boolean } }
export interface Metrics {
  threshold: number; average_precision: number; roc_auc: number; precision: number
  precision_defined: boolean; recall: number; f1: number; tn: number; fp: number; fn: number; tp: number
  flagged_count: number; flagged_percentage: number; positive_count: number
  sample_count?: number; validation_rows?: number; target_prevalence_percentage?: number
}
export interface Comparison extends Metrics { model: string }
export interface Performance {
  dataset_version?: string; model_version?: string
  original_benchmark?: {dataset_version: string; metrics: Metrics}
  status: string
  validation: { population: string; comparisons_at_0_5: Comparison[]; threshold_comparison: Comparison[] }
  final_test: {
    population: string; model: string; threshold: number; metrics: Metrics
    corresponding_validation: Metrics
    dummy_prior_reference: { training_prior: number; test: Metrics }
  }
}
export interface IndividualExplanation {
  status: 'available' | 'unavailable'
  method?: string; explained_class?: number; reference?: string; limitations?: string
  influences: { field: string; label: string; direction: 'towards_difficulties' | 'towards_no_difficulties'; input_state: 'provided' | 'missing' | 'employment_placeholder'; description: string }[]
  message?: string
}
export interface Prediction {
  model_score: number; score_kind: string; calibrated_probability: boolean; threshold: number
  review_flag: boolean; model_version: string; schema_version: string; interpretation: string; input_units: string
  explanation?: IndividualExplanation
}
export interface FieldError { loc: (string | number)[]; msg: string; type: string }
export type ApplicantPayload = Record<string, string | number | null>
