import { CircleHelp, Server } from 'lucide-react'
import type { SystemInfo } from '../types'

interface HeaderProps {
  system: SystemInfo | null
}

export function Header({ system }: HeaderProps) {
  const modeLabels: Record<string, string> = {
    demo: '演示检测器',
    llm: 'DeepSeek 真实检测',
    task1: 'BERT + LLM',
  }
  const modeLabel = system ? (modeLabels[system.detector_mode] || system.detector_mode) : '服务连接中'
  return (
    <header className="topbar">
      <div>
        <h1>文本价值安全审计控制台</h1>
        <p>批量识别、风险细分类与可追溯报告</p>
      </div>
      <div className="status-actions">
        <span className={`mode-badge ${system?.is_demo ? 'demo' : 'real'}`}>
          <Server size={15} /> {modeLabel}
        </span>
        <button className="icon-button" title="接口文档" onClick={() => window.open('http://127.0.0.1:8000/docs', '_blank')}>
          <CircleHelp size={19} />
        </button>
      </div>
    </header>
  )
}
