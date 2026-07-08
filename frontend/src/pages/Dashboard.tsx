import { useState, FormEvent } from "react"
import { useQuery } from "@tanstack/react-query"
import {
  Shield, LayoutDashboard, FileText, History, LogOut, LogIn, Activity, Cpu,
  BarChart3, AlertTriangle, Loader2, Send, ChevronDown, ChevronRight,
  Menu, X, RefreshCw, Search, Clock, AlertCircle,
  Target, User, Brain, ShieldCheck, ChevronLeft, ChevronRight as ChevronRightIcon,
} from "lucide-react"
import {
  getHealth, getStats, getHistory, analyzeText, getAuthToken, clearTokens,
} from "../services/api"

type Section = "dashboard" | "analyze" | "history"

interface AnalyzeResult {
  status: string
  id: string
  resumen: Record<string, unknown>
}

interface HistoryItem {
  timestamp: string
  ataque_detectado: boolean
  nivel_sofisticacion: string
  actor_sospechoso: string
  nivel_urgencia: string
  target_demografico: string
}

function getRiskLevel(data: Record<string, unknown> | undefined): { label: string; color: string; bg: string } {
  if (!data) return { label: "DESCONOCIDO", color: "text-slate-400", bg: "bg-slate-700" }
  const idx = (data.indice_riesgo as number) || 0
  if (idx >= 75) return { label: "CRITICO", color: "text-red-400", bg: "bg-red-500/20" }
  if (idx >= 50) return { label: "ALTO", color: "text-orange-400", bg: "bg-orange-500/20" }
  if (idx >= 25) return { label: "MEDIO", color: "text-yellow-400", bg: "bg-yellow-500/20" }
  return { label: "BAJO", color: "text-green-400", bg: "bg-green-500/20" }
}

function formatTimestamp(ts: string): string {
  try {
    return new Date(ts).toLocaleString("es-ES", {
      year: "numeric", month: "2-digit", day: "2-digit",
      hour: "2-digit", minute: "2-digit",
    })
  } catch {
    return ts
  }
}

function SkeletonRow() {
  return (
    <tr>
      <td className="px-4 py-3"><div className="skeleton h-4 w-32" /></td>
      <td className="px-4 py-3"><div className="skeleton h-4 w-16" /></td>
      <td className="px-4 py-3"><div className="skeleton h-4 w-20" /></td>
      <td className="px-4 py-3"><div className="skeleton h-4 w-24" /></td>
      <td className="px-4 py-3"><div className="skeleton h-4 w-16" /></td>
      <td className="px-4 py-3"><div className="skeleton h-4 w-24" /></td>
    </tr>
  )
}

function SidebarItem({ icon: Icon, label, active, onClick }: {
  icon: typeof LayoutDashboard
  label: string
  active: boolean
  onClick: () => void
}) {
  return (
    <button
      onClick={onClick}
      className={`w-full flex items-center gap-3 px-4 py-2.5 rounded-lg transition-all duration-200 text-sm font-medium focus:outline-none focus:ring-2 focus:ring-violet-400 ${
        active
          ? "bg-violet-600/20 text-violet-300 border border-violet-600/30"
          : "text-slate-400 hover:text-slate-200 hover:bg-slate-700/50 border border-transparent"
      }`}
      aria-label={label}
      aria-current={active ? "page" : undefined}
    >
      <Icon size={18} />
      {label}
    </button>
  )
}

function MetricCard({ icon: Icon, label, value, loading, error, color }: {
  icon: typeof Activity
  label: string
  value: string
  loading?: boolean
  error?: boolean
  color?: string
}) {
  return (
    <div className="bg-slate-800/80 backdrop-blur-sm rounded-xl p-5 border border-slate-700 hover:border-slate-600 transition-all duration-200 animate-fade-in">
      <div className="flex items-center gap-2 text-slate-400 mb-3">
        <Icon size={16} />
        <span className="text-xs uppercase tracking-wider font-medium">{label}</span>
      </div>
      {loading ? (
        <div className="skeleton h-7 w-24" />
      ) : error ? (
        <div className="flex items-center gap-2 text-red-400">
          <AlertCircle size={14} />
          <span className="text-sm">Error</span>
        </div>
      ) : (
        <p className={`text-xl font-bold ${color || "text-white"}`}>{value}</p>
      )}
    </div>
  )
}

