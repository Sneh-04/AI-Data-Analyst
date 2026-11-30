import React, { useEffect, useMemo, useState } from 'react'
import { useDataset } from '../api/DatasetContext.jsx'
import { datasetApi, getApiErrorMessage } from '../api/client.js'
import EmptyState from '../components/EmptyState.jsx'
import PageHeading from '../components/PageHeading.jsx'

export default function Chat() {
  const { records, headers, datasetId } = useDataset()
  const [question, setQuestion] = useState('')
  const [messages, setMessages] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const numericHeader = useMemo(() => headers.find(header =>
    /^[a-zA-Z_ ]+$/.test(header) && records.some(record => typeof record[header] === 'number')), [headers, records])

  useEffect(() => {
    setMessages([])
    setError('')
  }, [datasetId])

  if (records.length === 0) return <EmptyState title="Ask your data a question" description="Upload a dataset to explore it through a natural-language conversation." />
  if (!datasetId) return <EmptyState title="Save your dataset to continue" description="Upload this dataset to the platform before chatting with it." />

  const send = async (value = question) => {
    const text = value.trim()
    if (!text || loading) return
    setLoading(true)
    setError('')
    try {
      const response = await datasetApi.chat(datasetId, {
        dataset_id: datasetId,
        records,
        question: text,
      })
      if (typeof response?.answer !== 'string') throw new Error('The assistant returned no answer.')
      setMessages(current => [...current, { role: 'user', content: text, records: [] }, {
        role: 'assistant',
        content: response.answer,
        records: Array.isArray(response.records) ? response.records : [],
      }])
      setQuestion('')
    } catch (requestError) {
      const message = getApiErrorMessage(requestError, 'Unable to get an answer.')
      setError(requestError.response?.status === 503
        ? `${message} Chat availability is controlled by the backend configuration.`
        : message)
    } finally {
      setLoading(false)
    }
  }

  const suggestions = [
    ...(numericHeader ? [`average of ${numericHeader}`, `top 5 ${numericHeader}`] : []),
    'how many rows',
  ]

  return (
    <div className="analysis-page">
      <PageHeading eyebrow="CONVERSATIONAL ANALYSIS" title="Data assistant"
        description="Ask questions about the selected dataset and review answers returned by the configured assistant service." />

      <p className="alert alert-info chat-availability-note" role="status">
        Chat availability is determined by the Spring API, not a frontend flag. This page does not have an API to retrieve prior conversations.
      </p>

      <section className="card chat-workspace">
        <div className="chat-session-heading">
          <div><p className="eyebrow">CURRENT CONVERSATION</p><h2>{messages.length ? `${messages.length / 2} exchanges` : 'Start with a question'}</h2></div>
          <span>{records.length.toLocaleString()} rows in selected dataset</span>
        </div>
        <div className="chat-history" aria-live="polite" aria-busy={loading}>
          {messages.length === 0 ? (
            <div className="chat-welcome">
              <span className="chat-welcome-mark" aria-hidden="true">?</span>
              <p>Answers come from the assistant API. Try a row count or a numeric summary.</p>
              <div className="chat-suggestions">
                {suggestions.map(suggestion => (
                  <button type="button" key={suggestion} onClick={() => void send(suggestion)} disabled={loading}>
                    {suggestion}
                  </button>
                ))}
              </div>
            </div>
          ) : messages.map((message, index) => (
            <div key={`${message.role}-${index}`} className={`chat-message ${message.role}`}>
              <span className="chat-message-label">{message.role === 'user' ? 'You' : 'Assistant'}</span>
              <p>{message.content}</p>
              {message.records.length > 0 && (
                <div className="table-wrap chat-answer-table">
                  <table>
                    <thead><tr>{Object.keys(message.records[0]).map(header => <th key={header}>{header}</th>)}</tr></thead>
                    <tbody>{message.records.map((record, rowIndex) => (
                      <tr key={rowIndex}>
                        {Object.keys(message.records[0]).map(header => (
                          <td key={header}>{record[header] == null ? '—' : String(record[header])}</td>
                        ))}
                      </tr>
                    ))}</tbody>
                  </table>
                </div>
              )}
            </div>
          ))}
          {loading && <p className="chat-loading" role="status">Waiting for the assistant…</p>}
        </div>
        {error && <p className="alert alert-error" role="alert">{error}</p>}
        <form className="chat-composer" onSubmit={event => { event.preventDefault(); void send() }}>
          <label className="sr-only" htmlFor="chat-question">Question about your data</label>
          <input id="chat-question" value={question} onChange={event => setQuestion(event.target.value)}
            placeholder="Ask a question about your data…" disabled={loading} />
          <button type="submit" disabled={loading || !question.trim()} data-loading={loading}>
            {loading ? 'Sending…' : 'Send'}
          </button>
        </form>
        <p className="chat-session-footnote">Exchanges are saved by the backend, but this page can only show the current in-memory conversation.</p>
      </section>
    </div>
  )
}
