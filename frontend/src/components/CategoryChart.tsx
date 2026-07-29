import { useEffect, useRef } from 'react'
import * as echarts from 'echarts/core'
import { PieChart } from 'echarts/charts'
import { TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { EChartsCoreOption } from 'echarts/core'
import { ShieldCheck } from 'lucide-react'

interface CategoryChartProps { distribution?: Record<string, number> }

echarts.use([PieChart, TooltipComponent, CanvasRenderer])

export function CategoryChart({ distribution = {} }: CategoryChartProps) {
  const entries = Object.entries(distribution)
  const chartRef = useRef<HTMLDivElement>(null)
  const chartInstanceRef = useRef<ReturnType<typeof echarts.init> | null>(null)

  useEffect(() => {
    const element = chartRef.current
    if (!element) return
    const chart = echarts.init(element)
    chartInstanceRef.current = chart
    const observer = new ResizeObserver(() => chart.resize())
    observer.observe(element)
    return () => {
      observer.disconnect()
      chart.dispose()
      chartInstanceRef.current = null
    }
  }, [])

  useEffect(() => {
    const chart = chartInstanceRef.current
    if (!chart) return
    if (!entries.length) {
      chart.clear()
      return
    }
    const option: EChartsCoreOption = {
      tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
      color: ['#d1495b', '#00798c', '#edae49', '#30638e', '#6a994e', '#8d6a9f'],
      series: [{
        type: 'pie', radius: ['52%', '74%'], center: ['50%', '48%'],
        label: { formatter: '{b}\n{c} 条', color: '#334155', fontSize: 12 },
        itemStyle: { borderColor: '#ffffff', borderWidth: 3 },
        data: entries.map(([name, value]) => ({ name, value })),
      }],
    }
    chart.setOption(option, true)
  }, [distribution])

  return (
    <div style={{ position: 'relative', height: 280 }}>
      <div
        ref={chartRef}
        style={{ height: 280, visibility: entries.length ? 'visible' : 'hidden' }}
        role="img"
        aria-label="违规类别分布图"
      />
      {!entries.length && (
        <div className="chart-empty" style={{ position: 'absolute', inset: 0 }}>
          <ShieldCheck size={34} />
          <strong>暂无违规类别</strong>
          <span>完成审计后将在此展示风险分布</span>
        </div>
      )}
    </div>
  )
}
