// The settings panel: what a typed /soul-init opens in Claude Code. It draws what
// `init-status.py list --json` says (tools/setup_list.py holds every word) and hands the picks to
// `init-status.py save`, which writes the plain answers; what needs the AI goes on as the same
// command, `/soul-init go key=value ...`.
//
// Wherever it cannot be drawn, it steps aside and the command runs as it always did, with the text
// list from the prompt hook: the phone under Remote Control, `claude -p`, a version before 2.1.337
// (`wait` came in 2.1.333, `placement: "full"` in 2.1.334, a scrolling part in 2.1.337), no Python,
// settings that cannot be read, or any error here. Versions that know no `modules` run the command
// hooks in hooks.json as before (tried 2026-12-23 on 2.1.200, 2.1.270, 2.1.286 and 2.1.290).
import type { Register } from 'claude-code'

import type { SoulView } from '../types'

const PANE = 'soul-settings'
const SINCE = [2, 1, 337]
const view = { plugin: 'soul-system', key: 'view' } as const
const picks = { plugin: 'soul-system', key: 'picks' } as const

const recentEnough = (version: string): boolean => {
  const have = version.split(/[.-]/).map(Number)
  for (const [i, want] of SINCE.entries()) {
    if ((have[i] ?? 0) !== want) return (have[i] ?? 0) > want
  }
  return true
}

