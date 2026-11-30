import { Card } from '../components/ui/Card'

export default function Submit() {
  return (
    <section className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-6 py-16">
      <div className="space-y-2">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-google-blue">
          Coming soon
        </p>
        <h1 className="text-3xl font-semibold tracking-tight text-gray-900">Submit a flag</h1>
      </div>
      <Card className="p-6 sm:p-8">
        <p className="text-sm leading-relaxed text-gray-600">
          Flag submission, attempt accounting, and scoring are implemented in
          Phase 2. Authentication is already enforced for this route.
        </p>
      </Card>
    </section>
  )
}
