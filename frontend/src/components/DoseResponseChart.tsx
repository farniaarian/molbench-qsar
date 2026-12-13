import type { IC50EstimateResult } from '../api/client'

interface DoseResponseChartProps {
  results: IC50EstimateResult[]
}

const SERIES_COLORS = ['#0D7A5F', '#1D5B93', '#C87A19', '#9E3647', '#4B5563', '#0F766E']

const X_TICKS: Array<{ log10Nm: number; label: string }> = [
  { log10Nm: -1, label: '0.1 nM' },
  { log10Nm: 0, label: '1 nM' },
  { log10Nm: 1, label: '10 nM' },
  { log10Nm: 2, label: '100 nM' },
  { log10Nm: 3, label: '1 µM' },
  { log10Nm: 4, label: '10 µM' },
  { log10Nm: 5, label: '100 µM' },
  { log10Nm: 6, label: '1 mM' },
  { log10Nm: 7, label: '10 mM' },
]

export function formatConc(ic50Nm: number): string {
  if (ic50Nm >= 1_000_000) return `${(ic50Nm / 1_000_000).toFixed(2)} mM`
  if (ic50Nm >= 1_000) return `${(ic50Nm / 1_000).toFixed(2)} µM`
  if (ic50Nm >= 1) return `${ic50Nm.toFixed(1)} nM`
  return `${ic50Nm.toFixed(3)} nM`
}

/**
 * Publication-style native SVG Hill-Langmuir dose-response plot overlaying
 * simulated % enzyme inhibition curves with shaded 95% confidence bands.
 */
