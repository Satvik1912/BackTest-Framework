import { Link, useNavigate, useLocation } from "react-router-dom"
import { useAuth } from "../context/AuthContext"
import { logout } from "../api/auth"

export default function Navbar() {
  const { user, clearAuth } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()

  const handleLogout = async () => {
    try {
      const refreshToken = localStorage.getItem("refreshToken") || ""
      await logout(refreshToken)
    } catch {
      // ignore logout errors
    } finally {
      clearAuth()
      navigate("/login")
    }
  }

  const isActive = (path: string) =>
    location.pathname.startsWith(path)
      ? "bg-white/15 text-white"
      : "text-indigo-100/80 hover:text-white hover:bg-white/10"

  return (
    <nav className="sticky top-0 z-40 bg-slate-950/95 backdrop-blur border-b border-amber-400/20">
      <div className="max-w-7xl mx-auto px-3 sm:px-4">
        <div className="flex items-center justify-between h-16 gap-2">

          <div className="flex items-center gap-3 sm:gap-8 min-w-0">
            <Link to="/dashboard" className="flex items-center gap-2 shrink-0">
              <img
                src="/profit-life.png"
                alt="Profit Life"
                className="h-8 w-8 sm:h-9 sm:w-9 object-contain"
              />
              <span className="hidden sm:inline text-xl font-bold bg-gradient-to-r from-amber-200 to-amber-400 bg-clip-text text-transparent">
                Profit Life
              </span>
            </Link>

            <div className="flex items-center gap-1 sm:gap-2 min-w-0">
              <Link
                to="/dashboard/strategies"
                className={`text-sm font-medium px-2.5 sm:px-3 py-1.5 rounded-lg transition-colors ${isActive("/dashboard/strategies")}`}>
                Strategies
              </Link>
              <Link
                to="/dashboard/jobs"
                className={`text-sm font-medium px-2.5 sm:px-3 py-1.5 rounded-lg transition-colors ${isActive("/dashboard/jobs")}`}>
                Jobs
              </Link>
              <Link
                to="/dashboard/swing"
                className={`text-sm font-medium px-2.5 sm:px-3 py-1.5 rounded-lg whitespace-nowrap transition-colors ${isActive("/dashboard/swing")}`}>
                Swing Scan
              </Link>
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-4 shrink-0">
            <span className="hidden md:inline text-sm text-indigo-100/70 truncate max-w-[180px]">
              {user?.email}
            </span>
            <button
              onClick={handleLogout}
              className="text-sm text-indigo-100 hover:text-rose-300 transition-colors font-medium"
            >
              Logout
            </button>
          </div>

        </div>
      </div>
    </nav>
  )
}
