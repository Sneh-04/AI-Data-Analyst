import React, { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useDataset } from '../api/DatasetContext.jsx'
import api, { datasetApi } from '../api/client.js'
import { buildCleaningRequest, buildImputationRequest } from '../api/imputationRequests.js'
import EmptyState from '../components/EmptyState.jsx'
import PageHeading from '../components/PageHeading.jsx'

function isMissing(value) {
  return value == null || (typeof value === 'string' && value.trim() === '')
}

function errorMessage(error) {
  return error.response?.data?.detail || error.response?.data?.message || error.response?.data?.code || error.message
}

function identifierLike(column) {
  const tokens = column.split(/(?<=[a-z0-9])(?=[A-Z])|[^A-Za-z0-9]+/).filter(Boolean).map(token => token.toLowerCase())
  const compact = tokens.join('')
  return tokens.some(token => ['id', 'uuid', 'guid', 'identifier'].includes(token))
    || ['recordid', 'rowid', 'objectid', 'customerid'].includes(compact)
}

function getMissingProfile(headers, records) {
  return headers.map(column => {
    const missing = records.filter(record => isMissing(record[column])).length
    return { column, missing, percent: records.length ? (missing / records.length) * 100 : 0 }
  }).filter(item => item.missing > 0).sort((left, right) => right.missing - left.missing)
}

function CleaningSummary({ summary, strategy, status }) {
  const imputation = strategy === 'multiple'
  return (
    <section className="card cleaning-result-card" aria-live="polite">
      <div className="cleaning-result-heading">
        <div><p className="eyebrow">CLEANING RESULT</p><h2>Changes reviewed</h2></div>
        <span className="cleaning-result-badge">{status === 'no_changes' ? 'No changes' : 'Version saved'}</span>
      </div>
      <div className="cleaning-result-metrics">
        <div><strong>{Number(imputation ? 0 : summary.rows_removed || 0).toLocaleString()}</strong><span>Duplicate rows removed</span></div>
        <div><strong>{Number(imputation ? summary.imputedCellCount || 0 : summary.nulls_fixed || 0).toLocaleString()}</strong><span>Missing cells filled</span></div>
        <div><strong>{Number(imputation ? summary.rowCount || 0 : summary.cleaned_rows || 0).toLocaleString()}</strong><span>Rows remaining</span></div>
        <div><strong>{Number(imputation ? summary.unresolvedCellCount || 0 : summary.cleaned_nulls || 0).toLocaleString()}</strong><span>Unresolved cells</span></div>
      </div>
      {imputation && (
        <p className="alert alert-warning cleaning-method-warning">
          NFCP-MI creates one point-filled output, not pooled inferential results. Use <Link to="/inference">Inference</Link> for imputation-aware intervals.
        </p>
      )}
    </section>
  )
}

