import React, { useEffect, useState } from 'react'
import { useDataset } from '../api/DatasetContext.jsx'
import { datasetApi, getApiErrorMessage } from '../api/client.js'
import EmptyState from '../components/EmptyState.jsx'
import PageHeading from '../components/PageHeading.jsx'

const insightGroups = [
  { key: 'anomalies', title: 'Anomalies', icon: '!', empty: 'No outliers were flagged.' },
  { key: 'trends', title: 'Trends', icon: '↗', empty: 'No notable date-based change was flagged.' },
  { key: 'correlations', title: 'Correlations', icon: '⌁', empty: 'No strong numeric correlation was flagged.' },
]

export default function Insights() {
  const { records, datasetId } = useDataset()
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    setResult(null)
    setError('')
  }, [datasetId])

  if (records.length === 0) return <EmptyState title="Find the story in your data" description="Upload a dataset to generate anomaly, trend, and correlation insights." />
  if (!datasetId) return <EmptyState title="Save your dataset to continue" description="Upload this dataset to the platform before generating insights." />

  const run = async () => {
    setLoading(true)
    setError('')
    try {
      const response = await datasetApi.insights(datasetId, { records, use_llm: false })
      if (!response?.insights) throw new Error('The insights service returned no analysis results.')
      setResult(response)
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Unable to analyze this dataset.'))
    } finally {
      setLoading(false)
    }
  }

  const insights = result?.insights

  return (
    <div className="analysis-page">
      <PageHeading eyebrow="DISCOVER WHAT MATTERS" title="Insights"
        description="Review data-backed signals across anomalies, date-based trends, and numeric relationships." />

      <section className="card analysis-intro">
        <div>
          <span className="feature-status">Implemented · statistical checks</span>
          <p>These findings are calculated from the selected dataset. AI-generated narrative explanations are not connected yet.</p>
        </div>
        <button type="button" onClick={run} disabled={loading} data-loading={loading}>
          {loading ? 'Analyzing dataset…' : result ? 'Refresh insights' : 'Generate insights'}
        </button>
      </section>
      {error && <p className="alert alert-error" role="alert">{error}</p>}

      {result && (
        <section className="analysis-results" aria-live="polite">
          <div className="analysis-result-summary">
            <div className="analysis-stat">
              <span>Rows analyzed</span><strong>{Number(insights.row_count ?? records.length).toLocaleString()}</strong>
            </div>
            <div className="analysis-stat">
              <span>Columns analyzed</span><strong>{Number(insights.column_count ?? 0).toLocaleString()}</strong>
            </div>
            <p className="analysis-complete">Analysis complete for {records.length.toLocaleString()} loaded rows.</p>
          </div>

          {result.executive_summary && <p className="alert alert-info">{result.executive_summary}</p>}
          <div className="insights-grid">
            {insightGroups.map(group => {
              const findings = Array.isArray(insights[group.key]) ? insights[group.key] : []
              return (
                <article className="card insight-card" key={group.key}>
                  <span className={`insight-icon ${group.key}-icon`} aria-hidden="true">{group.icon}</span>
                  <h3>{group.title}</h3>
                  {findings.length
                    ? <ul className="insight-list">{findings.map((finding, index) => <li key={`${group.key}-${index}`}>{finding}</li>)}</ul>
                    : <p className="analysis-empty-result">{group.empty}</p>}
                </article>
              )
            })}
          </div>
          <p className="analysis-footnote">Correlations describe association and do not establish cause and effect.</p>
        </section>
      )}
    </div>
  )
}
