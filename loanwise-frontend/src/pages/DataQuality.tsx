import { useMemo, useState } from 'react'
import { Card, Empty, Heading, Notice, SourceNote, StatCard, TechnicalDetails, number, percent } from '../components'
import type { DashboardData, Envelope, QualityData } from '../types'

export function DataQuality({ dashboard, quality }: { dashboard: Envelope<DashboardData>; quality: Envelope<QualityData> }) {
  const [query, setQuery] = useState(''), [missingOnly, setMissingOnly] = useState(true)
  const original = quality.data.stage_2, prepared = quality.data.stage_3
  const rows = dashboard.data.statistics.row_count.value, columns = dashboard.data.statistics.column_count.value
  const affected = original.missing_values.filter(row => row.missing_count.value > 0).length
  const missing = useMemo(() => original.missing_values.filter(row => (!missingOnly || row.missing_count.value > 0) && row.column.toLowerCase().includes(query.toLowerCase())).sort((a, b) => b.missing_count.value - a.missing_count.value), [original.missing_values, missingOnly, query])
  return <>
    <Heading eyebrow="Data foundations" title="Data quality">Original findings and preparation results, shown separately.</Heading>
    <Notice><strong>Historical Home Credit data.</strong> The original file is unchanged.</Notice>
    <div className="section-label">Original data</div>
    <div className="stat-grid four">
      <StatCard title="Original dimensions" value={`${number(rows)} × ${number(columns)}`} detail="Application rows × original columns" />
      <StatCard title="Affected columns" value={number(affected)} detail={`At least one missing cell · out of ${number(columns)} columns`} />
      <StatCard title="Extra duplicate IDs" value={number(original.statistics.duplicate_identifier_excess.value)} detail={`Occurrences beyond the first · ${number(rows)} rows`} />
      <StatCard title="Extra duplicate rows" value={number(original.statistics.full_row_duplicate_excess.value)} detail="Full-row matches beyond the first" />
    </div>
    <Card title="Missing values" subtitle={`${number(affected)} affected columns. Percentages use all ${number(rows)} source rows.`}>
      <TechnicalDetails label="Technical details: column-level missingness">
      <div className="table-controls"><div><label htmlFor="column-search">Find a column</label><input id="column-search" type="search" placeholder="Search original column name" value={query} onChange={event => setQuery(event.target.value)} /></div><label className="checkbox"><input type="checkbox" checked={missingOnly} onChange={event => setMissingOnly(event.target.checked)} />Only columns with missing values</label></div>
      {missing.length === 0 ? <Empty>No columns match the current filter.</Empty> : <div className="table-scroll limited" tabIndex={0} aria-label="Scrollable missing-values table"><table><caption className="sr-only">Original missingness for every matching column, ordered by missing count.</caption><thead><tr><th scope="col">Original column</th><th scope="col">Missing rows</th><th scope="col">% of source rows</th><th scope="col">Missingness</th></tr></thead><tbody>{missing.map(row => <tr key={row.column}><th scope="row"><code>{row.column}</code></th><td>{number(row.missing_count.value)}</td><td>{percent(row.missing_percentage.value)}</td><td><div className="mini-track" aria-hidden="true"><span style={{ width: `${row.missing_percentage.value}%` }} /></div></td></tr>)}</tbody></table></div>}
      <SourceNote>{number(missing.length)} matching columns. {original.statistics.missing_identifiers.value} missing identifiers; {original.statistics.completely_empty_columns.value} completely empty columns; {original.statistics.constant_non_missing_columns.value} constant non-missing columns.</SourceNote>
      </TechnicalDetails>
    </Card>
    <div className="section-label">Prepared data</div>
    <div className="grid two">
      <Card title="Employment placeholder">
        <div className="finding-number">{number(prepared.statistics.employment_sentinel_to_missing.value)} <span>source rows affected</span></div>
        <p>The placeholder is treated as missing, with a separate indicator preserving its occurrence.</p>
        <SourceNote>Out of {number(prepared.statistics.employment_sentinel_to_missing.denominator.value)} original application rows.</SourceNote>
        <TechnicalDetails><p>Only <code>DAYS_EMPLOYED = 365243</code> is corrected in feature copies. It is not interpreted as an actual duration or a verified employment status. Other negative relative-day values are preserved.</p></TechnicalDetails>
      </Card>
      <Card title="What preparation changed">
        <dl className="key-values"><div><dt>Applicants retained</dt><dd>{number(prepared.statistics.retained_rows.value)}</dd></div><div><dt>Rows removed</dt><dd>{number(prepared.statistics.rows_removed.value)}</dd></div><div><dt>Selected original predictors</dt><dd>{number(prepared.selected_features.length)}</dd></div><div><dt>Outliers deleted or capped</dt><dd>{number(prepared.cleaning_counts.numeric_outliers_deleted_or_capped)}</dd></div><div><dt>Negative-day recodings</dt><dd>{number(prepared.cleaning_counts.negative_relative_days_recoded)}</dd></div><div><dt>Unknown-category recodings</dt><dd>{number(prepared.cleaning_counts.unknown_category_labels_recoded)}</dd></div></dl>
        <TechnicalDetails><p>Numerical missing values use training-fitted medians. Categorical missingness and indicators are handled inside the saved pipeline.</p></TechnicalDetails>
      </Card>
    </div>
    <Card title="Preparation partitions" subtitle="Existing saved membership">
      {Object.keys(prepared.partitions).length === 0 ? <Empty>No partition summary was returned.</Empty> : <div className="table-scroll" tabIndex={0} aria-label="Scrollable saved preparation partitions table"><table><thead><tr><th scope="col">Partition</th><th scope="col">Application rows</th><th scope="col">Sentinel cells corrected</th><th scope="col">Missing selected-feature cells before imputation</th></tr></thead><tbody>{Object.entries(prepared.partitions).map(([name, values]) => <tr key={name}><th scope="row" className="capitalize">{name}</th><td>{number(values.rows.value)}</td><td>{number(values.sentinel_to_missing.value)}</td><td>{number(values.missing_cells_to_impute.value)} / {number(values.missing_cells_to_impute.denominator.value)} cells</td></tr>)}</tbody></table></div>}
      <TechnicalDetails><p>Stage 2 describes the original data; Stage 3 describes prepared feature copies. Membership is reused without splitting or evaluating models.</p><SourceNote generated={quality.generated_at}>{quality.data.interpretation}</SourceNote></TechnicalDetails>
    </Card>
  </>
}
