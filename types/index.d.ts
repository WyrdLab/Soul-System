/** What `init-status.py list --json` prints: tools/setup_list.py, render(). */
export type SoulView = {
  title: string
  fresh: boolean
  blocked: string
  top: string[]
  rows: {
    n: number
    key: string
    group: string
    name: string
    choices: { value: string; letter: string; label: string; help: string }[]
    shown: number | null
    note: string
    fixed: string
    /** Saving the choice shown sets off work, not only an answer. */
    work: boolean
  }[]
  always: [string, string][]
  also: string[]
  look: string[]
}

declare module 'claude-code' {
  interface PluginState {
    'soul-system': { view: SoulView; picks: Record<string, string> }
  }
}
