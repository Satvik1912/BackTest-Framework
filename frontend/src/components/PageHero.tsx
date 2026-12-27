import { ReactNode } from "react"

export default function PageHero({ title, subtitle, action, children }: {
  title: string
  subtitle: string
  action?: ReactNode
  children?: ReactNode
}) {
  return (
    <section className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-slate-950 via-indigo-950 to-violet-950 text-white p-6 sm:p-8 mb-6 shadow-xl shadow-indigo-950/20 animate-fade-up">
      <div aria-hidden className="absolute -top-24 right-0 h-72 w-72 rounded-full bg-violet-500/30 blur-3xl animate-drift" />
      <div aria-hidden className="absolute -bottom-32 left-1/4 h-72 w-72 rounded-full bg-sky-500/20 blur-3xl animate-drift [animation-delay:-7s]" />
      <div className="relative">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight">{title}</h1>
            <p className="text-sm text-indigo-100/80 mt-1.5 max-w-xl">{subtitle}</p>
          </div>
          {action}
        </div>
        {children}
      </div>
    </section>
  )
}
