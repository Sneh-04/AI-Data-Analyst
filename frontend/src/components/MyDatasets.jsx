import React from 'react'
import { Link } from 'react-router-dom'
import { useDataset } from '../api/DatasetContext.jsx'
import api from '../api/client.js'
import { UI_PREVIEW_ENABLED } from '../api/uiPreview.js'

export default function MyDatasets({ refreshKey }) {
  const { setDatasetId, setFileName, setHeaders, setRecords } = useDataset()
  const [datasets, setDatasets] = React.useState([])
  const [selectedDatasetId, setSelectedDatasetId] = React.useState(null)
  const [loadingDatasetId, setLoadingDatasetId] = React.useState(null)
  const [deletingDatasetId, setDeletingDatasetId] = React.useState(null)
  const [loading, setLoading] = React.useState(true)
  const [error, setError] = React.useState('')

  const restoreDataset = React.useCallback(async (dataset) => {
    setLoadingDatasetId(dataset.datasetId)
    setError('')
    try {
      const response = await api.get(`/datasets/${dataset.datasetId}/records`)
      const records = response.data
      setDatasetId(dataset.datasetId)
      setFileName(dataset.fileName)
      setRecords(records)
      setHeaders(records.length > 0 ? Object.keys(records[0]) : [])
      setSelectedDatasetId(dataset.datasetId)
      if (!UI_PREVIEW_ENABLED) localStorage.setItem('selectedDatasetId', String(dataset.datasetId))
    } catch (requestError) {
      setError(requestError.response?.data?.message || 'Unable to load the selected dataset.')
    } finally {
      setLoadingDatasetId(null)
    }
  }, [setDatasetId, setFileName, setHeaders, setRecords])

  const deleteDataset = async (dataset) => {
    const confirmed = window.confirm(UI_PREVIEW_ENABLED
      ? `Remove "${dataset.fileName}" from this local demo preview? No account data will be changed.`
      : `Permanently delete "${dataset.fileName}" and its generated versions and reports? ` +
        'Copies in infrastructure backups may remain until those backups expire.')
    if (!confirmed) return

    setDeletingDatasetId(dataset.datasetId)
    setError('')
    try {
      await api.delete(`/datasets/${dataset.datasetId}`)
      setDatasets(current => current.filter(item => item.datasetId !== dataset.datasetId))
      if (selectedDatasetId === dataset.datasetId) {
        setDatasetId(null)
        setFileName(null)
        setHeaders([])
        setRecords([])
        setSelectedDatasetId(null)
        if (!UI_PREVIEW_ENABLED) localStorage.removeItem('selectedDatasetId')
      }
    } catch (requestError) {
      let deleteError = requestError.response?.data?.detail
        || requestError.response?.data?.message
        || 'Dataset deletion is incomplete. Retry the delete action to continue.'
      try {
        const response = await api.get('/datasets')
        setDatasets(response.data)
        const deletedDataset = response.data.find(item => item.datasetId === dataset.datasetId)
        if (deletedDataset?.deletionStatus === 'DELETING' && selectedDatasetId === dataset.datasetId) {
          setDatasetId(null)
          setFileName(null)
          setHeaders([])
          setRecords([])
          setSelectedDatasetId(null)
          if (!UI_PREVIEW_ENABLED) localStorage.removeItem('selectedDatasetId')
        }
      } catch (refreshError) {
        const refreshMessage = refreshError.response?.data?.detail
          || refreshError.response?.data?.message
          || 'the status refresh request failed'
        deleteError = `${deleteError} The deletion status could not be refreshed (${refreshMessage}); retry the delete action.`
      }
      setError(deleteError)
    } finally {
      setDeletingDatasetId(null)
    }
  }

  React.useEffect(() => {
    let active = true
    const loadDatasets = async () => {
      setLoading(true)
      setError('')
      try {
        const response = await api.get('/datasets')
        if (!active) return
        const savedDatasets = response.data
        setDatasets(savedDatasets)
        const availableDatasets = savedDatasets.filter(dataset => dataset.deletionStatus !== 'DELETING')
        if (availableDatasets.length === 0) {
          if (!UI_PREVIEW_ENABLED) localStorage.removeItem('selectedDatasetId')
          setDatasetId(null)
          setFileName(null)
          setHeaders([])
          setRecords([])
          setSelectedDatasetId(null)
          return
        }
        const previousId = UI_PREVIEW_ENABLED ? NaN : Number(localStorage.getItem('selectedDatasetId'))
        const selected = availableDatasets.find(dataset => dataset.datasetId === previousId) || availableDatasets[0]
        await restoreDataset(selected)
      } catch (requestError) {
        if (active) setError(requestError.response?.data?.message || 'Unable to load your saved datasets.')
      } finally {
        if (active) setLoading(false)
      }
    }
    void loadDatasets()
    return () => { active = false }
  }, [refreshKey, restoreDataset])

  return (
    <section className="card datasets-card" aria-labelledby="datasets-title">
      <div className="datasets-heading">
        <div>
          <p className="eyebrow">DATA LIBRARY</p>
          <h2 id="datasets-title">Your datasets</h2>
          {UI_PREVIEW_ENABLED && <p className="datasets-context">Local demo dataset · not persisted</p>}
        </div>
        <div className="datasets-heading-actions">
          {!loading && <span className="dataset-count">{datasets.length} {UI_PREVIEW_ENABLED
            ? datasets.length === 1 ? 'demo dataset' : 'demo datasets'
            : datasets.length === 1 ? 'dataset' : 'datasets'}</span>}
          {UI_PREVIEW_ENABLED
            ? <span className="datasets-upload-link is-preview-disabled" aria-disabled="true">Uploads disabled</span>
            : <Link className="datasets-upload-link" to="/upload">Upload CSV <span aria-hidden="true">+</span></Link>}
        </div>
      </div>
      {loading ? <p className="loading-inline" role="status">Loading your saved datasets…</p>
        : datasets.length === 0
          ? <div className="datasets-empty">
            <p>{UI_PREVIEW_ENABLED
              ? 'The demo dataset was removed from this local preview. Refresh to restore the sample.'
              : 'No saved datasets yet. Upload a CSV to create your first workspace dataset.'}</p>
            {!UI_PREVIEW_ENABLED && <Link to="/upload">Upload a dataset <span aria-hidden="true">→</span></Link>}
          </div>
          : <ul className="dataset-list">
          {datasets.map(dataset => (
            <li className={`dataset-list-item${selectedDatasetId === dataset.datasetId ? ' is-selected' : ''}`} key={dataset.datasetId}>
              {dataset.deletionStatus === 'DELETING'
                ? <div className="dataset-details">
                  <strong>{dataset.fileName}</strong>
                  <span>Deletion pending · retry to continue</span>
                </div>
                : <button type="button" onClick={() => restoreDataset(dataset)}
                  disabled={loadingDatasetId !== null || deletingDatasetId !== null}
                  aria-current={selectedDatasetId === dataset.datasetId ? 'true' : undefined}
                  className="dataset-select">
                  <span className="dataset-file-mark" aria-hidden="true">{fileFormat(dataset.fileName)}</span>
                  <span className="dataset-details">
                    <strong>{dataset.fileName}</strong>
                    {(Number.isFinite(dataset.rowCount) || Number.isFinite(dataset.columnCount)) && (
                      <span>
                        {Number.isFinite(dataset.rowCount) && <>{dataset.rowCount.toLocaleString()} rows</>}
                        {Number.isFinite(dataset.rowCount) && Number.isFinite(dataset.columnCount) && <span aria-hidden="true"> · </span>}
                        {Number.isFinite(dataset.columnCount) && <>{dataset.columnCount.toLocaleString()} columns</>}
                      </span>
                    )}
                  </span>
                  {selectedDatasetId === dataset.datasetId && <span className="dataset-active-badge">{UI_PREVIEW_ENABLED ? 'Demo' : 'Active'}</span>}
                  {loadingDatasetId === dataset.datasetId && <span className="dataset-loading-label">Loading…</span>}
                </button>}
              <button type="button" className="dataset-delete"
                onClick={() => deleteDataset(dataset)}
                disabled={loadingDatasetId !== null || deletingDatasetId !== null}
                aria-label={`${UI_PREVIEW_ENABLED ? 'Remove' : 'Delete'} ${dataset.fileName}${UI_PREVIEW_ENABLED ? ' from local demo preview' : ''}`}>
                {deletingDatasetId === dataset.datasetId
                  ? UI_PREVIEW_ENABLED ? 'Removing...' : 'Deleting...'
                  : dataset.deletionStatus === 'DELETING' ? 'Retry deletion' : UI_PREVIEW_ENABLED ? 'Remove demo' : 'Delete'}
              </button>
            </li>
          ))}
        </ul>}
      {error && <p className="alert alert-error" role="alert">{error}</p>}
    </section>
  )
}

function fileFormat(fileName) {
  const extension = String(fileName || '').split('.').pop().toLowerCase()
  return extension === 'xlsx' || extension === 'xls' ? extension.toUpperCase() : 'CSV'
}
