import React, { useEffect, useMemo, useState } from 'react'
import { useDataset } from '../api/DatasetContext.jsx'
import { datasetApi, getApiErrorMessage } from '../api/client.js'
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts'
import EmptyState from '../components/EmptyState.jsx'
import PageHeading from '../components/PageHeading.jsx'
import { getDefaultForecastColumns } from '../utils/forecastDefaults.js'

const forecastModels = [
  ['auto', 'Auto · rolling-origin backtest'],
  ['naive', 'Naive · last value'],
  ['seasonal_naive', 'Seasonal naive'],
  ['holt', "Holt's linear trend"],
  ['arima', 'ARIMA'],
  ['sarima', 'SARIMA'],
  ['ensemble', 'Equal-weight ensemble'],
]

export default function Forecasting() {
  const { records, headers, datasetId, activeVersion } = useDataset()
  const { dateColumn, valueColumn, numericHeaders, validDateColumns } = useMemo(
    () => getDefaultForecastColumns(headers, records),
    [headers, records],
  )
  const [dateCol, setDateCol] = useState(dateColumn)
  const [valueCol, setValueCol] = useState(valueColumn)
  const [periods, setPeriods] = useState(14)
  const [model, setModel] = useState('auto')
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const nextDate = validDateColumns[0] || dateColumn || ''
    const nextValue = numericHeaders.find(header => header !== nextDate) || numericHeaders[0] || ''
    setDateCol(nextDate)
    setValueCol(nextValue)
    setResult(null)
    setError('')
  }, [datasetId, dateColumn, numericHeaders, validDateColumns])

  if (records.length === 0) return <EmptyState title="Forecast with your data" description="Upload a dataset with a time column and a numeric measure to get started." />
  if (!datasetId) return <EmptyState title="Save your dataset to continue" description="Upload this dataset to the platform before forecasting." />

  const run = async () => {
    setLoading(true)
    setError('')
    setResult(null)
    try {
      const response = await datasetApi.forecast(datasetId, {
        date_column: dateCol,
        value_column: valueCol,
        periods,
        model,
      })
      if (response?.error) throw new Error(response.error)
      if (!Array.isArray(response?.forecast) || response.forecast.length === 0) {
        throw new Error('The forecasting service returned no forecast values.')
      }
      setResult(response)
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Unable to generate a forecast.'))
    } finally {
      setLoading(false)
    }
  }

  const canForecast = validDateColumns.length > 0
    && numericHeaders.length > 0
    && dateCol
    && valueCol
    && Number.isInteger(periods)
    && periods >= 1
    && periods <= 365

  return (
    <div className="analysis-page">
      <PageHeading eyebrow="LOOK AHEAD" title="Forecasting"
        description="Build a forecast with supported time-series models and inspect the backtest evidence when available." />

      <p className="alert alert-info forecast-source-note" role="status">
        Forecasting reads the selected dataset from the Spring API, not browser-side records.
        {activeVersion !== null ? ` Active saved version: ${activeVersion}.` : ' It uses the current saved dataset.'}
        {' '}Forecast history retrieval is not exposed yet.
      </p>

      {validDateColumns.length === 0 || numericHeaders.length === 0 ? (
        <EmptyState title="A time series is needed"
          description="This dataset must contain a date-like column and at least one numeric measure to build a forecast." />
      ) : (
        <>
          <section className="card forecast-controls">
            <div className="forecast-controls-heading">
              <div><p className="eyebrow">FORECAST SETUP</p><h2>Choose a series and model</h2></div>
              <span>{records.length.toLocaleString()} loaded rows</span>
            </div>
            <div className="forecast-control-grid">
              <label>
                Date column
                <select value={dateCol} onChange={event => setDateCol(event.target.value)}>
                  {validDateColumns.map(header => <option key={header} value={header}>{header}</option>)}
                </select>
              </label>
              <label>
                Numeric measure
                <select value={valueCol} onChange={event => setValueCol(event.target.value)}>
                  {numericHeaders.map(header => <option key={header} value={header}>{header}</option>)}
                </select>
              </label>
              <label>
                Forecast periods
                <input type="number" value={periods} min={1} max={365}
                  onChange={event => setPeriods(Number(event.target.value))} />
                <small>Choose between 1 and 365 steps.</small>
              </label>
              <label>
                Model
                <select value={model} onChange={event => setModel(event.target.value)}>
                  {forecastModels.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                </select>
              </label>
            </div>
            <div className="forecast-submit-row">
              <button type="button" onClick={run} disabled={loading || !canForecast} data-loading={loading}>
                {loading ? 'Forecasting…' : 'Run forecast'}
              </button>
              <span>Model outputs and comparison metrics come from the forecasting API.</span>
            </div>
          </section>
          {error && <p className="alert alert-error" role="alert">{error}</p>}

          {result && (
            <section className="forecast-results" aria-live="polite">
              <div className="card forecast-result-heading">
                <div>
                  <p className="eyebrow">FORECAST COMPLETE</p>
                  <h2>{result.model_used} model</h2>
                  <p>{dateCol} → {valueCol} · {result.forecast.length} forecast steps</p>
                </div>
                <span className="feature-status">Saved by API</span>
              </div>

              <div className="card forecast-chart-card">
                <h3>Projected values</h3>
                <div className="forecast-chart">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={result.forecast}>
                      <CartesianGrid stroke="#e9edf5" strokeDasharray="4 4" />
                      <XAxis dataKey="period" label={{ value: 'Forecast step', position: 'insideBottom', offset: -3 }} />
                      <YAxis />
                      <Tooltip />
                      <Line type="monotone" dataKey="value" name={valueCol} stroke="#4361ee" strokeWidth={2.5} activeDot={{ r: 5 }} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
                <div className="table-wrap">
                  <table>
                    <thead><tr><th>Step</th><th>Forecast value</th></tr></thead>
                    <tbody>{result.forecast.map(row => (
                      <tr key={row.period}><td>{row.period}</td><td>{Number(row.value).toLocaleString()}</td></tr>
                    ))}</tbody>
                  </table>
                </div>
              </div>

              {result.selection_message && <p className="alert alert-info">{result.selection_message}</p>}
              {result.meta_features && (
                <div className="card">
                  <p className="eyebrow">MODEL SELECTION</p>
                  <h3>How the model was chosen</h3>
                  <p className="muted-copy">
                    {result.meta_features.length} points analyzed · seasonal period {result.seasonal_period} ·
                    seasonal strength {result.meta_features.seasonal_strength} · trend strength {result.meta_features.trend_strength}.
                    {' '}Backtested {result.candidates_evaluated?.length ?? 0} candidates over {result.backtest_splits_used ?? 0} rolling-origin splits.
                    {result.selection_metric
                      ? ` The lowest average ${result.selection_metric} selected the model.`
                      : ' No valid selection metric was available.'}
                  </p>
                </div>
              )}

              {result.model_comparison && (
                <div className="card">
                  <p className="eyebrow">VALIDATION</p>
                  <h3>Model comparison · rolling-origin backtest</h3>
                  <div className="table-wrap">
                    <table>
                      <thead><tr><th>Model</th><th>MAPE</th><th>RMSE</th><th>MASE</th></tr></thead>
                      <tbody>
                        {Object.entries(result.model_comparison).map(([name, score]) => (
                          <tr key={name}>
                            <td>{name}{name === result.model_used ? ' · selected' : ''}</td>
                            <td>{score.mape == null ? '—' : `${score.mape}%`}</td>
                            <td>{score.rmse == null ? '—' : score.rmse}</td>
                            <td>{score.mase == null ? '—' : score.mase}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </section>
          )}
        </>
      )}
    </div>
  )
}
