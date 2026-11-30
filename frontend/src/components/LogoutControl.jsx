import { useLocation, useNavigate } from 'react-router-dom'
import { useDataset } from '../api/DatasetContext.jsx'
import { logout } from '../api/auth.js'
import { UI_PREVIEW_ENABLED } from '../api/uiPreview.js'

export default function LogoutControl() {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const { setDatasetId, setFileName, setHeaders, setRecords } = useDataset()

  if (UI_PREVIEW_ENABLED || !localStorage.getItem('jwt') || ['/login', '/register'].includes(pathname)) return null

  return (
    <button type="button" className="nav-link" onClick={() => {
      void logout()
      localStorage.removeItem('selectedDatasetId')
      setDatasetId(null)
      setFileName(null)
      setHeaders([])
      setRecords([])
      navigate('/login', { replace: true })
    }}>
      <span className="logout-icon" aria-hidden="true">↪</span>
      <span>Log out</span>
    </button>
  )
}
