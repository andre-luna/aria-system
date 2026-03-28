import React from 'react'
import { Brain, TrendingUp, Clock, CheckCircle2, AlertCircle, RefreshCw } from 'lucide-react'

interface ModelInfo {
  model_name: string
  model_version: string
  is_active: boolean
  registered_at: string
  metrics: {
    f1_score?: number
    precision?: number
    recall?: number
    mae?: number
    rmse?: number
    mape_pct?: number
  } | null
  mlflow_run_id?: string
}

interface MLOpsPanelProps {
  models: ModelInfo[]
  lastRetrainAt?: string | null
  nextScheduledRetrain?: string | null
  driftTriggered?: boolean
  className?: string
}

const MetricBadge: React.FC<{ label: string; value: string | number; color?: string }> = ({
  label,
  value,
  color = 'text-blue-400',
}) => (
  <div className="flex flex-col items-center bg-gray-900 rounded-lg p-2 min-w-[60px]">
    <span className={`text-sm font-bold font-mono ${color}`}>{value}</span>
    <span className="text-xs text-gray-500 mt-0.5">{label}</span>
  </div>
)

const ModelCard: React.FC<{ model: ModelInfo }> = ({ model }) => {
  const isAnomaly  = model.model_name === 'isolation_forest'
  const isForecast = model.model_name === 'prophet'

  const icon = isAnomaly ? Brain : TrendingUp
  const Icon = icon
  const label = isAnomaly ? 'Anomaly Detector' : isForecast ? 'Forecaster (Prophet)' : model.model_name

  return (
    <div className={`bg-gray-900 rounded-lg border p-3 ${
      model.is_active ? 'border-blue-500/40' : 'border-gray-700'
    }`}>
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <Icon size={16} className={model.is_active ? 'text-blue-400' : 'text-gray-500'} />
          <div>
            <p className="text-xs font-semibold text-white">{label}</p>
            <p className="text-xs text-gray-500">v{model.model_version}</p>
          </div>
        </div>
        {model.is_active ? (
          <span className="flex items-center gap-1 text-xs text-emerald-400 bg-emerald-400/10 px-2 py-0.5 rounded-full">
            <CheckCircle2 size={10} />
            Produção
          </span>
        ) : (
          <span className="text-xs text-gray-500 bg-gray-800 px-2 py-0.5 rounded-full">
            Inativo
          </span>
        )}
      </div>

      {/* Metrics */}
      {model.metrics && (
        <div className="flex gap-2 flex-wrap">
          {model.metrics.f1_score !== undefined && (
            <MetricBadge
              label="F1"
              value={(model.metrics.f1_score * 100).toFixed(1) + '%'}
              color={model.metrics.f1_score > 0.85 ? 'text-emerald-400' : 'text-yellow-400'}
            />
          )}
          {model.metrics.precision !== undefined && (
            <MetricBadge
              label="Precision"
              value={(model.metrics.precision * 100).toFixed(1) + '%'}
            />
          )}
          {model.metrics.recall !== undefined && (
            <MetricBadge
              label="Recall"
              value={(model.metrics.recall * 100).toFixed(1) + '%'}
            />
          )}
          {model.metrics.mae !== undefined && (
            <MetricBadge label="MAE" value={model.metrics.mae.toFixed(3)} />
          )}
          {model.metrics.mape_pct !== undefined && (
            <MetricBadge
              label="MAPE"
              value={model.metrics.mape_pct.toFixed(1) + '%'}
              color={model.metrics.mape_pct < 5 ? 'text-emerald-400' : 'text-yellow-400'}
            />
          )}
        </div>
      )}

      {/* MLflow link */}
      {model.mlflow_run_id && (
        <p className="text-xs text-gray-600 font-mono mt-2 truncate">
          Run: {model.mlflow_run_id.substring(0, 12)}...
        </p>
      )}
    </div>
  )
}

export const MLOpsPanel: React.FC<MLOpsPanelProps> = ({
  models,
  lastRetrainAt,
  nextScheduledRetrain,
  driftTriggered = false,
  className = '',
}) => {
  return (
    <div className={`bg-gray-800 rounded-xl border border-gray-700 p-4 ${className}`}>
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <Brain size={16} className="text-purple-400" />
          <h3 className="text-sm font-semibold text-white">MLOps Status</h3>
        </div>
        {driftTriggered && (
          <span className="flex items-center gap-1 text-xs text-yellow-400 bg-yellow-400/10 px-2 py-0.5 rounded-full border border-yellow-400/30">
            <AlertCircle size={10} />
            Retreinamento Agendado
          </span>
        )}
      </div>

      {/* Models */}
      <div className="space-y-3 mb-4">
        {models.length === 0 ? (
          <div className="text-center py-4 text-gray-500 text-sm">
            Nenhum modelo registrado
          </div>
        ) : (
          models.map((model) => (
            <ModelCard key={`${model.model_name}-${model.model_version}`} model={model} />
          ))
        )}
      </div>

      {/* Retraining Schedule */}
      <div className="border-t border-gray-700 pt-3 space-y-2">
        {lastRetrainAt && (
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-1.5 text-xs text-gray-400">
              <RefreshCw size={11} />
              <span>Último retreinamento</span>
            </div>
            <span className="text-xs text-gray-300 font-mono">
              {new Date(lastRetrainAt).toLocaleDateString('pt-BR', {
                day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit',
              })}
            </span>
          </div>
        )}
        {nextScheduledRetrain && (
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-1.5 text-xs text-gray-400">
              <Clock size={11} />
              <span>Próximo retreinamento</span>
            </div>
            <span className="text-xs text-gray-300 font-mono">
              {new Date(nextScheduledRetrain).toLocaleDateString('pt-BR', {
                day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit',
              })}
            </span>
          </div>
        )}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-1.5 text-xs text-gray-400">
            <Clock size={11} />
            <span>Schedule Airflow</span>
          </div>
          <span className="text-xs text-gray-300 font-mono">Diário 02:00 UTC</span>
        </div>
      </div>
    </div>
  )
}

export default MLOpsPanel
