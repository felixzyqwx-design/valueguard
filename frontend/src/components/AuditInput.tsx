import { useRef, useState } from 'react'
import { FileText, Play, UploadCloud, X } from 'lucide-react'

interface AuditInputProps {
  loading: boolean
  maxUploadMb?: number
  onText: (text: string) => Promise<void>
  onFile: (file: File) => Promise<void>
}

export function AuditInput({ loading, maxUploadMb = 10, onText, onFile }: AuditInputProps) {
  const [mode, setMode] = useState<'file' | 'text'>('file')
  const [text, setText] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  const chooseFile = (candidate?: File) => {
    if (candidate) setFile(candidate)
  }

  return (
    <section className="panel audit-input" id="workspace">
      <div className="section-heading">
        <div><span className="step">01</span><div><h2>发起审计</h2><p>选择批量文件或输入单条中文文本</p></div></div>
        <div className="segmented" role="tablist">
          <button role="tab" aria-selected={mode === 'file'} className={mode === 'file' ? 'selected' : ''} onClick={() => setMode('file')}><UploadCloud size={16} />文件审计</button>
          <button role="tab" aria-selected={mode === 'text'} className={mode === 'text' ? 'selected' : ''} onClick={() => setMode('text')}><FileText size={16} />单条检测</button>
        </div>
      </div>

      {mode === 'file' ? (
        <div
          className="drop-zone"
          onDragOver={(event) => event.preventDefault()}
          onDrop={(event) => { event.preventDefault(); chooseFile(event.dataTransfer.files[0]) }}
        >
          <input ref={inputRef} type="file" accept=".csv,.txt" hidden onChange={(event) => chooseFile(event.target.files?.[0])} />
          {file ? (
            <div className="selected-file">
              <FileText size={28} />
              <span><strong>{file.name}</strong><small>{(file.size / 1024).toFixed(1)} KB</small></span>
              <button className="icon-button" title="移除文件" onClick={() => setFile(null)}><X size={18} /></button>
            </div>
          ) : (
            <>
              <UploadCloud size={34} />
              <strong>拖放 CSV / TXT 文件到这里</strong>
              <span>支持 UTF-8 编码，最大 {maxUploadMb} MB</span>
              <button className="secondary-button" onClick={() => inputRef.current?.click()}>选择文件</button>
            </>
          )}
          <button className="primary-button run-button" disabled={!file || loading} onClick={() => file && onFile(file)}>
            <Play size={17} fill="currentColor" />{loading ? '审计执行中' : '开始批量审计'}
          </button>
        </div>
      ) : (
        <div className="text-audit">
          <textarea value={text} maxLength={20000} onChange={(event) => setText(event.target.value)} placeholder="输入需要检测的中文文本…" />
          <div className="text-actions"><span>{text.length} / 20000</span><button className="primary-button" disabled={!text.trim() || loading} onClick={() => onText(text)}><Play size={17} fill="currentColor" />{loading ? '检测中' : '开始检测'}</button></div>
        </div>
      )}
    </section>
  )
}
