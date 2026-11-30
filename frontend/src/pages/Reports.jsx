import React, { useEffect, useState } from 'react'
import { useDataset } from '../api/DatasetContext.jsx'
import api, { getApiErrorMessage } from '../api/client.js'
import EmptyState from '../components/EmptyState.jsx'
import PageHeading from '../components/PageHeading.jsx'
import { UI_PREVIEW_ENABLED } from '../api/uiPreview.js'

async function reportErrorMessage(error) {
  const responseData = error.response?.data
  if (responseData instanceof Blob) {
    const text = (await responseData.text()).trim()
    if (text) {
      try {
        const payload = JSON.parse(text)
        return payload.detail || payload.message || payload.error || text
      } catch {
        return text
      }
    }
  }
  return getApiErrorMessage(error, 'Unable to generate the report.')
}

export default function Reports() {
  const { records, datasetId, fileName, activeVersion } = useDataset()
  const [format, setFormat] = useState('PDF')
  const [download, setDownload] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => () => {
    if (download?.url) URL.revokeObjectURL(download.url)
  }, [download])

  useEffect(() => {
    setDownload(null)
    setError('')
  }, [datasetId])

  const generateReport = async () => {
    if (!datasetId || loading) return
    if (UI_PREVIEW_ENABLED) {
      setError('Report downloads are disabled in UI preview. No PDF/XLSX was generated or sent to a service.')
      return
    }
    setLoading(true)
    setError('')
    try {
      const response = await api.post(`/datasets/${datasetId}/reports`, { format }, { responseType: 'blob' })
      if (!response.data?.size) throw new Error('The report service returned an empty file.')
      const extension = format === 'PDF' ? 'pdf' : 'xlsx'
      const baseName = (fileName || `dataset-${datasetId}`)
        .replace(/\.csv$/i, '')
        .replace(/[^a-zA-Z0-9._-]+/g, '-')
      setDownload({
        url: URL.createObjectURL(response.data),
        name: `${baseName}-report.${extension}`,
        size: response.data.size,
      })
    } catch (requestError) {
      setError(await reportErrorMessage(requestError))
    } finally {
      setLoading(false)
    }
  }

  if (records.length === 0) return <EmptyState title="Create a report from your data" description="Upload a dataset to generate a downloadable PDF or Excel report." />
  if (!datasetId) return <EmptyState title="Save your dataset to continue" description="Upload this dataset to the platform before generating a report." />

  return (
    <div className="analysis-page">
      <PageHeading eyebrow="SHARE YOUR WORK" title="Reports & exports"
        description="Generate a shareable PDF or Excel report from the saved dataset." />

      <p className="alert alert-info report-source-note" role="status">
        Reports are generated from the dataset stored by the Spring API.
        {activeVersion !== null ? ` Active saved version: ${activeVersion}.` : ' The current saved dataset will be used.'}
        {' '}The API does not expose a report archive or history list yet.
      </p>

      <section className="card report-builder">
        <div className="report-builder-heading">
          <span className="report-file-icon" aria-hidden="true">↗</span>
          <div><p className="eyebrow">REPORT BUILDER</p><h2>Export this dataset</h2></div>
        </div>
        <label htmlFor="report-format">File format</label>
        <select id="report-format" value={format} onChange={event => setFormat(event.target.value)} disabled={loading}>
          <option value="PDF">PDF document</option>
          <option value="XLSX">Excel workbook (.xlsx)</option>
        </select>
        <button type="button" onClick={generateReport} disabled={loading} data-loading={loading}>
          {loading ? 'Generating report…' : 'Generate report'}
        </button>
        {error && <p className="alert alert-error" role="alert">{error}</p>}
      </section>

      {download && (
        <section className="card report-download" aria-live="polite">
          <span className="report-file-icon" aria-hidden="true">✓</span>
          <div>
            <p className="eyebrow">READY TO DOWNLOAD</p>
            <strong>{download.name}</strong>
            <small>{download.size.toLocaleString()} bytes · generated just now</small>
          </div>
          <a className="button-link" href={download.url} download={download.name}>Download {format}</a>
        </section>
      )}
    </div>
  )
}
