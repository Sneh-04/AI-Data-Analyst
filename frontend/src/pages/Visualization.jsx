import React, { useEffect, useMemo, useState } from 'react'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { useDataset } from '../api/DatasetContext.jsx'
import EmptyState from '../components/EmptyState.jsx'
import PageHeading from '../components/PageHeading.jsx'
import { buildEdaChartData, getEdaColumns } from '../utils/eda.js'

const CHART_COLORS = ['#4968dc', '#38a58e', '#9774d8', '#e1a34b', '#d87979', '#4b9bc2', '#7a8aa8']
const TOOLTIP_STYLE = { background: '#fff', border: '1px solid #e8ecf5', borderRadius: 10, boxShadow: '0 8px 24px rgba(32, 48, 82, .12)' }

function ChartControls({ chartType, setChartType, xCol, setXCol, yCol, setYCol, aggregation, setAggregation, columns }) {
  const isHistogram = chartType === 'histogram'
  const isScatter = chartType === 'scatter'
  const hasNumericY = columns.numeric.length > 0
  const aggregationOptions = [
    ...(!['pie'].includes(chartType) ? [['rows', 'Each row']] : []),
    ['count', 'Count rows'],
    ...(hasNumericY ? [['sum', 'Sum'], ['average', 'Average']] : []),
  ]

  return (
    <section className="card eda-controls-card" aria-label="Chart controls">
      <div className="eda-control-grid">
        <label>
          Chart type
          <select value={chartType} onChange={event => {
            const nextType = event.target.value
            setChartType(nextType)
            if (nextType === 'pie' && aggregation === 'rows') setAggregation('count')
            if (nextType !== 'pie' && aggregation === 'count') setAggregation('rows')
          }}>
            <option value="bar">Bar</option>
            <option value="line">Line</option>
            <option value="area">Area</option>
            <option value="scatter" disabled={!hasNumericY || columns.numeric.length < 2}>Scatter</option>
            <option value="pie">Pie</option>
            <option value="histogram" disabled={columns.numeric.length === 0}>Histogram</option>
          </select>
        </label>

        <label>
          {isHistogram ? 'Numeric column' : 'X axis / category'}
          <select value={xCol} onChange={event => setXCol(event.target.value)}>
            {(isHistogram || isScatter ? columns.numeric : columns.all).map(column =>
              <option key={column} value={column}>{column}</option>)}
          </select>
        </label>

        {!isHistogram && (
          <label>
            {isScatter ? 'Y axis' : 'Numeric value'}
            <select value={yCol} onChange={event => setYCol(event.target.value)} disabled={!hasNumericY}>
              {columns.numeric.map(column => <option key={column} value={column}>{column}</option>)}
              {!hasNumericY && <option value="">No numeric columns available</option>}
            </select>
          </label>
        )}

        {!isHistogram && !isScatter && (
          <label>
            Aggregation
            <select value={aggregation} onChange={event => setAggregation(event.target.value)}>
              {aggregationOptions.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
        )}
      </div>
      {chartType === 'histogram' && <p className="eda-control-note">Values are grouped into 20 equal-width bins; missing and non-numeric values are excluded.</p>}
      {chartType === 'scatter' && <p className="eda-control-note">Each plotted point is a row with numeric values in both selected columns.</p>}
      {!isHistogram && !isScatter && aggregation === 'rows' && <p className="eda-control-note">Showing individual rows. Switch to an aggregation to compare categories.</p>}
      {chartType === 'pie' && <p className="eda-control-note">Pie charts use grouped categories and are limited to the top 20 groups by the selected value.</p>}
    </section>
  )
}

function ChartView({ chartType, data, xCol, yCol, aggregation }) {
  if (chartType === 'scatter') {
    return (
      <ScatterChart margin={{ top: 12, right: 20, bottom: 8, left: 3 }}>
        <CartesianGrid stroke="#e9edf5" strokeDasharray="4 4" />
        <XAxis type="number" dataKey="x" name={xCol} stroke="#8995aa" tickLine={false} axisLine={false} />
        <YAxis type="number" dataKey="y" name={yCol} stroke="#8995aa" tickLine={false} axisLine={false} />
        <Tooltip cursor={{ strokeDasharray: '3 3' }} formatter={(value, name) => [Number(value).toLocaleString(), name === 'x' ? xCol : yCol]} contentStyle={TOOLTIP_STYLE} />
        <Scatter data={data} fill="#4968dc" fillOpacity={0.72} />
      </ScatterChart>
    )
  }

  if (chartType === 'pie') {
    return (
      <PieChart>
        <Tooltip formatter={(value, name) => [Number(value).toLocaleString(), name]} contentStyle={TOOLTIP_STYLE} />
        <Pie data={data} dataKey="value" nameKey="label" cx="50%" cy="48%" outerRadius="72%" paddingAngle={2}>
          {data.map((entry, index) => <Cell key={`${entry.label}-${index}`} fill={CHART_COLORS[index % CHART_COLORS.length]} />)}
        </Pie>
      </PieChart>
    )
  }

  const commonAxes = (
    <>
      <CartesianGrid stroke="#e9edf5" strokeDasharray="4 4" />
      <XAxis dataKey="label" stroke="#8995aa" hide={data.length > 24} tickLine={false} axisLine={false} />
      <YAxis stroke="#8995aa" tickLine={false} axisLine={false} />
      <Tooltip
        labelFormatter={label => `${xCol}: ${label}`}
        formatter={value => [Number(value).toLocaleString(undefined, { maximumFractionDigits: 3 }), aggregation === 'count' ? 'Rows' : yCol]}
        contentStyle={TOOLTIP_STYLE}
      />
    </>
  )

  if (chartType === 'line') {
    return <LineChart data={data}>{commonAxes}<Line type="monotone" dataKey="value" name={yCol || 'Rows'} stroke="#4968dc" strokeWidth={2.5} dot={data.length <= 40} activeDot={{ r: 5 }} isAnimationActive={false} /></LineChart>
  }
  if (chartType === 'area') {
    return <AreaChart data={data}>{commonAxes}<Area type="monotone" dataKey="value" name={yCol || 'Rows'} stroke="#4968dc" fill="#dfe6ff" strokeWidth={2} isAnimationActive={false} /></AreaChart>
  }
  return <BarChart data={data}>{commonAxes}<Bar dataKey="value" name={aggregation === 'count' ? 'Rows' : yCol || 'Rows'} fill="#6c69d8" radius={[5, 5, 0, 0]} isAnimationActive={false} /></BarChart>
}

export default function Visualization() {
  const { records, headers } = useDataset()
  const columns = useMemo(() => getEdaColumns(headers, records), [headers, records])
  const [chartType, setChartType] = useState('bar')
  const [xCol, setXCol] = useState('')
  const [yCol, setYCol] = useState('')
  const [aggregation, setAggregation] = useState('rows')

  useEffect(() => {
    const defaultX = columns.categorical[0] || columns.date[0] || columns.numeric[0] || columns.all[0] || ''
    if (!columns.all.includes(xCol)
      || (['histogram', 'scatter'].includes(chartType) && !columns.numeric.includes(xCol))) {
      setXCol(['histogram', 'scatter'].includes(chartType) ? columns.numeric[0] || '' : defaultX)
    }
    if (!columns.numeric.includes(yCol) || (chartType === 'scatter' && yCol === xCol)) {
      setYCol(columns.numeric.find(column => column !== xCol) || columns.numeric[0] || '')
    }
  }, [columns, chartType, xCol, yCol])

  const result = useMemo(() => {
    if (!xCol || (chartType !== 'histogram' && chartType !== 'pie' && !yCol)) {
      return { data: [], sourceCount: 0, omitted: 0, groupCount: null }
    }
    const selectedAggregation = chartType === 'pie' && aggregation === 'rows' ? 'count' : aggregation
    return buildEdaChartData({
      records,
      xColumn: xCol,
      yColumn: yCol,
      chartType,
      aggregation: selectedAggregation,
    })
  }, [records, xCol, yCol, chartType, aggregation])

  if (records.length === 0) return <EmptyState title="Visualize your data" description="Upload a dataset to explore distributions and relationships in its actual values." />

  const plottedRows = result.data.slice(0, 8)
  const metricLabel = chartType === 'histogram'
    ? 'Frequency'
    : aggregation === 'count' || (chartType === 'pie' && aggregation === 'rows')
      ? 'Rows'
      : yCol || 'Value'

  return (
    <div className="visualization-page">
      <PageHeading eyebrow="EXPLORE YOUR DATA" title="EDA & visualizations"
        description="Build charts from the selected dataset, compare distributions, and inspect numeric relationships." />

      <div className="eda-summary-strip">
        <div><strong>{records.length.toLocaleString()}</strong><span>Rows available</span></div>
        <div><strong>{headers.length.toLocaleString()}</strong><span>Columns</span></div>
        <div><strong>{columns.numeric.length.toLocaleString()}</strong><span>Numeric fields</span></div>
        <div><strong>{columns.categorical.length.toLocaleString()}</strong><span>Category / text fields</span></div>
      </div>

      <ChartControls
        chartType={chartType}
        setChartType={setChartType}
        xCol={xCol}
        setXCol={setXCol}
        yCol={yCol}
        setYCol={setYCol}
        aggregation={aggregation}
        setAggregation={setAggregation}
        columns={columns}
      />

      {result.data.length === 0 ? (
        <section className="card eda-empty-chart">
          <p className="eyebrow">CHART PREVIEW</p>
          <h2>No plottable values for this selection</h2>
          <p>Choose columns containing values supported by the selected chart type. Empty or non-numeric values are excluded from numeric plots.</p>
        </section>
      ) : (
        <section className="card eda-chart-card">
          <div className="eda-chart-heading">
            <div>
              <p className="eyebrow">CHART PREVIEW</p>
              <h2>{chartType === 'histogram' ? `${xCol} distribution` : chartType === 'scatter' ? `${xCol} vs. ${yCol}` : `${yCol || 'Row count'} by ${xCol}`}</h2>
            </div>
            <span className="eda-chart-caption">
              {chartType === 'histogram'
                ? `${result.sourceCount.toLocaleString()} numeric observations`
                : result.groupCount != null
                  ? `${result.data.length.toLocaleString()} groups`
                  : `${result.data.length.toLocaleString()} plotted rows`}
            </span>
          </div>
          <div className="eda-chart">
            <ResponsiveContainer width="100%" height="100%">
              <ChartView chartType={chartType} data={result.data} xCol={xCol} yCol={yCol} aggregation={aggregation} />
            </ResponsiveContainer>
          </div>
          {result.omitted > 0 && (
            <p className="eda-data-note" role="status">
              Showing {result.data.length.toLocaleString()} points/groups; {result.omitted.toLocaleString()} additional {result.groupCount == null ? 'rows' : 'groups'} are omitted for readability.
            </p>
          )}
          {chartType === 'scatter' && result.sourceCount > result.data.length && <p className="eda-data-note">Scatter plotting is capped at 500 points.</p>}
          <div className="eda-data-preview">
            <div><h3>Chart data</h3><span>First {plottedRows.length} plotted values</span></div>
            <div className="table-wrap">
              <table>
                <thead><tr><th>{chartType === 'scatter' ? xCol : chartType === 'histogram' ? 'Value range' : xCol}</th><th>{chartType === 'scatter' ? yCol : metricLabel}</th></tr></thead>
                <tbody>{plottedRows.map((row, index) => (
                  <tr key={`${row.label ?? row.x}-${index}`}>
                    <td>{chartType === 'scatter' ? Number(row.x).toLocaleString() : row.label}</td>
                    <td>{chartType === 'scatter' ? Number(row.y).toLocaleString() : Number(row.value).toLocaleString(undefined, { maximumFractionDigits: 3 })}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          </div>
        </section>
      )}
      <p className="eda-method-note">Charts are calculated in the browser from the current working dataset. No sampled or generated values are substituted for your data.</p>
    </div>
  )
}
