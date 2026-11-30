import React from 'react'

export default function ProfileFailureNotice({ message, onRetry }) {
  return React.createElement(
    'div',
    { className: 'alert alert-error', role: 'alert' },
    React.createElement('span', null, message),
    ' ',
    React.createElement(
      'button',
      { type: 'button', className: 'inline-retry', onClick: onRetry },
      'Retry profiling',
    ),
  )
}
