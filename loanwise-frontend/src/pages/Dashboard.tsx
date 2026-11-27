import { Link } from 'react-router-dom'
import { AssessmentLink, Card, Denominator, Empty, Heading, Notice, SourceNote, StatCard, TechnicalDetails, number, percent } from '../components'
import type { DashboardData, Envelope } from '../types'

export function Dashboard({ report }: { report: Envelope<DashboardData> }) {
  const data = report.data, stats = data.statistics
  const difficulty = data.target_distribution.find(row => row.target_value === 1)
  const total = stats.row_count, columns = stats.column_count
  return <>
    <Heading eyebrow="Research workspace" title="Dataset overview" action={<AssessmentLink />}>Application totals and observed repayment outcomes.</Heading>
    <Notice><strong>Historical Home Credit data.</strong> All labelled applications, not a live loan book.</Notice>
    <div className="stat-grid four">
      <StatCard title="Labelled applications" value={number(total.value)} detail="All source applications" />
      <StatCard title="Observed repayment difficulties" value={difficulty ? percent(difficulty.percentage.value) : 'Unavailable'} detail={`Out of ${number(total.value)} labelled applications`} accent />
      <StatCard title="Original columns" value={number(columns.value)} detail="Includes the identifier and target" />
      <StatCard title="Columns with missing values" value={number(stats.columns_with_missing_values.value)} detail={`Out of ${number(columns.value)} original columns`} />
    </div>
    <div className="grid two dashboard-charts">
      <Card title="Observed repayment outcomes" subtitle="Share of all labelled applications">
        {data.target_distribution.length === 0 ? <Empty>No target distribution was returned by the API.</Empty> : <>
          <div className="outcome-visual">
            <div className="donut" role="img" aria-label={`Repayment difficulties observed in ${difficulty ? percent(difficulty.percentage.value) : 'an unavailable proportion'} of all source rows`} style={{ background: difficulty ? `conic-gradient(var(--teal) 0% ${difficulty.percentage.value}%, var(--navy-soft) ${difficulty.percentage.value}% 100%)` : 'var(--line)' }}>
              <div><strong>{difficulty ? percent(difficulty.percentage.value) : '—'}</strong><span>Difficulties observed</span></div>
            </div>
            <div className="legend">{data.target_distribution.map(row => <div className="legend-row" key={row.target_value}>
              <span className={`legend-swatch ${row.target_value === 1 ? 'teal' : 'navy'}`} />
              <div><strong>{row.target_value === 1 ? 'Repayment difficulties' : 'Otherwise under the definition'}</strong><span>{number(row.count.value)} applications</span></div><b>{percent(row.percentage.value)}</b>
            </div>)}</div>
          </div>
          <SourceNote><Denominator stat={total} /></SourceNote>
        </>}
      </Card>
      <Card title="What is in the dataset?" subtitle="Inferred column types · all original columns">
        <div className="bar-chart">{[['numeric_columns', 'Numerical columns'], ['text_columns', 'Text columns']].map(([key, label]) => {
          const stat = stats[key]
          return <div className="bar-row" key={key}><div><span>{label}</span><strong>{number(stat.value)}</strong></div><div className="bar-track"><span style={{ width: `${stat.value / stat.denominator.value * 100}%` }} /></div></div>
        })}</div>
        <SourceNote><Denominator stat={columns} /></SourceNote>
        <Link className="text-link" to="/data-quality">Explore the data-quality findings</Link>
      </Card>
    </div>
    <Card title="What the outcomes mean" className="target-explainer">
      <div className="grid two"><div><h3>Repayment difficulties</h3><p>The application met the dataset's original difficulty criteria. Exact late-payment cutoffs are not disclosed.</p></div><div><h3>Otherwise under the definition</h3><p>The difficulty criteria were not met. This is not a guarantee of future repayment.</p></div></div>
      <TechnicalDetails><p>{data.population}</p><p>{data.target_definition}</p><p>Column types are inferred source types, not the selected model predictors. These outcomes are observed labels, not model scores.</p><SourceNote generated={report.generated_at}>{data.source}. {data.interpretation}</SourceNote></TechnicalDetails>
    </Card>
  </>
}