export const register: Register = on => {
  on('command.run', { command: 'soul-system:soul-init' }, async ($, e, next) => {
    if (e.args.trim()) return next(e)
    // From the phone no panel is drawn, and whether a hook's message shows there is not known: the AI
    // prints the list, and its reply surely arrives.
    if (e.origin.kind !== 'composer') return next({ ...e, args: 'show' })
    if (!recentEnough((await $.session.version()).version)) return next(e)
    // On Windows `sh` is Git's and often not on PATH, and `python3` is often a placeholder that only
    // prints an advert; the first that answers with JSON is the one.
    const tool = `${$.plugin.root}/tools/init-status.py`
    const ways = [['sh', `${$.plugin.root}/tools/py.sh`, 'tools/init-status.py'], ['python3', tool], ['python', tool], ['py', '-3', tool]]
    const project = await $.session.root()
    let way: string[] | undefined
    let shown: SoulView | undefined
    for (const one of ways) {
      try {
        const ran = await $.process.run([...one, 'list', '--json', project])
        shown = JSON.parse(ran.stdout) as SoulView
        way = one
        break
      } catch {
        // not there, or not a Python: the next one
      }
    }
    if (!way || !shown || shown.blocked) return next(e)
    await $.state.set(view, shown)
    await $.state.set(picks, {})
    const opened = await $.ui.open({ id: PANE, title: 'Soul settings', focus: true, closeOnEscape: true, holdToasts: true, placement: 'full', rows: 46, wait: true })
    if (!opened.isPlaced) {
      await $.ui.close({ id: PANE })
      return next(e)
    }
    const picked = opened.value as Record<string, string> | undefined
    if (!picked) return { text: 'Soul settings closed. Nothing was changed.' }
    const pairs = Object.entries(picked).map(([key, value]) => `${key}=${value}`)
    const ran = await $.process.run([...way, 'save', project, ...pairs])
    if (ran.exitCode !== 0) return { text: `Nothing was saved. ${ran.stderr.trim()}` }
    const { said, go } = JSON.parse(ran.stdout) as { said: string[]; go: string | null }
    if (go && said.length > 0) void $.ui.toast(`Saved. ${said.join(' · ')}`)
    if (go) return next({ ...e, args: go })
    return { text: said.length > 0 ? `Saved. ${said.join(' · ')}` : 'Saved. The settings are as they were.' }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e, next) => {
    const { value: shown } = await $.state.get(view)
    if (!shown) return next(e)
    const { value: picked = {} } = await $.state.get(picks)
    const { Box, Text, Button } = $.ui.resolve(e)
    const at = (row: SoulView['rows'][number]) => {
      const i = row.choices.findIndex(choice => choice.value === picked[row.key])
      return i >= 0 ? i : row.shown
    }
    const isChanged = (row: SoulView['rows'][number]) => at(row) !== row.shown
    const missing = shown.rows.find(row => !row.fixed && at(row) === null && row.key === 'record')
    const changes = shown.rows.filter(isChanged).length
    const also = shown.rows.filter(row => row.work && !isChanged(row)).map(row => row.name.toLowerCase())
    const groups = [['notes', 'NOTES'], ['safety', 'SAFETY'], ['project', 'PROJECT']]
    return (
      <Box flexDirection="column" paddingX={1}>
        <Text>
          <Text bold>Soul settings</Text>
          <Text dimColor>{`  ${shown.title} · nothing is written until you save (s)`}</Text>
        </Text>
        {shown.top.map(line => (
          <Text key={line} color="yellow">{line}</Text>
        ))}
        <Box flexDirection="column" overflowY="scroll">
          {groups.map(([group, title]) => (
            <Box key={title} flexDirection="column" marginTop={1}>
              <Text bold dimColor>{title}</Text>
              {shown.rows.filter(row => row.group === group).map(row => {
                const i = at(row)
                const help = i === null ? '' : row.choices[i]?.help
                // the note is about what was picked before; a new pick is explained by its own line
                const says = row.fixed || [help, isChanged(row) ? '' : row.note].filter(Boolean).join(' ')
                return (
                  <Box key={row.key} flexDirection="column">
                    <Box flexDirection="row">
                      <Box width={25} flexShrink={0}>
                        <Text bold>{row.name}</Text>
                      </Box>
                      {!row.fixed && (
                        <Box flexDirection="row" flexWrap="wrap" columnGap={1}>
                          {row.choices.map((choice, n) => (
                            <Button
                              key={`${row.key}-${choice.value}`}
                              label={`${n === i ? '●' : '○'} ${choice.label}`}
                              variant={n === i ? 'primary' : 'secondary'}
                              dimColor={n !== i}
                              onPress={async () => {
                                const { value: now = {} } = await $.state.get(picks)
                                await $.state.set(picks, { ...now, [row.key]: choice.value })
                              }}
                            />
                          ))}
                          {isChanged(row) && <Text color="yellow">changed</Text>}
                          {i === null && !row.note && <Text color="yellow">your choice</Text>}
                        </Box>
                      )}
                    </Box>
                    <Box flexDirection="column" paddingLeft={2}>
                      {(says ? [says] : row.choices.map(choice => `${choice.label}: ${choice.help}`)).map(line => (
                        <Text key={line} dimColor>{line}</Text>
                      ))}
                    </Box>
                  </Box>
                )
              })}
            </Box>
          ))}
          <Box flexDirection="column" marginTop={1}>
            <Text bold dimColor>ALWAYS ON</Text>
            {shown.always.map(([name, what]) => (
              <Text key={name}>{`✓ ${name}: `}<Text dimColor>{what}</Text></Text>
            ))}
          </Box>
          {shown.also.length + shown.look.length > 0 && (
            <Box flexDirection="column" marginTop={1}>
              {shown.also.map(line => (
                <Text key={line}>{line}</Text>
              ))}
              {shown.look.map(line => (
                <Text key={line} color="yellow">{`⚠ ${line}`}</Text>
              ))}
            </Box>
          )}
        </Box>
        {!shown.fresh && also.length > 0 && <Text color="yellow">{`Saving also carries out: ${also.join(', ')}`}</Text>}
        <Box flexDirection="row" gap={2} marginTop={1}>
          {missing ? (
            <Text color="yellow">{`Pick ${missing.name.toLowerCase()} first`}</Text>
          ) : (
            <Button
              key="save"
              hotkey="s"
              variant="primary"
              label={changes > 0 ? `Save ${changes} change${changes > 1 ? 's' : ''}` : shown.fresh ? 'Set up Soul like this' : 'Save'}
              onPress={async () => {
                const { value: now = {} } = await $.state.get(picks)
                await $.ui.close({ id: PANE, value: now })
              }}
            />
          )}
          <Button key="cancel" role="dismiss" label="Cancel" onPress={() => $.ui.close({ id: PANE })} />
        </Box>
      </Box>
    )
  })
}
