import { examplePrompts } from '../data/examples'

type ExampleBarProps = {
  onSelect: (text: string) => void
}

export function ExampleBar({ onSelect }: ExampleBarProps) {
  return (
    <section className="space-y-3">
      <div className="flex items-center justify-between gap-3">
        <p className="text-xs font-semibold uppercase tracking-[0.26em] text-zinc-400">Example Prompts</p>
        <span className="hidden text-xs text-zinc-500 sm:inline">Click to fill only</span>
      </div>
      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
        {examplePrompts.map((example) => (
          <button
            key={example.id}
            type="button"
            className="example-button"
            onClick={() => onSelect(example.text)}
          >
            <span className="font-mono text-[10px] uppercase tracking-[0.24em] text-zinc-500">{example.category}</span>
            <span className="mt-1 block text-left text-sm font-semibold text-zinc-100">{example.label}</span>
            <span className="mt-1 line-clamp-2 block text-left text-xs leading-5 text-zinc-400">{example.text}</span>
          </button>
        ))}
      </div>
    </section>
  )
}