export function DoseResponseChart({ results }: DoseResponseChartProps) {
  if (results.length === 0) return null

  const width = 760
  const height = 340
  const pad = { top: 24, right: 24, bottom: 52, left: 58 }
  const plotW = width - pad.left - pad.right
  const plotH = height - pad.top - pad.bottom

  const xMin = -1
  const xMax = 7
  const xScale = (logC: number) => pad.left + ((logC - xMin) / (xMax - xMin)) * plotW
  const yScale = (pct: number) => pad.top + ((100 - pct) / 100) * plotH

  return (
    <div className="rounded-xl border border-[#E4E6E1] bg-white p-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-[#14171A]">
            Simulated Hill–Langmuir Dose–Response Curves (95% Confidence Bands)
          </h3>
          <p className="text-xs text-[#5A636E]">
            In-silico inhibition profiles (% inhibition vs. concentration, Hill slope h = 1.0) showing the 50% IC50 intercept for each compound.
          </p>
        </div>
      </div>

      <div className="overflow-x-auto">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          role="img"
          aria-label="Simulated dose-response inhibition curves with 95% confidence bands"
          className="h-auto w-full min-w-[540px]"
        >
          {/* Plot background */}
          <rect x={pad.left} y={pad.top} width={plotW} height={plotH} fill="#FAFAF8" stroke="#E4E6E1" strokeWidth="1" />

          {/* Horizontal grid lines */}
          {[0, 25, 50, 75, 100].map((pct) => {
            const y = yScale(pct)
            const isMid = pct === 50
            return (
              <g key={pct}>
                <line
                  x1={pad.left}
                  x2={pad.left + plotW}
                  y1={y}
                  y2={y}
                  stroke={isMid ? '#9CA3AF' : '#ECEEE9'}
                  strokeWidth={isMid ? 1.25 : 1}
                  strokeDasharray={isMid ? '5 4' : undefined}
                />
                <text
                  x={pad.left - 10}
                  y={y + 4}
                  textAnchor="end"
                  className="fill-[#5A636E] font-mono text-[10px]"
                >
                  {pct}%
                </text>
              </g>
            )
          })}

          {/* 50% IC50 label */}
          <text
            x={pad.left + 8}
            y={yScale(50) - 6}
            className="fill-[#4B5563] font-mono text-[10px] font-medium"
          >
            IC50 (50% Inhibition)
          </text>

          {/* Vertical concentration ticks */}
          {X_TICKS.map((tick) => {
            const x = xScale(tick.log10Nm)
            return (
              <g key={tick.log10Nm}>
                <line x1={x} x2={x} y1={pad.top} y2={pad.top + plotH} stroke="#ECEEE9" strokeWidth="1" />
                <line x1={x} x2={x} y1={pad.top + plotH} y2={pad.top + plotH + 5} stroke="#9CA3AF" strokeWidth="1" />
                <text
                  x={x}
                  y={pad.top + plotH + 18}
                  textAnchor="middle"
                  className="fill-[#5A636E] font-mono text-[10px]"
                >
                  {tick.label}
                </text>
              </g>
            )
          })}

          {/* Axis labels */}
          <text
            x={pad.left + plotW / 2}
            y={height - 10}
            textAnchor="middle"
            className="fill-[#374151] text-[11px] font-medium"
          >
            Inhibitor Concentration (log scale)
          </text>
          <text
            x={16}
            y={pad.top + plotH / 2}
            textAnchor="middle"
            transform={`rotate(-90 16 ${pad.top + plotH / 2})`}
            className="fill-[#374151] text-[11px] font-medium"
          >
            Predicted Enzyme Inhibition (%)
          </text>

          {/* Shaded 95% CI bands + Hill curves + IC50 intercept dots */}
          {results.map((item, idx) => {
            const color = SERIES_COLORS[idx % SERIES_COLORS.length]
            const pts = item.dose_response_curve
            if (!pts.length) return null

            const linePath = pts
              .map((p, i) => `${i === 0 ? 'M' : 'L'} ${xScale(p.log10_conc_nm).toFixed(1)} ${yScale(p.inhibition_pct).toFixed(1)}`)
              .join(' ')

            const upperPts = pts.map((p) => `${xScale(p.log10_conc_nm).toFixed(1)},${yScale(p.ci_high_pct).toFixed(1)}`)
            const lowerPts = [...pts]
              .reverse()
              .map((p) => `${xScale(p.log10_conc_nm).toFixed(1)},${yScale(p.ci_low_pct).toFixed(1)}`)
            const bandPolygon = [...upperPts, ...lowerPts].join(' ')

            const logIc50 = Math.log10(Math.max(item.consensus_ic50_nm, 1e-3))
            const clampedLogIc50 = Math.min(Math.max(logIc50, xMin), xMax)
            const cx = xScale(clampedLogIc50)
            const cy = yScale(50)

            return (
              <g key={`${item.canonical_smiles}-${idx}`}>
                <polygon points={bandPolygon} fill={color} fillOpacity={0.11} />
                <path
                  d={linePath}
                  fill="none"
                  stroke={color}
                  strokeWidth={item.is_reference ? 2.6 : 2.1}
                  strokeDasharray={item.is_reference ? undefined : '0'}
                />
                {logIc50 >= xMin && logIc50 <= xMax && (
                  <>
                    <line
                      x1={cx}
                      x2={cx}
                      y1={cy}
                      y2={pad.top + plotH}
                      stroke={color}
                      strokeWidth="1"
                      strokeDasharray="3 3"
                      strokeOpacity="0.65"
                    />
                    <circle cx={cx} cy={cy} r={4.2} fill={color} stroke="#FFFFFF" strokeWidth="1.5" />
                  </>
                )}
              </g>
            )
          })}
        </svg>
      </div>

      {/* Legend */}
      <div className="mt-3 flex flex-wrap gap-3 border-t border-[#EAECE7] pt-3">
        {results.map((item, idx) => {
          const color = SERIES_COLORS[idx % SERIES_COLORS.length]
          return (
            <div
              key={`${item.canonical_smiles}-legend-${idx}`}
              className="inline-flex items-center gap-2 rounded-md border border-[#EAECE7] bg-[#FAFAF8] px-2.5 py-1 text-xs"
            >
              <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: color }} />
              <span className="font-medium text-[#14171A]">
                {item.compound_name || `Compound #${idx + 1}`}
                {item.is_reference ? ' (Reference)' : ''}
              </span>
              <span className="font-mono text-[11px] tabular-nums text-[#5A636E]">
                IC50 ≈ {formatConc(item.consensus_ic50_nm)}
              </span>
            </div>
          )
        })}
      </div>
    </div>
  )
}