export default function Cleaning() {
  const { records, headers, setRecords, setActiveVersion, datasetId, activeVersion } = useDataset()
  const numericHeaders = useMemo(() => headers.filter(header => {
    const values = records.map(record => record[header]).filter(value => !isMissing(value))
    return values.length > 0 && values.every(value =>
      typeof value === 'number' || (typeof value === 'string' && value.trim() !== '' && Number.isFinite(Number(value))))
  }), [headers, records])
  const missingProfile = useMemo(() => getMissingProfile(headers, records), [headers, records])
  const identifierSuggestions = useMemo(() => headers.filter(identifierLike), [headers])
  const duplicateRows = useMemo(() => {
    const seen = new Set()
    let duplicates = 0
    records.forEach(record => {
      const signature = JSON.stringify(headers.map(header => record[header] ?? null))
      if (seen.has(signature)) duplicates += 1
      else seen.add(signature)
    })
    return duplicates
  }, [headers, records])

  const [strategy, setStrategy] = useState('auto')
  const [outlierMethod, setOutlierMethod] = useState('iqr')
  const [removeDuplicates, setRemoveDuplicates] = useState(true)
  const [selectedOutlierColumns, setSelectedOutlierColumns] = useState([])
  const [summary, setSummary] = useState(null)
  const [cleanedPreview, setCleanedPreview] = useState(null)
  const [previewColumns, setPreviewColumns] = useState([])
  const [imputationResult, setImputationResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [versions, setVersions] = useState([])
  const [versionsLoading, setVersionsLoading] = useState(false)
  const [versionsError, setVersionsError] = useState('')
  const [restoring, setRestoring] = useState(null)
  const [repairLog, setRepairLog] = useState([])
  const [repairTruncated, setRepairTruncated] = useState(false)
  const [showAllRepairs, setShowAllRepairs] = useState(false)
  const [warnings, setWarnings] = useState([])
  const [lastVersion, setLastVersion] = useState(null)
  const [sentinelText, setSentinelText] = useState('')
  const [selectedIdentifiers, setSelectedIdentifiers] = useState([])
  const [domainInputs, setDomainInputs] = useState({})
  const [includePreview, setIncludePreview] = useState(false)
  const [pendingRunId, setPendingRunId] = useState(null)
  const [pendingRunKey, setPendingRunKey] = useState('')
  const [pendingRunRequest, setPendingRunRequest] = useState(null)
  const [currentRunKey, setCurrentRunKey] = useState('')
  const noOutlierColumnsSelected = outlierMethod !== 'none'
    && numericHeaders.length > 0
    && selectedOutlierColumns.length === 0
    && strategy !== 'multiple'

  useEffect(() => {
    setSelectedOutlierColumns(current => {
      if (current.length === 0) return numericHeaders
      const retained = current.filter(column => numericHeaders.includes(column))
      return retained.length === 0 ? numericHeaders : retained
    })
  }, [numericHeaders])

  const loadVersions = async () => {
    if (!datasetId) return
    setVersionsLoading(true)
    setVersionsError('')
    try {
      const result = await api.get(`/datasets/${datasetId}/versions`)
      setVersions(result.data)
      return result.data
    } catch (requestError) {
      setVersionsError(errorMessage(requestError))
      return null
    } finally {
      setVersionsLoading(false)
    }
  }

  useEffect(() => {
    void loadVersions()
  }, [datasetId])

  const finishImputation = async result => {
    setImputationResult(result)
    setSummary(result.summary)
    setPreviewColumns(result.preview?.columns || [])
    setCleanedPreview(result.preview?.records || null)
    setRepairLog([])
    setRepairTruncated(false)
    setShowAllRepairs(false)
    setWarnings(result.warnings || [])
    setLastVersion(result.output?.versionNumber ?? null)
    setCurrentRunKey('')
    setPendingRunId(null)
    setPendingRunKey('')
    setPendingRunRequest(null)
    if (result.output?.versionNumber != null) await loadVersions()
  }

  useEffect(() => {
    if (!datasetId || !pendingRunId || !pendingRunKey || !pendingRunRequest) return undefined
    let cancelled = false
    let timer
    const poll = async () => {
      try {
        const status = await datasetApi.imputationStatus(datasetId, pendingRunId)
        if (cancelled) return
        if (status.status === 'retryable') {
          const retried = await datasetApi.impute(datasetId, pendingRunRequest, pendingRunKey)
          if (cancelled) return
          if (retried.status === 202) {
            timer = window.setTimeout(poll, 2000)
            return
          }
          await finishImputation(retried.data)
          setLoading(false)
          return
        }
        if (status.status === 'completed' || status.status === 'no_changes') {
          const completed = await datasetApi.impute(datasetId, pendingRunRequest, pendingRunKey)
          if (cancelled) return
          if (completed.status === 202) {
            timer = window.setTimeout(poll, 2000)
            return
          }
          await finishImputation(completed.data)
          setLoading(false)
          return
        }
        if (['failed', 'cancelled'].includes(status.status)) {
          setError(`Imputation ${status.status.replace('_', ' ')} (${status.failure?.code || status.status}).`)
          setCurrentRunKey('')
          setPendingRunId(null)
          setPendingRunKey('')
          setPendingRunRequest(null)
          setLoading(false)
          return
        }
        timer = window.setTimeout(poll, 2000)
      } catch (pollError) {
        if (cancelled) return
        setError(`Unable to check imputation status: ${errorMessage(pollError)}`)
        timer = window.setTimeout(poll, 2000)
      }
    }
    timer = window.setTimeout(poll, 2000)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [datasetId, pendingRunId, pendingRunKey, pendingRunRequest])

  const runCleaning = async () => {
    let waitingForRun = false
    setLoading(true)
    setError('')
    setSummary(null)
    setImputationResult(null)
    setCleanedPreview(null)
    setPreviewColumns([])
    setRepairLog([])
    setWarnings([])
    try {
      if (strategy === 'multiple') {
        let request = currentRunKey ? pendingRunRequest : null
        if (!request) {
          const sentinelValues = sentinelText.split(/\r?\n/).map(value => value.trim()).filter(Boolean)
          if (sentinelValues.length > 50 || sentinelValues.some(value => value.length > 128)
            || new Set(sentinelValues).size !== sentinelValues.length) {
            throw new Error('Use up to 50 unique sentinel values, each no longer than 128 characters.')
          }
          const domainConstraints = {}
          Object.entries(domainInputs).forEach(([column, input]) => {
            const hasMinimum = input.minValue !== ''
            const hasMaximum = input.maxValue !== ''
            if (!hasMinimum && !hasMaximum && !input.integer) return
            const minimum = hasMinimum ? Number(input.minValue) : null
            const maximum = hasMaximum ? Number(input.maxValue) : null
            if ((hasMinimum && !Number.isFinite(minimum)) || (hasMaximum && !Number.isFinite(maximum))) {
              throw new Error(`Domain bounds for ${column} must be finite numbers.`)
            }
            if (minimum != null && maximum != null && minimum > maximum) {
              throw new Error(`Minimum exceeds maximum for ${column}.`)
            }
            domainConstraints[column] = {
              ...(minimum == null ? {} : { minValue: minimum }),
              ...(maximum == null ? {} : { maxValue: maximum }),
              integer: Boolean(input.integer),
            }
          })
          request = buildImputationRequest({
            versionNumber: activeVersion,
            sentinelValues,
            identifierColumns: selectedIdentifiers,
            domainConstraints,
            includePreview,
          })
        }
        const idempotencyKey = currentRunKey || window.crypto.randomUUID()
        setCurrentRunKey(idempotencyKey)
        setPendingRunKey(idempotencyKey)
        setPendingRunRequest(request)
        const response = await datasetApi.impute(datasetId, request, idempotencyKey)
        if (response.status === 202) {
          waitingForRun = true
          setPendingRunId(response.data.runId)
          return
        }
        await finishImputation(response.data)
      } else {
        const request = buildCleaningRequest({
          versionNumber: activeVersion,
          strategy,
          removeDuplicates,
          outlierMethod,
          outlierColumns: selectedOutlierColumns,
        })
        const result = await datasetApi.clean(datasetId, request)
        setSummary(result.summary)
        setCleanedPreview(result.cleaned_records)
        setPreviewColumns(headers)
        setRepairLog(result.repair_log || [])
        setRepairTruncated(Boolean(result.repair_log_truncated))
        setShowAllRepairs(false)
        setWarnings(result.warnings || [])
        setImputationResult(null)
        const savedVersions = await loadVersions()
        setLastVersion(savedVersions?.[0]?.versionNumber ?? null)
      }
    } catch (requestError) {
      setError(errorMessage(requestError))
      const status = requestError.response?.status
      if (status < 500 && status !== 0) {
        setCurrentRunKey('')
        setPendingRunKey('')
        setPendingRunRequest(null)
      }
    } finally {
      if (!waitingForRun) setLoading(false)
    }
  }

  const restoreVersion = async (versionNumber, preserveResult = false) => {
    setRestoring(versionNumber)
    setError('')
    try {
      const result = await api.post(`/datasets/${datasetId}/versions/${versionNumber}/restore`)
      setRecords(result.data.records)
      const restoredVersion = result.data.versionNumber ?? versionNumber
      setActiveVersion(restoredVersion)
      if (!preserveResult) {
        setSummary(null)
        setCleanedPreview(null)
        setRepairLog([])
        setWarnings([])
      }
      setLastVersion(restoredVersion)
    } catch (requestError) {
      setError(errorMessage(requestError))
    } finally {
      setRestoring(null)
    }
  }

  const toggleOutlierColumn = column => {
    setSelectedOutlierColumns(current => current.includes(column)
      ? current.filter(item => item !== column)
      : [...current, column])
  }

  if (records.length === 0) return <EmptyState title="Bring in data to clean" description="Upload a CSV dataset to inspect missing values and review available cleaning operations." />
  if (!datasetId) return <EmptyState title="Save your dataset to continue" description="Upload this dataset to the platform before cleaning it." />

  return (
    <div className="cleaning-page">
      <PageHeading eyebrow="DATA QUALITY & PREPARATION" title="Cleaning studio"
        description="Review quality signals, choose explicit repair options, and inspect every saved dataset version." />

      <section className="cleaning-snapshot">
        <div className="cleaning-snapshot-heading">
          <div><p className="eyebrow">CURRENT WORKING DATA</p><h2>Before you clean</h2></div>
          <span>{records.length.toLocaleString()} rows · {headers.length.toLocaleString()} columns</span>
        </div>
        <div className="cleaning-snapshot-stats">
          <div><strong>{missingProfile.reduce((sum, item) => sum + item.missing, 0).toLocaleString()}</strong><span>Blank / null cells</span></div>
          <div><strong>{missingProfile.length.toLocaleString()}</strong><span>Columns with missing values</span></div>
          <div><strong>{duplicateRows.toLocaleString()}</strong><span>Exact duplicate rows</span></div>
          <div><strong>{numericHeaders.length.toLocaleString()}</strong><span>Numeric columns available</span></div>
        </div>
        {missingProfile.length > 0 ? (
          <div className="cleaning-missing-grid">
            {missingProfile.slice(0, 8).map(item => (
              <div className="cleaning-missing-item" key={item.column}>
                <div><strong>{item.column}</strong><span>{item.missing.toLocaleString()} · {item.percent.toFixed(1)}%</span></div>
                <span className="missing-track" aria-hidden="true"><span style={{ width: `${item.percent}%` }} /></span>
              </div>
            ))}
            {missingProfile.length > 8 && <span className="muted-copy">Showing 8 of {missingProfile.length} columns with missing values.</span>}
          </div>
        ) : <p className="cleaning-no-missing">No blank or null cells found in the current working data.</p>}
      </section>

      <section className="card cleaning-config-card">
        <div className="cleaning-section-heading">
          <div><p className="eyebrow">REPAIR OPTIONS</p><h2>Configure cleaning</h2></div>
          <span className="cleaning-estimate-note">Type-conversion suggestions require a Spring API route that is not currently exposed.</span>
        </div>
        <div className="cleaning-option-grid">
          <label className="cleaning-control">
            Missing-value strategy
            <select value={strategy} onChange={event => setStrategy(event.target.value)}>
              <option value="auto">Automatic — median / mode</option>
              <option value="knn">K-nearest neighbors (KNN)</option>
              <option value="multiple">NFCP-MI — multiple-imputation point fill</option>
            </select>
            <span className="cleaning-control-help">
              {strategy === 'multiple'
                ? 'Feature-aware imputation is used to produce one cleaned dataset. This is not a pooled inference result.'
                : strategy === 'knn'
                  ? 'Numeric columns use KNN; non-numeric missing values use mode fill.'
                  : 'Numeric columns use median fill; text and categorical columns use mode fill.'}
            </span>
          </label>

          <label className="cleaning-control">
            Outlier handling
            <select value={outlierMethod} onChange={event => setOutlierMethod(event.target.value)}>
              <option value="iqr">IQR capping</option>
              <option value="isolation_forest">Isolation Forest</option>
              <option value="none">Do not handle outliers</option>
            </select>
            <span className="cleaning-control-help">
              {strategy === 'multiple' ? 'Outlier handling is not part of the NFCP-MI operation.' : 'Select numeric columns to include in this operation.'}
            </span>
          </label>
        </div>

        {strategy !== 'multiple' && (
          <label className="cleaning-checkbox-option">
            <input type="checkbox" checked={removeDuplicates} onChange={event => setRemoveDuplicates(event.target.checked)} />
            <span><strong>Remove exact duplicate rows</strong><small>{duplicateRows.toLocaleString()} exact duplicates found in the current data.</small></span>
          </label>
        )}

        {strategy !== 'multiple' && outlierMethod !== 'none' && (
          <fieldset className="outlier-column-select">
            <legend>Numeric columns for outlier handling</legend>
            {numericHeaders.length === 0
              ? <p className="muted-copy">No numeric columns are available for outlier handling.</p>
              : <div className="outlier-column-list">
                {numericHeaders.map(column => (
                  <label key={column}>
                    <input type="checkbox" checked={selectedOutlierColumns.includes(column)}
                      onChange={() => toggleOutlierColumn(column)} />
                    <span>{column}</span>
                  </label>
                ))}
              </div>}
          </fieldset>
        )}

        {strategy === 'multiple' && (
          <div className="imputation-options">
            <p className="muted-copy">
              The service reads the selected stored dataset version; browser-held rows are not sent. Sentinel and identifier choices apply to this run only.
            </p>
            <label className="cleaning-control">
              Sentinel values (one per line)
              <textarea value={sentinelText} onChange={event => setSentinelText(event.target.value)}
                rows={3} maxLength={6449} placeholder={'NA\nN/A\n-999'} />
              <span className="cleaning-control-help">Leave blank unless these exact values should be treated as missing.</span>
            </label>

            <fieldset className="outlier-column-select">
              <legend>Identifier columns — confirm before excluding</legend>
              {identifierSuggestions.length === 0
                ? <p className="muted-copy">No identifier-like columns suggested. No columns will be excluded unless you select them below.</p>
                : <div className="outlier-column-list">
                  {identifierSuggestions.map(column => (
                    <label key={column}>
                      <input type="checkbox" checked={selectedIdentifiers.includes(column)}
                        onChange={() => setSelectedIdentifiers(current => current.includes(column)
                          ? current.filter(item => item !== column)
                          : [...current, column])} />
                      <span>{column} <small>(suggested; not excluded unless checked)</small></span>
                    </label>
                  ))}
                </div>}
              <label className="cleaning-control">
                Add any other identifier columns
                <select multiple value={selectedIdentifiers} onChange={event => {
                  setSelectedIdentifiers(Array.from(event.target.selectedOptions, option => option.value))
                }}>
                  {headers.map(column => <option key={column} value={column}>{column}</option>)}
                </select>
                <span className="cleaning-control-help">Use Ctrl/Cmd-click to select multiple columns.</span>
              </label>
            </fieldset>

            <details className="outlier-column-select">
              <summary>Optional numeric domain constraints</summary>
              <div className="outlier-column-list">
                {numericHeaders.map(column => {
                  const input = domainInputs[column] || { minValue: '', maxValue: '', integer: false }
                  return (
                    <fieldset key={column} className="imputation-domain-row">
                      <legend>{column}</legend>
                      <label>Minimum
                        <input type="number" value={input.minValue}
                          onChange={event => setDomainInputs(current => ({
                            ...current,
                            [column]: { ...input, minValue: event.target.value },
                          }))} />
                      </label>
                      <label>Maximum
                        <input type="number" value={input.maxValue}
                          onChange={event => setDomainInputs(current => ({
                            ...current,
                            [column]: { ...input, maxValue: event.target.value },
                          }))} />
                      </label>
                      <label>
                        <input type="checkbox" checked={input.integer}
                          onChange={event => setDomainInputs(current => ({
                            ...current,
                            [column]: { ...input, integer: event.target.checked },
                          }))} />
                        Integer values only
                      </label>
                    </fieldset>
                  )
                })}
              </div>
            </details>

            <label className="cleaning-checkbox-option">
              <input type="checkbox" checked={includePreview} onChange={event => setIncludePreview(event.target.checked)} />
              <span><strong>Include an opt-in bounded preview</strong><small>Off by default; the public response never returns the full imputed dataset.</small></span>
            </label>
          </div>
        )}

        <div className="cleaning-action-row">
          <button type="button" onClick={runCleaning}
            disabled={loading || restoring !== null || noOutlierColumnsSelected || (Boolean(currentRunKey) && strategy !== 'multiple')}
            data-loading={loading}>
            {loading ? (strategy === 'multiple' ? 'Running NFCP-MI…' : 'Cleaning dataset…')
              : currentRunKey ? 'Retry the same NFCP-MI run'
                : strategy === 'multiple' ? 'Run NFCP-MI and save version' : 'Run cleaning and save version'}
          </button>
          <span>Creates an auditable version; the original dataset is unchanged until a version is restored.</span>
        </div>
        {noOutlierColumnsSelected && <p className="alert alert-info" role="status">Select at least one numeric column or choose “Do not handle outliers.”</p>}
        {currentRunKey && !loading && !pendingRunId && (
          <p className="alert alert-info" role="status">
            The previous run’s outcome is uncertain. Retrying uses the same idempotency key and original settings to avoid creating a duplicate run.
          </p>
        )}
        {error && <p className="alert alert-error" role="alert">{error}</p>}
      </section>

      {lastVersion !== null && !summary && (
        <p className="alert alert-success cleaning-version-notice" role="status">
          Version {lastVersion} has been restored as the dataset’s stored contents.
        </p>
      )}

      {summary && <CleaningSummary summary={summary} strategy={strategy} status={imputationResult?.status} />}

      {imputationResult && (
        <section className="card cleaning-log-card" aria-label="Imputation provenance">
          <div className="cleaning-section-heading">
            <div><p className="eyebrow">RUN PROVENANCE</p><h2>Reproducibility details</h2></div>
            <span>{imputationResult.status === 'no_changes' ? 'No output version created' : `Version ${imputationResult.output?.versionNumber ?? 'pending'}`}</span>
          </div>
          <dl className="imputation-provenance">
            <dt>Run ID</dt><dd>{imputationResult.runId}</dd>
            <dt>Method / configuration</dt><dd>{imputationResult.method} · {imputationResult.configurationVersion}</dd>
            <dt>Seed / draws</dt><dd>{imputationResult.seed} / {imputationResult.drawCount}</dd>
            <dt>Source version</dt><dd>{imputationResult.source?.versionNumber ?? 'Original dataset'}</dd>
            <dt>Source artifact SHA-256</dt><dd>{imputationResult.source?.sourceArtifactSha256 || 'Unavailable'}</dd>
            {imputationResult.source?.originalUploadedFileSha256 && <>
              <dt>Original upload SHA-256</dt><dd>{imputationResult.source.originalUploadedFileSha256}</dd>
            </>}
            {imputationResult.output?.outputFileSha256 && <>
              <dt>Output artifact SHA-256</dt><dd>{imputationResult.output.outputFileSha256}</dd>
            </>}
          </dl>
          {Object.keys(imputationResult.resolvedMethods || {}).length > 0 && (
            <details className="outlier-column-select">
              <summary>Resolved method by column</summary>
              <dl className="imputation-provenance">
                {Object.entries(imputationResult.resolvedMethods).map(([column, method]) => (
                  <React.Fragment key={column}><dt>{column}</dt><dd>{method}</dd></React.Fragment>
                ))}
              </dl>
            </details>
          )}
        </section>
      )}

      {summary && cleanedPreview && (
        <section className="card cleaning-preview-card">
          <div className="cleaning-section-heading">
            <div><p className="eyebrow">SAVED VERSION PREVIEW</p><h2>Review before activation</h2></div>
            <span>{cleanedPreview.length.toLocaleString()} preview rows · {previewColumns.length.toLocaleString()} preview columns</span>
          </div>
          <p className="muted-copy">
            This preview is saved in version history but does not replace the current dataset until you activate it.
            Other analysis pages continue to use the current saved dataset in the meantime.
            {imputationResult && ' The preview is bounded and was included only because you opted in.'}
          </p>
          <div className="table-wrap">
            <table>
              <thead><tr>{previewColumns.map(header => <th key={header}>{header}</th>)}</tr></thead>
              <tbody>
                {cleanedPreview.slice(0, 5).map((record, rowIndex) => (
                  <tr key={rowIndex}>
                    {previewColumns.map(header => <td key={header}>{record[header] == null ? '—' : String(record[header])}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {lastVersion !== null && activeVersion !== lastVersion && (
            <button type="button" onClick={() => void restoreVersion(lastVersion, true)}
              disabled={restoring !== null || loading} data-loading={restoring === lastVersion}>
              {restoring === lastVersion ? 'Activating version…' : `Activate version ${lastVersion}`}
            </button>
          )}
          {lastVersion !== null && activeVersion === lastVersion && (
            <p className="alert alert-success" role="status">Version {lastVersion} is now the active saved dataset.</p>
          )}
        </section>
      )}

      {warnings.length > 0 && (
        <section className="alert alert-warning cleaning-warnings" role="status">
          <strong>Cleaning notes</strong>
          <ul>{warnings.map((warning, index) => <li key={`${index}-${warning}`}>{warning}</li>)}</ul>
        </section>
      )}

      {summary && repairLog.length === 0 && (
        <section className="card cleaning-log-card">
          <p className="cleaning-no-missing">
            {imputationResult
              ? 'Cell-level imputation details are not returned; the run summary and provenance are available above.'
              : 'No cell-level repairs or outlier changes were recorded for this run.'}
          </p>
        </section>
      )}
      {repairLog.length > 0 && (
        <section className="card cleaning-log-card">
          <div className="cleaning-section-heading">
            <div><p className="eyebrow">AUDIT TRAIL</p><h2>Repair log</h2></div>
            <span>{repairLog.length}{repairTruncated ? '+' : ''} recorded changes</span>
          </div>
          {strategy === 'multiple' && <p className="muted-copy">For NFCP-MI cleaning, the logged draw spread describes variation among point-fill draws; it is not calibrated uncertainty for prediction or inference.</p>}
          <div className="table-wrap">
            <table>
              <thead><tr><th>Row</th><th>Column</th><th>Operation</th><th>Original</th><th>New value</th><th>Draw spread</th></tr></thead>
              <tbody>
                {(showAllRepairs ? repairLog : repairLog.slice(0, 20)).map((entry, index) => (
                  <tr key={`${entry.row_index ?? 'row'}-${entry.column ?? index}-${index}`}>
                    <td>{entry.row_index == null ? '—' : Number(entry.row_index) + 1}</td>
                    <td>{entry.column ?? ((entry.columns_affected || []).join(', ') || '—')}</td>
                    <td>{entry.strategy_used === 'multiple_imputation'
                      ? 'NFCP-MI point fill'
                      : entry.strategy_used ?? entry.reason ?? 'Repair'}</td>
                    <td>{entry.original_value == null ? 'Missing / —' : String(entry.original_value)}</td>
                    <td>{entry.imputed_value ?? entry.capped_value ?? '—'}</td>
                    <td>{entry.imputation_uncertainty == null ? '—' : `± ${formatValue(entry.imputation_uncertainty)}`}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {(repairLog.length > 20 || repairTruncated) && (
            <button type="button" className="cleaning-show-more" onClick={() => setShowAllRepairs(value => !value)}>
              {showAllRepairs ? 'Show first 20' : `Show all ${repairLog.length} returned changes`}
            </button>
          )}
        </section>
      )}

      <section className="card cleaning-history-card">
        <div className="cleaning-section-heading">
          <div><p className="eyebrow">RECOVERY & AUDIT</p><h2>Version history</h2></div>
          <span>{versions.length} saved {versions.length === 1 ? 'version' : 'versions'}</span>
        </div>
        {versionsLoading && <p className="loading-inline" role="status">Loading versions…</p>}
        {versionsError && <p className="alert alert-error" role="alert">Unable to load version history: {versionsError}</p>}
        {!versionsLoading && !versionsError && versions.length === 0 && <p className="profile-empty">No saved cleaning versions yet. Running a cleaning operation creates a restorable version.</p>}
        {versions.length > 0 && (
          <div className="cleaning-version-list">
            {versions.map(version => (
              <div key={version.versionNumber} className="cleaning-version-row">
                <span className="version-number">V{version.versionNumber}</span>
                <div className="cleaning-version-copy">
                  <strong>{version.operation}</strong>
                  <span>{version.createdAt ? new Date(version.createdAt).toLocaleString() : 'Saved version'}</span>
                </div>
                {activeVersion === version.versionNumber && <span className="cleaning-active-version">Active</span>}
                <button type="button" onClick={() => void restoreVersion(version.versionNumber)}
                  disabled={restoring !== null || loading} data-loading={restoring === version.versionNumber}>
                  {restoring === version.versionNumber ? 'Restoring…' : activeVersion === version.versionNumber ? 'Restore again' : 'Activate'}
                </button>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}

function formatValue(value) {
  const number = Number(value)
  return Number.isFinite(number) ? number.toLocaleString(undefined, { maximumFractionDigits: 4 }) : String(value)
}
