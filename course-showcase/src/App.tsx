import { DemoLab } from './components/DemoLab'
import { GeometricBackground } from './components/GeometricBackground'
import { Hero } from './components/Hero'
import { MethodNote } from './components/MethodNote'

export default function App() {
  return (
    <div className="min-h-screen overflow-hidden bg-paper text-ink">
      <GeometricBackground />
      <main className="relative z-10 mx-auto flex min-h-screen w-full max-w-7xl flex-col px-4 py-6 sm:px-6 lg:px-8 lg:py-10">
        <Hero />
        <DemoLab />
        <MethodNote />
      </main>
    </div>
  )
}
