import { FileClock, FileSearch, LayoutDashboard, ShieldCheck, UserCheck } from 'lucide-react'

const nav = [
  { id: 'overview', label: '审计总览', icon: LayoutDashboard },
  { id: 'workspace', label: '发起审计', icon: FileSearch },
  { id: 'results', label: '结果明细', icon: ShieldCheck },
  { id: 'reviews', label: '人工复核', icon: UserCheck },
  { id: 'history', label: '历史任务', icon: FileClock },
]

export function Sidebar() {
  const jump = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' })

  return (
    <aside className="sidebar">
      <div className="brand">
        <span className="brand-mark"><ShieldCheck size={22} /></span>
        <span><strong>ValueGuard</strong><small>价值安全审计</small></span>
      </div>
      <nav aria-label="主导航">
        {nav.map(({ id, label, icon: Icon }, index) => (
          <button className={index === 0 ? 'nav-item active' : 'nav-item'} key={id} onClick={() => jump(id)}>
            <Icon size={18} />
            <span>{label}</span>
          </button>
        ))}
      </nav>
      <div className="sidebar-foot">
        <span>Human-in-the-loop auditing</span>
        <small>ValueGuard v1.1.0</small>
      </div>
    </aside>
  )
}