function PhaseCard({ title, icon: Icon, content, defaultOpen }: {
  title: string
  icon: typeof Brain
  content: Record<string, unknown> | string
  defaultOpen?: boolean
}) {
  const [open, setOpen] = useState(defaultOpen || false)

  return (
    <div className="bg-slate-800/60 backdrop-blur-sm rounded-xl border border-slate-700 overflow-hidden transition-all duration-200">
      <button
        onClick={() => setOpen(!open)}
        className="w-full flex items-center justify-between p-4 hover:bg-slate-700/30 transition-colors focus:outline-none focus:ring-2 focus:ring-inset focus:ring-violet-400"
        aria-expanded={open}
        aria-label={title}
      >
        <div className="flex items-center gap-3">
          <Icon size={18} className="text-violet-400" />
          <span className="font-medium text-slate-200">{title}</span>
        </div>
        {open ? <ChevronDown size={16} className="text-slate-400" /> : <ChevronRight size={16} className="text-slate-400" />}
      </button>
      {open && (
        <div className="px-4 pb-4 animate-fade-in">
          {typeof content === "string" ? (
            <p className="text-sm text-slate-300">{content}</p>
          ) : Object.keys(content).length === 0 ? (
            <p className="text-sm text-slate-500 italic">Sin datos disponibles</p>
          ) : (
            <div className="space-y-2">
              {Object.entries(content).map(([key, val]) => (
                <div key={key} className="flex items-start gap-2 text-sm">
                  <span className="text-slate-500 capitalize min-w-[120px]">{key.replace(/_/g, " ")}</span>
                  <span className="text-slate-200">{typeof val === "object" ? JSON.stringify(val) : String(val)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}

export default function Dashboard() {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [activeSection, setActiveSection] = useState<Section>("dashboard")
  const [analysisText, setAnalysisText] = useState("")
  const [analysisSource, setAnalysisSource] = useState("manual")
  const [analysisResult, setAnalysisResult] = useState<AnalyzeResult | null>(null)
  const [analysisLoading, setAnalysisLoading] = useState(false)
  const [analysisError, setAnalysisError] = useState("")
  const [historyPage, setHistoryPage] = useState(1)
  const isLoggedIn = !!getAuthToken()

  const perPage = 10

  const { data: health, isLoading: healthLoading, isError: healthError } = useQuery({
    queryKey: ["health"],
    queryFn: getHealth,
    refetchInterval: 30000,
  })

  const { data: stats, isLoading: statsLoading } = useQuery({
    queryKey: ["stats"],
    queryFn: getStats,
    enabled: isLoggedIn,
  })

  const { data: historyData, isLoading: historyLoading, isError: historyError, refetch: refetchHistory } = useQuery({
    queryKey: ["history", historyPage],
    queryFn: () => getHistory(perPage),
    enabled: activeSection === "history" || activeSection === "dashboard",
  })

  async function handleAnalysis(e: FormEvent) {
    e.preventDefault()
    if (!analysisText.trim()) return
    setAnalysisLoading(true)
    setAnalysisError("")
    setAnalysisResult(null)
    try {
      const result = await analyzeText(analysisText, analysisSource)
      setAnalysisResult(result)
    } catch (err) {
      setAnalysisError(err instanceof Error ? err.message : "Error al analizar el texto")
    } finally {
      setAnalysisLoading(false)
    }
  }

  function handleLogout() {
    clearTokens()
    window.location.reload()
  }

  const statusValue = healthLoading ? "Cargando..." : healthError ? "Desconectado" : "Conectado"
  const statusColor = healthError ? "text-red-400" : "text-green-400"

  const sectionTitle: Record<Section, string> = {
    dashboard: "Dashboard",
    analyze: "Nuevo Análisis",
    history: "Historial",
  }

  const historyItems: HistoryItem[] = Array.isArray(historyData) ? historyData : []

  return (
    <div className="flex h-screen bg-slate-900">
      <aside className={`
        fixed inset-y-0 left-0 z-40 w-64 bg-slate-800/90 backdrop-blur-md border-r border-slate-700
        transform transition-transform duration-300 ease-in-out
        lg:relative lg:translate-x-0
        ${sidebarOpen ? "translate-x-0" : "-translate-x-full"}
      `}>
        <div className="flex items-center gap-3 px-5 py-4 border-b border-slate-700">
          <Shield className="text-violet-400 flex-shrink-0" size={28} />
          <div>
            <h2 className="font-bold text-white text-sm leading-tight">Contrainteligencia</h2>
            <p className="text-xs text-slate-400">Cognitiva</p>
          </div>
        </div>
        <nav className="p-3 space-y-1">
          <SidebarItem icon={LayoutDashboard} label="Dashboard" active={activeSection === "dashboard"} onClick={() => { setActiveSection("dashboard"); setSidebarOpen(false) }} />
          <SidebarItem icon={FileText} label="Nuevo Análisis" active={activeSection === "analyze"} onClick={() => { setActiveSection("analyze"); setSidebarOpen(false) }} />
          <SidebarItem icon={History} label="Historial" active={activeSection === "history"} onClick={() => { setActiveSection("history"); setSidebarOpen(false) }} />
        </nav>
        <div className="absolute bottom-4 left-3 right-3">
          {isLoggedIn ? (
            <button
              onClick={handleLogout}
              className="w-full flex items-center gap-2 px-4 py-2.5 rounded-lg text-sm text-slate-400 hover:text-red-400 hover:bg-red-500/10 transition-all duration-200 focus:outline-none focus:ring-2 focus:ring-red-400"
              aria-label="Cerrar sesión"
            >
              <LogOut size={16} />
              Cerrar sesión
            </button>
          ) : (
            <a
              href="/login"
              className="w-full flex items-center gap-2 px-4 py-2.5 rounded-lg text-sm text-slate-400 hover:text-violet-400 hover:bg-violet-500/10 transition-all duration-200"
              aria-label="Iniciar sesión"
            >
              <LogIn size={16} />
              Iniciar sesión
            </a>
          )}
        </div>
      </aside>

      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-30 lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      <main className="flex-1 flex flex-col min-w-0 overflow-hidden">
        <header className="flex items-center justify-between px-4 md:px-6 py-3 bg-slate-800/50 backdrop-blur-sm border-b border-slate-700">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-2 rounded-lg hover:bg-slate-700 transition-colors focus:outline-none focus:ring-2 focus:ring-violet-400"
              aria-label="Abrir menú"
            >
              <Menu size={20} />
            </button>
            <h1 className="text-lg font-bold text-white hidden sm:block">{sectionTitle[activeSection]}</h1>
          </div>
          <div className="flex items-center gap-3">
            {health && (
              <div className={`flex items-center gap-1.5 text-xs ${statusColor}`} title={`Estado: ${statusValue}`}>
                <span className={`w-2 h-2 rounded-full ${healthError ? "bg-red-400" : "bg-green-400"} animate-pulse-soft`} />
                {statusValue}
              </div>
            )}
            {isLoggedIn && (
              <button
                onClick={handleLogout}
                className="flex items-center gap-1.5 text-xs text-slate-400 hover:text-red-400 transition-colors focus:outline-none focus:ring-2 focus:ring-red-400 rounded-lg px-2 py-1"
                aria-label="Cerrar sesión"
                title="Cerrar sesión"
              >
                <LogOut size={14} />
                <span className="hidden sm:inline">Salir</span>
              </button>
            )}
            {!isLoggedIn && (
              <a
                href="/login"
                className="flex items-center gap-1.5 text-xs text-slate-400 hover:text-violet-400 transition-colors rounded-lg px-2 py-1"
                aria-label="Iniciar sesión"
                title="Iniciar sesión"
              >
                <LogIn size={14} />
                <span className="hidden sm:inline">Ingresar</span>
              </a>
            )}
          </div>
        </header>

        <div className="flex-1 overflow-y-auto p-4 md:p-6 space-y-6">
          {activeSection === "dashboard" && (
            <div className="space-y-6 animate-fade-in">
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-4">
                <MetricCard
                  icon={Activity}
                  label="Estado"
                  value={statusValue}
                  loading={healthLoading}
                  error={healthError}
                  color={statusColor}
                />
                <MetricCard
                  icon={Cpu}
                  label="Versión"
                  value={health?.version as string || "—"}
                  loading={healthLoading}
                  error={healthError}
                />
                <MetricCard
                  icon={Brain}
                  label="Modelo LLM"
                  value={health?.model as string || "—"}
                  loading={healthLoading}
                  error={healthError}
                />
                <MetricCard
                  icon={BarChart3}
                  label="Análisis totales"
                  value={String(health?.total_analyses ?? stats?.total_analyses ?? 0)}
                  loading={healthLoading || statsLoading}
                />
                <MetricCard
                  icon={AlertTriangle}
                  label="Alertas activas"
                  value={String(stats?.alertas_activas ?? 0)}
                  loading={statsLoading}
                  color={Number(stats?.alertas_activas ?? 0) > 0 ? "text-orange-400" : "text-green-400"}
                />
              </div>

              <div className="bg-slate-800/80 backdrop-blur-sm rounded-xl p-6 border border-slate-700">
                <h2 className="text-lg font-semibold text-white mb-4">Actividad Reciente</h2>
                {historyLoading ? (
                  <div className="space-y-3">
                    {Array.from({ length: 3 }).map((_, i) => (
                      <div key={i} className="skeleton h-12 w-full" />
                    ))}
                  </div>
                ) : historyError ? (
                  <div className="flex flex-col items-center gap-2 py-8">
                    <AlertCircle size={24} className="text-red-400" />
                    <p className="text-sm text-red-400">Error al cargar el historial</p>
                    <button
                      onClick={() => refetchHistory()}
                      className="flex items-center gap-1.5 text-sm text-violet-400 hover:text-violet-300 transition-colors focus:outline-none focus:ring-2 focus:ring-violet-400 rounded-lg px-3 py-1.5"
                      aria-label="Reintentar cargar historial"
                    >
                      <RefreshCw size={14} />
                      Reintentar
                    </button>
                  </div>
                ) : historyItems.length === 0 ? (
                  <div className="flex flex-col items-center gap-2 py-8">
                    <Search size={24} className="text-slate-600" />
                    <p className="text-sm text-slate-400">No hay análisis aún. ¡Comienza analizando un texto!</p>
                  </div>
                ) : (
                  <div className="space-y-2">
                    {historyItems.slice(0, 5).map((item, i) => (
                      <div key={i} className="flex items-center gap-3 p-3 rounded-lg bg-slate-700/30 hover:bg-slate-700/50 transition-colors">
                        <div className={`w-2 h-2 rounded-full flex-shrink-0 ${item.ataque_detectado ? "bg-red-400" : "bg-green-400"}`} />
                        <span className="text-xs text-slate-400 w-28 flex-shrink-0">{formatTimestamp(item.timestamp)}</span>
                        <span className="text-sm text-slate-200 truncate flex-1">{item.actor_sospechoso || "—"}</span>
                        <span className={`text-xs px-2 py-0.5 rounded-full ${item.ataque_detectado ? "bg-red-500/20 text-red-400" : "bg-green-500/20 text-green-400"}`}>
                          {item.ataque_detectado ? "Ataque" : "Normal"}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {activeSection === "analyze" && (
            <div className="max-w-4xl mx-auto space-y-6 animate-fade-in">
              <form onSubmit={handleAnalysis} className="bg-slate-800/80 backdrop-blur-sm rounded-xl p-6 border border-slate-700 space-y-4">
                <h2 className="text-lg font-semibold text-white flex items-center gap-2">
                  <FileText size={18} className="text-violet-400" />
                  Nuevo Análisis de Texto
                </h2>
                <div>
                  <label htmlFor="analysis-text" className="block text-sm font-medium text-slate-300 mb-2">
                    Texto a analizar
                  </label>
                  <textarea
                    id="analysis-text"
                    value={analysisText}
                    onChange={e => setAnalysisText(e.target.value)}
                    rows={8}
                    className="w-full bg-slate-700 border border-slate-600 rounded-lg px-4 py-3 text-white placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-violet-500 focus:border-transparent transition-all resize-y"
                    placeholder="Pega aquí el texto que deseas analizar en busca de desinformación, manipulación cognitiva o técnicas de influencia..."
                    disabled={analysisLoading}
                  />
                </div>
                <div className="flex flex-col sm:flex-row gap-4">
                  <div className="flex-1">
                    <label htmlFor="analysis-source" className="block text-sm font-medium text-slate-300 mb-2">
                      Fuente
                    </label>
                    <select
                      id="analysis-source"
                      value={analysisSource}
                      onChange={e => setAnalysisSource(e.target.value)}
                      className="w-full bg-slate-700 border border-slate-600 rounded-lg px-4 py-2.5 text-white focus:outline-none focus:ring-2 focus:ring-violet-500 focus:border-transparent transition-all cursor-pointer"
                      disabled={analysisLoading}
                    >
                      <option value="manual">Manual</option>
                      <option value="api">API</option>
                      <option value="rss">RSS</option>
                      <option value="web">Web</option>
                    </select>
                  </div>
                  <div className="flex items-end">
                    <button
                      type="submit"
                      disabled={analysisLoading || !analysisText.trim()}
                      className="w-full sm:w-auto bg-violet-600 hover:bg-violet-500 disabled:bg-violet-800 disabled:cursor-not-allowed text-white font-semibold py-2.5 px-6 rounded-lg transition-all duration-200 flex items-center justify-center gap-2 focus:outline-none focus:ring-2 focus:ring-violet-400"
                      aria-label="Analizar texto"
                    >
                      {analysisLoading ? <Loader2 size={18} className="animate-spin" /> : <Send size={18} />}
                      {analysisLoading ? "Analizando..." : "Analizar"}
                    </button>
                  </div>
                </div>
              </form>

              {analysisError && (
                <div className="flex items-center gap-2 bg-red-500/10 border border-red-500/30 rounded-xl p-4 text-red-400 text-sm" role="alert">
                  <AlertCircle size={16} className="flex-shrink-0" />
                  <span className="flex-1">{analysisError}</span>
                  <button
                    onClick={() => setAnalysisError("")}
                    className="text-red-400 hover:text-red-300 transition-colors focus:outline-none"
                    aria-label="Descartar error"
                  >
                    <X size={16} />
                  </button>
                </div>
              )}

              {analysisLoading && (
                <div className="bg-slate-800/80 backdrop-blur-sm rounded-xl p-6 border border-slate-700 space-y-4">
                  <div className="flex items-center gap-3">
                    <Loader2 size={20} className="animate-spin text-violet-400" />
                    <span className="text-sm text-slate-300">Analizando texto con modelos de IA...</span>
                  </div>
                  <div className="space-y-3">
                    <div className="skeleton h-4 w-3/4" />
                    <div className="skeleton h-4 w-1/2" />
                    <div className="skeleton h-20 w-full" />
                    <div className="skeleton h-20 w-full" />
                  </div>
                </div>
              )}

              {analysisResult && !analysisLoading && (
                <div className="space-y-4 animate-fade-in-up">
                  <div className="bg-slate-800/80 backdrop-blur-sm rounded-xl p-6 border border-slate-700">
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-4">
                      <div className="flex items-center gap-3">
                        <h2 className="text-lg font-semibold text-white">Resultado del Análisis</h2>
                        <span className={`text-xs font-bold px-3 py-1 rounded-full ${getRiskLevel(analysisResult.resumen).bg} ${getRiskLevel(analysisResult.resumen).color}`}>
                          {getRiskLevel(analysisResult.resumen).label}
                        </span>
                      </div>
                      <span className="text-xs text-slate-500">ID: {analysisResult.id}</span>
                    </div>

                    <div className="mb-4">
                      <div className="flex items-center justify-between text-sm text-slate-400 mb-1">
                        <span>Índice de Riesgo</span>
                        <span className="font-bold text-white">
                          {((analysisResult.resumen.indice_riesgo as number) || 0).toFixed(1)}%
                        </span>
                      </div>
                      <div className="w-full h-2.5 bg-slate-700 rounded-full overflow-hidden">
                        <div
                          className="h-full rounded-full transition-all duration-1000 ease-out"
                          style={{
                            width: `${(analysisResult.resumen.indice_riesgo as number) || 0}%`,
                            background: `linear-gradient(90deg, #22c55e, #eab308, #f97316, #ef4444)`,
                          }}
                        />
                      </div>
                    </div>

                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-4">
                      {[
                        { label: "Técnicas detectadas", value: (analysisResult.resumen.tecnicas_detectadas as number) ?? "—" },
                        { label: "Sesgos identificados", value: (analysisResult.resumen.sesgos_identificados as number) ?? "—" },
                        { label: "Nivel de sofisticación", value: (analysisResult.resumen.nivel_sofisticacion as string) || "—" },
                        { label: "Actor sospechoso", value: (analysisResult.resumen.actor_sospechoso as string) || "—" },
                      ].map((item, i) => (
                        <div key={i} className="bg-slate-700/40 rounded-lg p-3 text-center">
                          <p className="text-xs text-slate-400 mb-1">{item.label}</p>
                          <p className="text-sm font-semibold text-white truncate">{String(item.value)}</p>
                        </div>
                      ))}
                    </div>
                  </div>

                  <PhaseCard
                    title="Análisis Táctico"
                    icon={Target}
                    content={(analysisResult.resumen.analisis_tactico as Record<string, unknown>) || {}}
                    defaultOpen
                  />

                  <PhaseCard
                    title="Perfil Psicológico"
                    icon={Brain}
                    content={(analysisResult.resumen.perfil_psicologico as Record<string, unknown>) || {}}
                  />

                  <PhaseCard
                    title="Atribución"
                    icon={User}
                    content={(analysisResult.resumen.atribucion as Record<string, unknown>) || {}}
                  />

                  <PhaseCard
                    title="Mitigación"
                    icon={ShieldCheck}
                    content={(analysisResult.resumen.mitigacion as Record<string, unknown>) || {}}
                  />
                </div>
              )}

              {!analysisResult && !analysisLoading && !analysisError && (
                <div className="flex flex-col items-center gap-3 py-12">
                  <FileText size={32} className="text-slate-600" />
                  <p className="text-sm text-slate-400">Pega un texto y presiona "Analizar" para comenzar.</p>
                </div>
              )}
            </div>
          )}

          {activeSection === "history" && (
            <div className="animate-fade-in">
              <div className="bg-slate-800/80 backdrop-blur-sm rounded-xl border border-slate-700 overflow-hidden">
                <div className="flex items-center justify-between p-4 border-b border-slate-700">
                  <h2 className="text-lg font-semibold text-white flex items-center gap-2">
                    <Clock size={18} className="text-violet-400" />
                    Historial de Análisis
                  </h2>
                  {historyError && (
                    <button
                      onClick={() => refetchHistory()}
                      className="flex items-center gap-1.5 text-sm text-violet-400 hover:text-violet-300 transition-colors focus:outline-none focus:ring-2 focus:ring-violet-400 rounded-lg px-3 py-1.5"
                      aria-label="Reintentar cargar historial"
                    >
                      <RefreshCw size={14} />
                      Reintentar
                    </button>
                  )}
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="bg-slate-700/30">
                        <th className="px-4 py-3 text-left text-xs font-medium text-slate-400 uppercase tracking-wider">Timestamp</th>
                        <th className="px-4 py-3 text-left text-xs font-medium text-slate-400 uppercase tracking-wider">Ataque</th>
                        <th className="px-4 py-3 text-left text-xs font-medium text-slate-400 uppercase tracking-wider">Sofisticación</th>
                        <th className="px-4 py-3 text-left text-xs font-medium text-slate-400 uppercase tracking-wider">Actor</th>
                        <th className="px-4 py-3 text-left text-xs font-medium text-slate-400 uppercase tracking-wider">Urgencia</th>
                        <th className="px-4 py-3 text-left text-xs font-medium text-slate-400 uppercase tracking-wider">Target</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-700">
                      {historyLoading ? (
                        Array.from({ length: 5 }).map((_, i) => <SkeletonRow key={i} />)
                      ) : historyError ? (
                        <tr>
                          <td colSpan={6} className="px-4 py-8 text-center">
                            <div className="flex flex-col items-center gap-2">
                              <AlertCircle size={20} className="text-red-400" />
                              <p className="text-sm text-red-400">Error al cargar el historial</p>
                            </div>
                          </td>
                        </tr>
                      ) : historyItems.length === 0 ? (
                        <tr>
                          <td colSpan={6} className="px-4 py-8 text-center">
                            <div className="flex flex-col items-center gap-2">
                              <Search size={20} className="text-slate-600" />
                              <p className="text-sm text-slate-400">No hay análisis aún. ¡Comienza analizando un texto!</p>
                            </div>
                          </td>
                        </tr>
                      ) : (
                        historyItems.map((item, i) => (
                          <tr key={i} className="hover:bg-slate-700/20 transition-colors">
                            <td className="px-4 py-3 text-slate-300 whitespace-nowrap">{formatTimestamp(item.timestamp)}</td>
                            <td className="px-4 py-3">
                              <span className={`inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full ${
                                item.ataque_detectado
                                  ? "bg-red-500/20 text-red-400"
                                  : "bg-green-500/20 text-green-400"
                              }`}>
                                <span className={`w-1.5 h-1.5 rounded-full ${item.ataque_detectado ? "bg-red-400" : "bg-green-400"}`} />
                                {item.ataque_detectado ? "Sí" : "No"}
                              </span>
                            </td>
                            <td className="px-4 py-3 text-slate-300 capitalize">{item.nivel_sofisticacion || "—"}</td>
                            <td className="px-4 py-3 text-slate-300">{item.actor_sospechoso || "—"}</td>
                            <td className="px-4 py-3">
                              <span className={`text-xs px-2 py-0.5 rounded-full ${
                                item.nivel_urgencia === "alta" || item.nivel_urgencia === "critica"
                                  ? "bg-red-500/20 text-red-400"
                                  : item.nivel_urgencia === "media"
                                    ? "bg-yellow-500/20 text-yellow-400"
                                    : "bg-slate-600/50 text-slate-400"
                              }`}>
                                {item.nivel_urgencia || "—"}
                              </span>
                            </td>
                            <td className="px-4 py-3 text-slate-300">{item.target_demografico || "—"}</td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
                <div className="flex items-center justify-between px-4 py-3 border-t border-slate-700 bg-slate-800/50">
                  <span className="text-xs text-slate-400">
                    {historyItems.length > 0 ? `Mostrando ${historyItems.length} registros` : "Sin registros"}
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => setHistoryPage(p => Math.max(1, p - 1))}
                      disabled={historyPage <= 1}
                      className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-700 disabled:opacity-40 disabled:cursor-not-allowed transition-all focus:outline-none focus:ring-2 focus:ring-violet-400"
                      aria-label="Página anterior"
                    >
                      <ChevronLeft size={16} />
                    </button>
                    <span className="text-xs text-slate-400">Pág. {historyPage}</span>
                    <button
                      onClick={() => setHistoryPage(p => p + 1)}
                      disabled={historyItems.length < perPage}
                      className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-700 disabled:opacity-40 disabled:cursor-not-allowed transition-all focus:outline-none focus:ring-2 focus:ring-violet-400"
                      aria-label="Página siguiente"
                    >
                      <ChevronRightIcon size={16} />
                    </button>
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      </main>
    </div>
  )
}
