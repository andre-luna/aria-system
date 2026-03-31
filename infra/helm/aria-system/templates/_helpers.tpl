{{/*
ARIA System — Helm Chart Helpers
*/}}

{{/* Expand the name of the chart */}}
{{- define "aria-system.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/* Create a default fully qualified app name */}}
{{- define "aria-system.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- if contains $name .Release.Name }}
{{- .Release.Name | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}
{{- end }}

{{/* Create chart label */}}
{{- define "aria-system.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/* Common labels */}}
{{- define "aria-system.labels" -}}
helm.sh/chart: {{ include "aria-system.chart" . }}
{{ include "aria-system.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/part-of: aria-system
environment: {{ .Values.global.environment }}
{{- end }}

{{/* Selector labels */}}
{{- define "aria-system.selectorLabels" -}}
app.kubernetes.io/name: {{ include "aria-system.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/* Backend service name */}}
{{- define "aria-system.backendServiceName" -}}
{{ include "aria-system.fullname" . }}-backend
{{- end }}

{{/* Frontend service name */}}
{{- define "aria-system.frontendServiceName" -}}
{{ include "aria-system.fullname" . }}-frontend
{{- end }}

{{/* Database URL helper */}}
{{- define "aria-system.databaseUrl" -}}
postgresql://{{ .Values.postgresql.auth.username }}:$(DATABASE_PASSWORD)@{{ include "aria-system.fullname" . }}-postgresql:5432/{{ .Values.postgresql.auth.database }}
{{- end }}

{{/* Kafka bootstrap servers */}}
{{- define "aria-system.kafkaBootstrapServers" -}}
{{ include "aria-system.fullname" . }}-kafka:9092
{{- end }}

{{/* MLflow tracking URI */}}
{{- define "aria-system.mlflowTrackingUri" -}}
http://{{ include "aria-system.fullname" . }}-mlflow:5000
{{- end }}
