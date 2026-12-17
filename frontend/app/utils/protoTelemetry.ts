// PROTOTYPE —— 探针日志。原型的产出是可观察的事实，每条都记。
export interface ProtoEvent {
  at: number
  scope: 'a' | 'b' | 'page' | 'lab'
  event: string
  detail: Record<string, unknown>
}

let events: ProtoEvent[] | null = null

function store() {
  if (!events) events = reactive<ProtoEvent[]>([])
  return events
}

export function protoProbe(scope: ProtoEvent['scope'], event: string, detail: Record<string, unknown> = {}) {
  store().push({ at: Date.now(), scope, event, detail })

  console.log(`[PROTOTYPE ${scope}] ${event} ${JSON.stringify(detail)}`)
}

export function useProtoLog() {
  return store()
}

export function clearProtoLog() {
  store().splice(0, store().length)
}
