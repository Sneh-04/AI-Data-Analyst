import React, { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useDataset } from '../api/DatasetContext.jsx'
import { datasetApi, getApiErrorMessage } from '../api/client.js'
import EmptyState from '../components/EmptyState.jsx'
import MyDatasets from '../components/MyDatasets.jsx'
import PageHeading from '../components/PageHeading.jsx'
import { getDashboardMetrics } from '../utils/dashboardMetrics.js'

const analysisLinks = [
  { to: '/overview', title: 'Data quality', description: 'Review completeness, consistency, and quality history.', icon: '01' },
  { to: '/cleaning', title: 'Cleaning studio', description: 'Repair missing values, duplicates, and outliers.', icon: '02' },
  { to: '/visualization', title: 'EDA & charts', description: 'Explore columns and build a quick visualization.', icon: '03' },
  { to: '/insights', title: 'Insights', description: 'Generate offline anomaly, trend, and correlation findings.', icon: '04' },
  { to: '/forecasting', title: 'Forecasting', description: 'Evaluate a time-series forecast for your data.', icon: '05' },
  { to: '/reports', title: 'Reports & exports', description: 'Create a downloadable PDF or Excel report.', icon: '06' },
]

function DatasetPreview({ headers, records }) {
  const previewHeaders = headers.slice(0, 6)
  const previewRecords = records.slice(0, 5)

  if (previewRecords.length === 0 || previewHeaders.length === 0) {
    return <p className="muted-copy">This dataset has no rows to preview.</p>
  }

  return (
    <div className="table-wrap dashboard-preview">
      <table>
        <thead>
          <tr>{previewHeaders.map(header => <th key={header}>{header}</th>)}</tr>
        </thead>
        <tbody>
          {previewRecords.map((record, rowIndex) => (
            <tr key={rowIndex}>
              {previewHeaders.map(header => {
                const value = record[header]
                return <td key={header}>{value == null ? '—' : String(value)}</td>
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function Dashboard() {
  const { datasetId, fileName, headers, records } = useDataset()
  const hasDataset = Boolean(datasetId)
  const [health, setHealth] = useState(null)
  const [healthLoading, setHealthLoading] = useState(false)
  const [healthError, setHealthError] = useState('')
  const [healthRequest, setHealthRequest] = useState(0)
  const metrics = useMemo(() => getDashboardMetrics(headers, records), [headers, records])

  useEffect(() => {
    if (!datasetId || records.length === 0) {
      setHealth(null)
      setHealthLoading(false)
      setHealthError('')
      return undefined
    }

    let active = true
    setHealth(null)
    setHealthLoading(true)
    setHealthError('')
    datasetApi.healthScore(datasetId, {})
      .then(result => {
        if (active) setHealth(result)
      })
      .catch(error => {
        if (active) setHealthError(getApiErrorMessage(error, 'Quality score is unavailable.'))
      })
      .finally(() => {
        if (active) setHealthLoading(false)
      })

    return () => { active = false }
  }, [datasetId, records, healthRequest])

  const healthScore = Number(health?.score)
  const hasHealthScore = health?.score != null && Number.isFinite(healthScore)
  const displayedMetrics = [
    { label: 'Rows loaded', value: metrics.rows == null ? '—' : metrics.rows.toLocaleString() },
    { label: 'Columns', value: metrics.columns == null ? '—' : metrics.columns.toLocaleString() },
    { label: 'Missing cells', value: metrics.missingPercent == null ? '—' : `${metrics.missingPercent.toFixed(1)}%` },
    { label: 'Exact duplicates', value: metrics.duplicateRows == null ? '—' : metrics.duplicateRows.toLocaleString() },
    { label: 'Completeness', value: metrics.completeness == null ? '—' : `${metrics.completeness.toFixed(1)}%` },
  ]

  return (
    <div className="dashboard-page">
      <PageHeading
        eyebrow="YOUR WORKSPACE"
        title="Data workspace"
        description="Manage your datasets and move from data quality to exploration, forecasting, and reporting."
      />

      <section className={`dashboard-hero${hasDataset ? ' has-dataset' : ''}`}>
        <div className="dashboard-hero-copy">
          <span className="dashboard-overline">{hasDataset ? 'ACTIVE DATASET' : 'GET STARTED'}</span>
          <h2>{hasDataset ? fileName : 'Bring your data into focus'}</h2>
          <p>
            {hasDataset
              ? 'Your saved dataset is ready. Choose an analysis workflow below or switch datasets at any time.'
              : 'Upload a CSV to profile its quality, prepare it for analysis, and explore what it contains.'}
          </p>
          <div className="dashboard-hero-actions">
            <Link className="button-link" to="/upload">{hasDataset ? 'Upload another dataset' : 'Upload a dataset'} <span aria-hidden="true">→</span></Link>
            {hasDataset && <Link className="dashboard-secondary-link" to="/overview">Review data quality</Link>}
          </div>
        </div>
        {hasDataset && (
          <div className="dashboard-metrics" aria-label="Active dataset statistics">
            {displayedMetrics.map(metric => (
              <div className="dashboard-metric" key={metric.label}>
                <span>{metric.label}</span>
                <strong>{metric.value}</strong>
              </div>
            ))}
            <div className="dashboard-metric" aria-live="polite">
              <span>Quality score</span>
              <strong>{healthLoading ? 'Assessing…' : hasHealthScore ? `${healthScore.toFixed(1)}%` : 'Unavailable'}</strong>
              {health?.grade && <small>{health.grade}</small>}
              {!healthLoading && healthError && (
                <button className="dashboard-metric-retry" type="button" onClick={() => setHealthRequest(request => request + 1)}>
                  Retry assessment
                </button>
              )}
              {!healthLoading && !health && !healthError && records.length === 0 && <small>No rows to assess</small>}
            </div>
          </div>
        )}
      </section>

      <div className="dashboard-section-heading">
        <div>
          <p className="eyebrow">ANALYSIS WORKFLOWS</p>
          <h2>What would you like to do?</h2>
        </div>
      </div>
      <div className="dashboard-workflow-grid">
        {analysisLinks.map(item => (
          <Link className="dashboard-workflow-card" to={item.to} key={item.to}>
            <span className="workflow-index" aria-hidden="true">{item.icon}</span>
            <span className="workflow-card-copy">
              <strong>{item.title}</strong>
              <span>{item.description}</span>
            </span>
            <span className="workflow-arrow" aria-hidden="true">↗</span>
          </Link>
        ))}
      </div>

      <MyDatasets />

      {hasDataset ? (
        <section className="card dashboard-data-card">
          <div className="dashboard-card-heading">
            <div>
              <p className="eyebrow">DATASET SNAPSHOT</p>
              <h2>Preview</h2>
            </div>
            <span className="dashboard-row-count">{records.length.toLocaleString()} rows</span>
          </div>
          <DatasetPreview headers={headers} records={records} />
          {headers.length > 6 && <p className="muted-copy dashboard-preview-note">Showing the first 6 of {headers.length} columns and up to 5 rows.</p>}
        </section>
      ) : (
        <EmptyState
          title="No dataset selected"
          description="Upload a CSV or select one from your saved datasets to begin. Analysis screens use your actual saved data; no sample results are shown."
        />
      )}
    </div>
  )
}
