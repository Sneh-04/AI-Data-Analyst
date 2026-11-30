import React, { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useDataset } from '../api/DatasetContext.jsx'
import { datasetApi } from '../api/client.js'
import EmptyState from '../components/EmptyState.jsx'
import PageHeading from '../components/PageHeading.jsx'
import ProfileFailureNotice from '../components/ProfileFailureNotice.js'
import {
  getProfileState,
  isCompleteProfileResponse,
  noStatisticsMessage,
  profileFailureMessage,
  profileMetricValue,
} from '../utils/profilePresentation.js'

const INITIAL_WEIGHTS = {
  completeness: 0.35,
  uniqueness: 0.25,
  consistency: 0.20,
  outliers: 0.20,
}

const QUALITY_LABELS = [
  ['completeness', 'Completeness'],
  ['uniqueness', 'Uniqueness'],
  ['consistency', 'Consistency'],
  ['outliers_score', 'Outlier score'],
]

const numberFormat = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 })

function formatNumber(value) {
  return typeof value === 'number' && Number.isFinite(value) ? numberFormat.format(value) : '—'
}

function formatBytes(value) {
  if (typeof value !== 'number' || !Number.isFinite(value) || value < 0) return '—'
  if (value < 1024) return `${value} B`
  const units = ['KB', 'MB', 'GB']
  let amount = value
  let unitIndex = -1
  do {
    amount /= 1024
    unitIndex += 1
  } while (amount >= 1024 && unitIndex < units.length - 1)
  return `${formatNumber(amount)} ${units[unitIndex]}`
}

function errorMessage(error) {
  return error.response?.data?.detail || error.response?.data?.message || error.message
}

function SectionHeading({ eyebrow, title, detail }) {
  return (
    <div className="profile-section-heading">
      <div>
        <p className="eyebrow">{eyebrow}</p>
        <h2>{title}</h2>
      </div>
      {detail && <p>{detail}</p>}
    </div>
  )
}

function QualityScore({ health, loading, error, onRetry }) {
  return (
    <section className="card quality-card" aria-labelledby="quality-title">
      <div className="quality-header">
        <div>
          <p className="eyebrow">DATA QUALITY</p>
          <h2 id="quality-title">Quality assessment</h2>
          <p className="muted-copy">A composite score across completeness, uniqueness, consistency, and outliers.</p>
        </div>
        {health && (
          <div className="quality-total">
            <strong>{health.score}%</strong>
            <span>{health.grade}</span>
          </div>
        )}
      </div>

      {loading && <p className="loading-inline" role="status">Assessing data quality…</p>}
      {error && <div className="alert alert-error" role="alert">{error} <button type="button" className="inline-retry" onClick={onRetry}>Retry</button></div>}

      {health && (
        <>
          <div className="quality-facets">
            {QUALITY_LABELS.map(([key, label]) => {
              const score = Number(health[key])
              return (
                <div className="quality-facet" key={key}>
                  <div className="quality-facet-label"><span>{label}</span><strong>{formatNumber(score)}%</strong></div>
                  <progress max="100" value={Number.isFinite(score) ? score : 0} aria-label={`${label} ${formatNumber(score)} percent`} />
                </div>
              )
            })}
          </div>
          {health.score_trend && (
            <p className={`trend-note ${health.score_trend === 'declining' ? 'is-declining' : 'is-improving'}`}>
              Quality trend vs. previous assessment ({health.previous_score}%): {health.score_trend}.
            </p>
          )}
          {health.sentinel_missing_count > 0 && (
            <p className="alert alert-info quality-note">
              The assessment flagged {health.sentinel_missing_count.toLocaleString()} placeholder value{health.sentinel_missing_count === 1 ? '' : 's'} (such as -99, N/A, or none) as possible hidden missing data. These values are not counted as blank cells in the column profile.
            </p>
          )}
          {health.mnar_signals?.length > 0 && (
            <div className="quality-findings">
              <h3>Missingness signals</h3>
              <ul>{health.mnar_signals.map((signal, index) => <li key={`${index}-${signal}`}>{signal}</li>)}</ul>
              <p className="muted-copy">These are signals only; the missingness mechanism cannot be established from observed data alone.</p>
            </div>
          )}
          <div className="quality-findings">
            <h3>Assessment findings</h3>
            <ul className="quality-issue-list">
              {(health.issues || []).map((issue, index) => <li key={`${index}-${issue}`}>{issue}</li>)}
            </ul>
          </div>
        </>
      )}
    </section>
  )
}

