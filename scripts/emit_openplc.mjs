// Node 24. Only load the pinned editor's dependency-free TypeScript LD walker.
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { registerHooks } from 'node:module'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'

const source = pathToFileURL(resolve(process.argv[2], 'src') + '/')
const files = JSON.parse(readFileSync(new URL('./editor-sources.json', import.meta.url))).files
const permitted = new Map()
for (const [path, expected] of Object.entries(files)) {
  const url = new URL(path, source)
  const code = readFileSync(url)
  if (createHash('sha256').update(code).digest('hex') !== expected) throw Error(path)
  permitted.set(url.href, code.toString('utf8'))
}

registerHooks({
  resolve(id, context) {
    // Import just these two upstream named exports, without loading the UI barrel.
    if (id === '@root/middleware/shared/utils/ladder-layout') id += '/sink-order'
    const url = id.startsWith('@root/') ? new URL(id.slice(6) + '.ts', source)
      : new URL(id + '.ts', context.parentURL)
    if (!permitted.has(url.href)) throw Error('Unexpected dependency ' + id)
    return { url: url.href, shortCircuit: true }
  },
  load(url) {
    if (!permitted.has(url)) throw Error('Not pinned ' + url)
    return { shortCircuit: true, format: 'module-typescript', source: permitted.get(url) }
  }
})

const { emitLdBody } = await import('@root/backend/shared/transpilers/st-transpiler/walker/ld')
const outputs = {}
for (const [hash, text] of Object.entries(JSON.parse(readFileSync(0, 'utf8')))) {
  const body = JSON.parse(text.slice(text.indexOf('{'), text.lastIndexOf('}') + 1))
  const result = emitLdBody(body)
  if (result.warnings.length || result.syntheticVars.length || !result.bodySt.trim()) throw Error(hash)
  outputs[hash] = result.bodySt
}
process.stdout.write(JSON.stringify(outputs))
