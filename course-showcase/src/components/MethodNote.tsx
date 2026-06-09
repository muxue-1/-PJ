import { LockKeyhole, ServerOff } from 'lucide-react'

export function MethodNote() {
  return (
    <footer className="mt-5 grid gap-3 pb-2 sm:grid-cols-2 lg:grid-cols-3">
      <div className="note-card">
        <LockKeyhole className="h-4 w-4" />
        <span>No API Key / 无密钥输入</span>
      </div>
      <div className="note-card">
        <ServerOff className="h-4 w-4" />
        <span>No Backend / 不连接后端</span>
      </div>
      <div className="note-card sm:col-span-2 lg:col-span-1">
        <span className="font-mono text-xs uppercase tracking-[0.22em]">Method Note</span>
        <span>本 Demo 为本地规则原型，不替代人工伦理审查或专业意见。</span>
      </div>
    </footer>
  )
}