function ProfileTable({ profiles }) {
  return (
    <div className="table-wrap profile-table-wrap">
      <table className="profile-table">
        <thead>
          <tr><th>Column</th><th>Inferred type</th><th>Missing</th><th>Distinct</th><th>Column signal</th><th>Profile summary</th></tr>
        </thead>
        <tbody>
          {profiles.map(profile => (
            <tr key={profile.name}>
              <td className="profile-column-name">{profile.name}</td>
              <td><span className={`column-type type-${profile.kind.toLowerCase().replace(/[^a-z]+/g, '-')}`}>{profile.kind}</span></td>
              <td>
                <span>{profile.missingCount.toLocaleString()} ({profile.missingPercent.toFixed(1)}%)</span>
                <span className="missing-track" aria-hidden="true"><span style={{ width: `${profile.missingPercent}%` }} /></span>
              </td>
              <td>{profile.uniqueCount.toLocaleString()}</td>
              <td>
                {profile.constant && <span className="profile-signal">Constant</span>}
                {profile.allMissing && <span className="profile-signal">All missing</span>}
                {!profile.constant && !profile.allMissing && '—'}
              </td>
              <td className="profile-summary-detail">{profile.summary}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function NumericStatistics({ stats, loading, error, emptyDataset }) {
  const columns = Object.keys(stats)
  return (
    <section className="card profile-data-card">
      <SectionHeading eyebrow="DISTRIBUTION" title="Numeric statistics" detail="Descriptive statistics returned by the analysis service." />
      {loading && <p className="loading-inline" role="status">Calculating numeric statistics…</p>}
      {error && <p className="alert alert-error" role="alert">{error}</p>}
      {!loading && !error && columns.length === 0 && <p className="profile-empty">{noStatisticsMessage('numeric', emptyDataset ? 'empty' : 'success')}</p>}
      {!loading && !error && columns.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Column</th><th>Count</th><th>Mean</th><th>Std. dev.</th><th>Min</th><th>Q1</th><th>Median</th><th>Q3</th><th>Max</th></tr></thead>
            <tbody>{columns.map(column => (
              <tr key={column}>
                <td className="profile-column-name">{column}</td>
                <td>{formatNumber(stats[column].count)}</td>
                <td>{formatNumber(stats[column].mean)}</td>
                <td>{formatNumber(stats[column].std)}</td>
                <td>{formatNumber(stats[column].min)}</td>
                <td>{formatNumber(stats[column].q1)}</td>
                <td>{formatNumber(stats[column].median)}</td>
                <td>{formatNumber(stats[column].q3)}</td>
                <td>{formatNumber(stats[column].max)}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
    </section>
  )
}

function CategoricalStatistics({ stats, loading, error, columnKinds, emptyDataset }) {
  const columns = Object.keys(stats)
  return (
    <section className="card profile-data-card">
      <SectionHeading eyebrow="CATEGORY BREAKDOWN" title="Categorical statistics" detail="Most frequent values and their observed frequency." />
      {loading && <p className="loading-inline" role="status">Calculating categorical statistics…</p>}
      {error && <p className="alert alert-error" role="alert">{error}</p>}
      {!loading && !error && columns.length === 0 && <p className="profile-empty">{noStatisticsMessage('categorical', emptyDataset ? 'empty' : 'success')}</p>}
      {!loading && !error && columns.length > 0 && (
        <div className="category-profile-grid">
          {columns.map(column => {
            const item = stats[column]
            const categories = Object.entries(item.distribution || {})
            const kind = columnKinds[column] || 'Categorical'
            const typeClass = kind.toLowerCase().replace(/[^a-z]+/g, '-')
            return (
              <article className="category-profile" key={column}>
                <div className="category-profile-heading">
                  <div><h3>{column}</h3><span>{Number(item.unique_count).toLocaleString()} unique values</span></div>
                  <span className={`column-type type-${typeClass}`}>{kind}</span>
                </div>
                <p className="category-top-value">Most frequent <strong>{String(item.top_value)}</strong></p>
                {categories.length > 0 && (
                  <ul className="category-distribution">
                    {categories.map(([value, detail]) => (
                      <li key={value}>
                        <div className="category-distribution-label"><span title={value}>{value}</span><strong>{detail.count.toLocaleString()} <small>({formatNumber(detail.percentage)}%)</small></strong></div>
                        <progress max="100" value={detail.percentage} aria-label={`${value}: ${formatNumber(detail.percentage)} percent`} />
                      </li>
                    ))}
                  </ul>
                )}
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}

function CorrelationStatistics({ result, loading, error }) {
  const matrix = result?.correlation || {}
  const columns = Object.keys(matrix)
  return (
    <section className="card profile-data-card">
      <SectionHeading eyebrow="RELATIONSHIPS" title="Correlation matrix" detail="Pearson correlations across numeric columns; correlation does not imply causation." />
      {loading && <p className="loading-inline" role="status">Calculating correlations…</p>}
      {error && <p className="alert alert-error" role="alert">{error}</p>}
      {!loading && !error && columns.length < 2 && <p className="profile-empty">At least two numeric columns are needed to calculate a correlation matrix.</p>}
      {!loading && !error && columns.length >= 2 && (
        <div className="table-wrap correlation-wrap">
          <table className="correlation-table">
            <thead><tr><th>Column</th>{columns.map(column => <th key={column}>{column}</th>)}</tr></thead>
            <tbody>{columns.map(row => (
              <tr key={row}>
                <th scope="row">{row}</th>
                {columns.map(column => {
                  const value = matrix[row]?.[column]
                  const strength = typeof value === 'number' ? Math.min(Math.abs(value), 1) : 0
                  const color = value >= 0
                    ? `rgba(51, 104, 190, ${strength * 0.2})`
                    : `rgba(190, 74, 91, ${strength * 0.2})`
                  return <td key={column} style={{ backgroundColor: value == null ? '#f7f8fb' : color }}>{value == null ? '—' : Number(value).toFixed(3)}</td>
                })}
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
    </section>
  )
}

function MissingnessSummary({ result, loading, error }) {
  if (loading) {
    return <section className="card missingness-card"><p className="loading-inline" role="status">Analyzing missingness…</p></section>
  }
  if (error) {
    return <section className="card missingness-card"><p className="alert alert-error" role="alert">{error}</p></section>
  }
  if (!result) return null

  const columns = [...(result.columns || [])]
    .filter(column => column.missing_count > 0)
    .sort((left, right) => right.missing_count - left.missing_count)
  const visibleColumns = columns.slice(0, 20)
  const rowDistribution = [...(result.row_missingness_distribution || [])]
    .sort((left, right) => right.row_count - left.row_count)
    .slice(0, 10)

  return (
    <section className="card missingness-card">
      <SectionHeading eyebrow="MISSINGNESS ANALYSIS" title="Missing values"
        detail="Counts describe the selected stored version. They do not identify the missingness mechanism." />
      <div className="missingness-summary-grid">
        <div><strong>{Number(result.missing_cell_count || 0).toLocaleString()}</strong><span>Missing cells</span></div>
        <div><strong>{formatNumber(result.missing_percentage)}%</strong><span>Overall missing</span></div>
        <div><strong>{Number(result.complete_row_count || 0).toLocaleString()}</strong><span>Complete rows</span></div>
        <div><strong>{Number(result.rows_with_missing_count || 0).toLocaleString()}</strong><span>Rows with missing cells</span></div>
        <div><strong>{(result.entirely_missing_columns || []).length.toLocaleString()}</strong><span>Entirely missing columns</span></div>
      </div>
      <div className="missingness-detail-grid">
        <div>
          <h3>Columns with missing values</h3>
          {visibleColumns.length === 0
            ? <p className="profile-empty">No missing values found in the selected version.</p>
            : <ul className="missingness-column-list">
              {visibleColumns.map(column => (
                <li key={column.name}>
                  <div className="missingness-column-label">
                    <strong>{column.name}</strong>
                    <span>{Number(column.missing_count).toLocaleString()} missing · {Number(column.non_missing_count).toLocaleString()} observed · {formatNumber(column.missing_percentage)}%</span>
                  </div>
                  <div className="missingness-track" aria-hidden="true">
                    <span style={{ width: `${Math.min(100, Math.max(0, column.missing_percentage))}%` }} />
                  </div>
                </li>
              ))}
            </ul>}
          {columns.length > visibleColumns.length
            && <p className="muted-copy">Showing the 20 columns with the most missing cells ({columns.length} columns have missing values).</p>}
        </div>
        <div>
          <h3>Rows by missing-cell count</h3>
          {rowDistribution.length === 0
            ? <p className="profile-empty">No rows are available.</p>
            : <ul className="row-missingness-list">
              {rowDistribution.map(item => (
                <li key={item.missing_cells_per_row}>
                  <span>{item.missing_cells_per_row} missing</span>
                  <strong>{Number(item.row_count).toLocaleString()} rows</strong>
                </li>
              ))}
            </ul>}
          {(result.columns_without_missing || []).length > 0 && (
            <p className="muted-copy">No missing values: {result.columns_without_missing.join(', ')}</p>
          )}
          {(result.entirely_missing_columns || []).length > 0 && (
            <p className="alert alert-warning" role="status">
              Entirely missing: {result.entirely_missing_columns.join(', ')}
            </p>
          )}
          {(result.top_column_cooccurrence || []).length > 0 && (
            <>
              <h3>Most frequent co-occurrence</h3>
              <ul className="row-missingness-list">
                {result.top_column_cooccurrence.slice(0, 5).map(item => (
                  <li key={item.columns.join('|')}>
                    <span>{item.columns.join(' + ')}</span>
                    <strong>{Number(item.co_missing_row_count).toLocaleString()} rows</strong>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      </div>
    </section>
  )
}

export default function Overview() {
  const { datasetId, fileName, activeVersion } = useDataset()
  const [health, setHealth] = useState(null)
  const [scoreHistory, setScoreHistory] = useState([])
  const [healthLoading, setHealthLoading] = useState(false)
  const [healthError, setHealthError] = useState('')
  const [historyError, setHistoryError] = useState('')
  const [useCustomWeights, setUseCustomWeights] = useState(false)
  const [weights, setWeights] = useState(INITIAL_WEIGHTS)
  const [weightError, setWeightError] = useState('')
  const [profile, setProfile] = useState({
    numeric: {}, categorical: {}, correlation: null, columns: [], summary: null, source: null,
  })
  const [missingness, setMissingness] = useState(null)
  const [profileLoading, setProfileLoading] = useState({
    profile: false, missingness: false, numeric: false, categorical: false, correlation: false,
  })
  const [profileErrors, setProfileErrors] = useState({
    profile: '', missingness: '', numeric: '', categorical: '', correlation: '',
  })
  const [profileRetryKey, setProfileRetryKey] = useState(0)
  const [sentinelDraft, setSentinelDraft] = useState('')
  const [sentinelValues, setSentinelValues] = useState([])
  const [sentinelError, setSentinelError] = useState('')
  const validWeights = Math.abs(Object.values(weights).reduce((sum, weight) => sum + weight, 0) - 1) < 0.001

  const runHealthAssessment = async (id, currentWeights) => {
    setHealthLoading(true)
    setHealthError('')
    setHistoryError('')
    setHealth(null)
    setScoreHistory([])
    try {
      const payload = currentWeights ? { weights: currentWeights } : {}
      const result = await datasetApi.healthScore(id, payload)
      setHealth(result)
      try {
        setScoreHistory(await datasetApi.healthScoreHistory(id))
      } catch (requestError) {
        setHistoryError(errorMessage(requestError))
      }
    } catch (requestError) {
      setHealthError(errorMessage(requestError))
    } finally {
      setHealthLoading(false)
    }
  }

  useEffect(() => {
    if (!datasetId || (useCustomWeights && !validWeights)) return undefined
    const timer = window.setTimeout(() => {
      void runHealthAssessment(datasetId, useCustomWeights ? weights : null)
    }, 250)
    return () => window.clearTimeout(timer)
  }, [datasetId, useCustomWeights, validWeights, weights])

  useEffect(() => {
    if (!datasetId) return undefined
    let active = true
    const options = {
      ...(activeVersion !== null ? { versionNumber: activeVersion } : {}),
      sentinelValues,
    }
    setProfile({ numeric: {}, categorical: {}, correlation: null, columns: [], summary: null, source: null })
    setMissingness(null)
    setProfileLoading({ profile: true, missingness: true, numeric: true, categorical: true, correlation: true })
    setProfileErrors({ profile: '', missingness: '', numeric: '', categorical: '', correlation: '' })

    const requests = [
      ['profile', datasetApi.profile(datasetId, options)],
      ['missingness', datasetApi.missingness(datasetId, options)],
      ['correlation', datasetApi.correlationStats(datasetId, options)],
    ]
    requests.forEach(([kind, request]) => {
      request.then(result => {
        if (!active) return
        if (kind === 'profile') {
          if (!isCompleteProfileResponse(result)) {
            setProfileErrors(current => ({
              ...current,
              profile: 'The profiling service returned an incomplete response. Retry profiling.',
            }))
            return
          }
          setProfile(current => ({
            ...current,
            columns: result.columns || [],
            numeric: result.numeric_stats || {},
            categorical: result.categorical_stats || {},
            summary: result,
            source: result.source || null,
          }))
        } else if (kind === 'missingness') {
          setMissingness(result)
        } else {
          setProfile(current => ({ ...current, correlation: result }))
        }
      }).catch(requestError => {
        if (!active) return
        const errorKind = kind === 'profile' ? 'profile' : kind
        setProfileErrors(current => ({
          ...current,
          [errorKind]: kind === 'profile' ? profileFailureMessage(requestError) : errorMessage(requestError),
        }))
      }).finally(() => {
        if (!active) return
        setProfileLoading(current => ({
          ...current,
          [kind]: false,
          ...(kind === 'profile' ? { numeric: false, categorical: false } : {}),
        }))
      })
    })

    return () => { active = false }
  }, [datasetId, activeVersion, sentinelValues, profileRetryKey])

  const columnProfiles = useMemo(() => profile.columns.map(column => {
    const kind = column.inferred_type
    const numeric = column.numeric_stats
    const categorical = column.categorical_stats
    const summary = numeric
      ? `Mean ${formatNumber(numeric.mean)} · median ${formatNumber(numeric.median)} · range ${formatNumber(numeric.minimum)}–${formatNumber(numeric.maximum)}`
      : categorical?.top_values?.length
        ? `Top value: ${String(categorical.top_values[0].value)} · ${Number(categorical.unique_count).toLocaleString()} unique`
        : column.datetime_stats
          ? `${column.datetime_stats.minimum} to ${column.datetime_stats.maximum}`
          : column.unique_count > 0
            ? `${Number(column.unique_count).toLocaleString()} distinct values`
            : 'No populated values'
    return {
      name: column.name,
      kind: kind ? kind[0].toUpperCase() + kind.slice(1) : 'Unknown',
      missingCount: column.missing_count,
      missingPercent: column.missing_percentage,
      uniqueCount: column.unique_count,
      constant: column.constant,
      allMissing: column.all_missing,
      summary,
    }
  }), [profile.columns])
  const profileState = getProfileState({
    loading: profileLoading.profile,
    error: profileErrors.profile,
    summary: profile.summary,
  })
  const profileReady = profileState === 'success' || profileState === 'empty'
  const numericCount = columnProfiles.filter(column => column.kind === 'Numeric').length
  const categoricalCount = columnProfiles.filter(column => ['Categorical', 'Boolean'].includes(column.kind)).length
  const columnKinds = Object.fromEntries(columnProfiles.map(column => [column.name, column.kind]))
  const history = Array.isArray(scoreHistory) ? scoreHistory : []

  const applySentinels = () => {
    const values = sentinelDraft.split(',').map(value => value.trim()).filter(Boolean)
    if (values.length > 50 || values.some(value => value.length > 128)) {
      setSentinelError('Use at most 50 sentinel values, each no longer than 128 characters.')
      return
    }
    setSentinelError('')
    setSentinelValues([...new Set(values)])
  }

  const handleWeightChange = (key, value) => {
    const parsed = Number.parseFloat(value)
    const nextWeight = Number.isFinite(parsed) ? parsed : 0
    const nextWeights = { ...weights, [key]: nextWeight }
    const sum = Object.values(nextWeights).reduce((total, weight) => total + weight, 0)
    setWeights(nextWeights)
    setWeightError(Math.abs(sum - 1) < 0.001 ? '' : `Weights sum to ${sum.toFixed(3)}; they must equal 1.0.`)
  }

  if (!datasetId) {
    return (
      <section className="empty-state">
        <p className="eyebrow">YOUR WORKSPACE</p>
        <h2>Save your dataset to continue</h2>
        <p>Select or upload a stored dataset before requesting its profile and quality assessment.</p>
        <Link className="button-link" to="/upload">Upload dataset <span aria-hidden="true">→</span></Link>
      </section>
    )
  }

  return (
    <div className="overview-page">
      <PageHeading eyebrow="DATA PROFILE" title="Dataset overview"
        description="Inspect the dataset structure, column distributions, numeric relationships, and quality signals." />

      <section className="profile-summary">
        <div className="profile-summary-title">
          <span className="profile-dataset-icon" aria-hidden="true">DATA</span>
          <div><p className="eyebrow">PROFILED DATASET</p><h2>{fileName || `Dataset #${datasetId}`}</h2></div>
        </div>
        <div className="profile-summary-metrics">
          <div><strong>{profileMetricValue(profile.summary, 'row_count', profileState, value => value.toLocaleString())}</strong><span>Rows</span></div>
          <div><strong>{profileMetricValue(profile.summary, 'column_count', profileState, value => value.toLocaleString())}</strong><span>Columns</span></div>
          <div><strong>{profileMetricValue(profile.summary, 'cell_count', profileState, value => value.toLocaleString())}</strong><span>Total cells</span></div>
          <div><strong>{profileMetricValue(profile.summary, 'missing_cell_count', profileState, value => `${value.toLocaleString()} (${formatNumber(profile.summary.missing_percentage)}%)`)}</strong><span>Missing cells</span></div>
          <div><strong>{profileMetricValue(profile.summary, 'duplicate_row_count', profileState, value => value.toLocaleString())}</strong><span>Duplicate rows</span></div>
          <div><strong>{profileReady ? `${numericCount} / ${categoricalCount}` : '—'}</strong><span>Numeric / categorical</span></div>
          <div><strong>{profileMetricValue(profile.summary, 'estimated_dataframe_memory_bytes', profileState, formatBytes)}</strong><span>In-memory table estimate</span></div>
        </div>
      </section>

      <section className="card profile-columns-card">
        <SectionHeading eyebrow="AUTOMATED PROFILE" title="Column profile"
          detail="Results are computed from the authorized stored dataset version; no row data is sent by the browser." />
        {profileLoading.profile && <p className="loading-inline" role="status">Profiling stored dataset…</p>}
          {profileErrors.profile && (
            <ProfileFailureNotice
              message={profileErrors.profile}
              onRetry={() => setProfileRetryKey(key => key + 1)}
            />
          )}
          {profileState === 'empty' && (
            <p className="profile-empty" role="status">
              This dataset has no data rows. Column definitions are shown where available.
            </p>
          )}
        {!profileLoading.profile && !profileErrors.profile && columnProfiles.length > 0
          && <ProfileTable profiles={columnProfiles.slice(0, 100)} />}
        {columnProfiles.length > 100 && <p className="muted-copy">Showing the first 100 of {columnProfiles.length} columns.</p>}
          {profileState === 'success' && columnProfiles.length === 0
          && <p className="profile-empty">This stored dataset contains no columns.</p>}
      </section>

      <MissingnessSummary
        result={missingness}
        loading={profileLoading.missingness}
        error={profileErrors.missingness}
      />

      <section className="card quality-settings">
        <details>
          <summary>Missing-value settings <span>Optional exact sentinel values</span></summary>
          <p className="muted-copy">
            Empty fields, nulls, NaN and whitespace-only cells are missing by default. Zero, false and “Unknown” remain observed unless configured here.
          </p>
          <label className="sentinel-settings">
            Sentinel values, comma separated
            <input value={sentinelDraft} onChange={event => setSentinelDraft(event.target.value)}
              placeholder="-999, Unknown" aria-label="Optional missing-value sentinels" />
          </label>
          <button type="button" onClick={applySentinels}>Apply missing-value settings</button>
          {sentinelError && <p className="alert alert-error" role="alert">{sentinelError}</p>}
          <p className="muted-copy">
            Active sentinels: {sentinelValues.length ? sentinelValues.join(', ') : 'none'}.
            Applying these settings only changes the analysis; stored data is not edited.
          </p>
        </details>
      </section>

      <QualityScore
        health={health}
        loading={healthLoading}
        error={healthError}
        onRetry={() => void runHealthAssessment(datasetId, useCustomWeights && validWeights ? weights : null)}
      />

      <section className="card quality-settings">
        <details>
          <summary>Assessment settings <span>Customize the composite quality score weights</span></summary>
          <label className="custom-weight-toggle">
            <input type="checkbox" checked={useCustomWeights} onChange={event => {
              setWeightError('')
              setUseCustomWeights(event.target.checked)
            }} />
            Use custom weights
          </label>
          {useCustomWeights && (
            <div className="weight-settings">
              <div className="custom-weight-grid">
                {Object.entries(weights).map(([key, value]) => (
                  <label key={key}>
                    {key === 'outliers' ? 'Outliers' : key[0].toUpperCase() + key.slice(1)}
                    <input type="number" min="0" max="1" step="0.01" value={value}
                      onChange={event => handleWeightChange(key, event.target.value)} />
                  </label>
                ))}
              </div>
              {weightError && <p className="alert alert-info" role="status">{weightError}</p>}
              {weightError && health && <p className="muted-copy">The score above reflects the last valid assessment; it has not been recalculated with these weights.</p>}
              {!weightError && <p className="weight-valid">Weights sum to 1.0. The score will be reassessed automatically.</p>}
            </div>
          )}
        </details>
      </section>

      {(profileState !== 'error') && (
        <div className="profile-stat-grid">
          <NumericStatistics
            stats={profile.numeric}
            loading={profileLoading.numeric || profileState === 'unavailable'}
            error={profileErrors.numeric}
            emptyDataset={profileState === 'empty'}
          />
          <CategoricalStatistics
            stats={profile.categorical}
            loading={profileLoading.categorical || profileState === 'unavailable'}
            error={profileErrors.categorical}
            columnKinds={columnKinds}
            emptyDataset={profileState === 'empty'}
          />
        </div>
      )}

      <CorrelationStatistics
        result={profile.correlation}
        loading={profileLoading.correlation}
        error={profileErrors.correlation}
      />

      <section className="card profile-history-card">
        <SectionHeading eyebrow="QUALITY OVER TIME" title="Assessment history" detail="Stored quality assessments for this dataset." />
        {historyError && <p className="alert alert-error" role="alert">History could not be loaded: {historyError}</p>}
        {!historyError && history.length === 0 && (
          <p className="profile-empty">{healthLoading ? 'Loading assessment history…' : 'No quality assessments have been recorded yet.'}</p>
        )}
        {history.length > 0 && (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Assessed</th><th>Score</th><th>Grade</th></tr></thead>
              <tbody>{history.map(entry => (
                <tr key={entry.id}>
                  <td>{new Date(entry.assessedAt).toLocaleString()}</td>
                  <td>{entry.score}%</td>
                  <td>{entry.grade}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
