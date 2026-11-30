import React from 'react'
import { useNavigate } from 'react-router-dom'
import { useDataset } from '../api/DatasetContext.jsx'
import api, { getApiErrorMessage } from '../api/client.js'
import PageHeading from '../components/PageHeading.jsx'
import MyDatasets from '../components/MyDatasets.jsx'
import { UI_PREVIEW_ENABLED } from '../api/uiPreview.js'

export default function Upload() {
  const {
    fileName, headers, records, loadFile, datasetId, setDatasetId, setHeaders, setRecords, setFileName,
  } = useDataset()
  const [selectedFile, setSelectedFile] = React.useState(null)
  const [selectedIsExcel, setSelectedIsExcel] = React.useState(false)
  const [uploading, setUploading] = React.useState(false)
  const [uploadError, setUploadError] = React.useState('')
  const [datasetsRefreshKey, setDatasetsRefreshKey] = React.useState(0)
  const navigate = useNavigate()

  const handleFileChange = async (event) => {
    const file = event.target.files[0]
    if (!file) return
    if (!UI_PREVIEW_ENABLED) {
      setDatasetId(null)
      localStorage.removeItem('selectedDatasetId')
    }
    setSelectedFile(file)
    setSelectedIsExcel(/\.(xlsx|xls)$/i.test(file.name))
    setUploadError('')
    if (/\.(xlsx|xls)$/i.test(file.name)) {
      setFileName(file.name)
      setHeaders([])
      setRecords([])
      return
    }
    try {
      await loadFile(file)
    } catch (error) {
      setSelectedFile(null)
      setUploadError(error.message)
    }
  }

  const uploadFile = async () => {
    if (!selectedFile) return
    if (UI_PREVIEW_ENABLED) {
      setUploadError('Uploads are disabled in UI preview mode. Select the demo dataset from the data library instead.')
      return
    }
    setUploading(true)
    setUploadError('')
    const formData = new FormData()
    formData.append('file', selectedFile)
    try {
      const response = await api.post('/datasets/upload', formData)
      const uploadedDatasetId = response.data.datasetId
      setDatasetId(uploadedDatasetId)
      setFileName(response.data.fileName)
      if (!UI_PREVIEW_ENABLED) localStorage.setItem('selectedDatasetId', String(uploadedDatasetId))
      const recordsResponse = await api.get(`/datasets/${uploadedDatasetId}/records`)
      const persistedRecords = recordsResponse.data
      setRecords(persistedRecords)
      setHeaders(persistedRecords.length > 0 ? Object.keys(persistedRecords[0]) : [])
      setDatasetsRefreshKey(key => key + 1)
    } catch (error) {
      if (error.response?.status === 413) {
        setUploadError(error.response?.data?.message || 'The selected file exceeds the configured upload or dataset size limit.')
      } else {
        setUploadError(getApiErrorMessage(error, 'Unable to upload the dataset.'))
      }
    } finally {
      setUploading(false)
    }
  }

  return (
    <div className="upload-page">
      <PageHeading eyebrow="GET STARTED" title="Upload dataset"
        description="Bring in a CSV and start exploring its quality, patterns, and forecasts." />
      <MyDatasets refreshKey={datasetsRefreshKey} />
      <div className="card upload-card">
        <div className={`upload-dropzone${UI_PREVIEW_ENABLED ? ' is-preview-disabled' : ''}`}>
          <span className="upload-drop-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
              <path d="M12 16V4m0 0L7 9m5-5 5 5" /><path d="M5 14v5h14v-5" />
            </svg>
          </span>
          <div className="upload-file-content">
            <label className="upload-file-label" htmlFor="dataset-file">
              {UI_PREVIEW_ENABLED ? 'Uploads unavailable in demo preview' : 'Choose a CSV or Excel file to begin'}
            </label>
            <p>{UI_PREVIEW_ENABLED
              ? 'The sample dataset is local to this preview and is not persisted.'
              : 'CSV files are previewed locally. Excel workbooks are parsed by the authenticated backend after upload.'}</p>
            <input id="dataset-file" type="file" accept=".csv,.xls,.xlsx" onChange={handleFileChange}
              disabled={UI_PREVIEW_ENABLED} aria-describedby={UI_PREVIEW_ENABLED ? 'upload-preview-help' : undefined} />
            {!UI_PREVIEW_ENABLED && <small className="upload-format-note">Supported formats: CSV, XLS, XLSX. Excel uses the first worksheet.</small>}
          </div>
        </div>
        {UI_PREVIEW_ENABLED && (
          <p className="alert alert-info upload-preview-help" id="upload-preview-help" role="status">
            Uploading requires the authenticated backend. Choose the local demo dataset from the data library to explore the preview; no account data is changed.
          </p>
        )}
        {selectedFile && selectedIsExcel && (
          <p className="upload-meta" style={{ marginTop: 16 }}>
            Selected <strong>{selectedFile.name}</strong> — the first worksheet will be validated and previewed after upload.
          </p>
        )}
        {fileName && selectedFile && !selectedIsExcel && (
          <p className="upload-meta" style={{ marginTop: 16 }}>
            Loaded <strong>{fileName}</strong> — {records.length} rows, {headers.length} columns.
          </p>
        )}
        {selectedFile && (
          <button style={{ marginTop: 16 }} onClick={uploadFile} disabled={uploading} data-loading={uploading}>
            {uploading ? 'Uploading...' : datasetId ? 'Upload again' : 'Upload to platform'}
          </button>
        )}
        {datasetId && (
          <p className="upload-persisted">
            {UI_PREVIEW_ENABLED ? '✓ Demo dataset loaded (not persisted)' : `✓ Persisted dataset #${datasetId}`}
          </p>
        )}
        {uploadError && <p className="alert alert-error" role="alert">{uploadError}</p>}
        {datasetId && (
          <button style={{ marginTop: 12 }} onClick={() => navigate('/overview')} disabled={!datasetId}>
            Continue to Overview →
          </button>
        )}
        {records.length > 0 && !datasetId && <p className="alert alert-info" style={{ marginTop: 12 }}>
          Upload this dataset to the platform before starting analysis.
        </p>}
      </div>
      <div className="card upload-note">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <circle cx="12" cy="12" r="9" /><path d="M12 11v5m0-8h.01" />
        </svg>
        <p>
          {UI_PREVIEW_ENABLED
            ? 'Preview mode uses a local sample dataset only. It is not stored in an account or persisted between sessions; real uploads require the authenticated backend.'
            : 'CSV data is previewed locally, then persisted through the authenticated Spring Boot API. Analysis pages are enabled after the upload has been stored.'}
        </p>
      </div>
    </div>
  )
}
