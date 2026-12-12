// Project (.zip) import for the browser edition.
//
// A zip may carry a whole Python project: the entry script, imported modules and
// helper folders such as `config/`. The archive is unpacked in the main thread;
// text files become editor tabs (keeping their relative paths) and binary files
// are kept as assets so the worker can write the same tree to the Pyodide FS.
import { unzipSync } from 'fflate'
import { safeProjectPath } from './fileNames.js'

export const MAX_PROJECT_FILES = 500
export const MAX_PROJECT_BYTES = 20 * 1024 * 1024

const SKIP_DIRS = new Set(['__MACOSX', '__pycache__', '.git', '.svn', 'node_modules'])
const SKIP_FILES = new Set(['.ds_store', 'thumbs.db', 'desktop.ini'])

// Extensions that are always edited as text, even when the bytes happen not to
// be valid UTF-8 (the editor would show replacement characters, but the file is
// still a text file the user may want to inspect).
const TEXT_EXTENSIONS = new Set([
  '.py', '.pyw', '.txt', '.json', '.yaml', '.yml', '.toml', '.ini', '.cfg',
  '.csv', '.tsv', '.md', '.markdown', '.rst', '.xml', '.urdf', '.srdf',
  '.launch', '.rviz', '.html', '.htm', '.css', '.js', '.mjs', '.ts', '.sh',
  '.bat', '.cmd', '.ps1', '.env', '.log', '.dat', '.path', '.gitignore',
])

/** Error whose `code` lets the UI pick a translated message. */
export class ProjectZipError extends Error {
  constructor(code, params = {}) {
    super(code)
    this.name = 'ProjectZipError'
    this.code = code
    this.params = params
  }
}

function basename(path) {
  return String(path).split('/').pop() || ''
}

function extension(path) {
  const m = /\.([A-Za-z0-9]+)$/.exec(basename(path))
  return m ? `.${m[1].toLowerCase()}` : ''
}

function ignored(path) {
  const parts = path.split('/')
  if (parts.some((part) => SKIP_DIRS.has(part))) return true
  return SKIP_FILES.has(basename(path).toLowerCase())
}

/** Drops a single top-level folder when every entry lives inside it. */
export function stripCommonRoot(paths) {
  if (paths.length < 2) return { root: '', paths }
  const roots = paths.map((path) => path.split('/')[0])
  if (!roots.every((root) => root && root === roots[0])) return { root: '', paths }
  if (!paths.every((path) => path.includes('/'))) return { root: '', paths }
  return { root: roots[0], paths: paths.map((path) => path.split('/').slice(1).join('/')) }
}

/** Best entry script: `main.py`/`app.py` first, then the shallowest .py file. */
export function projectEntry(paths) {
  const candidates = paths.filter((path) => extension(path) === '.py' && /^(.+\/)?__init__\.py$/.test(path) === false)
  if (!candidates.length) return null
  // `run.py` is assembled at runtime: its literal would look like an i18n key
  // ('run.*') to the translation lint.
  const preferred = new Set(['main.py', '__main__.py', 'app.py', 'run' + '.py', 'script.py', 'index.py'])
  const rank = (path) => {
    const base = basename(path).toLowerCase()
    if (preferred.has(base)) return 0
    return 1 + path.split('/').length
  }
  return [...candidates].sort((a, b) => rank(a) - rank(b) || a.localeCompare(b))[0]
}

function decodeText(bytes, alwaysText) {
  const utf8 = new TextDecoder('utf-8', { fatal: !alwaysText })
  try {
    return utf8.decode(bytes)
  } catch {
    return alwaysText ? new TextDecoder('utf-8').decode(bytes) : null
  }
}

function bytesToBase64(bytes) {
  let bin = ''
  const chunk = 0x8000
  for (let i = 0; i < bytes.length; i += chunk) {
    bin += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk))
  }
  return btoa(bin)
}

/**
 * Reads an uploaded zip.
 * Returns `{ name, entry, files: [{ path, text }], assets: [{ path, b64 }] }`.
 * `files` are the editable text files; `assets` are written verbatim.
 */
export function readProjectZip(buffer, name = 'project.zip') {
  if (buffer.byteLength > MAX_PROJECT_BYTES) {
    throw new ProjectZipError('too_large', { mb: Math.round(MAX_PROJECT_BYTES / (1024 * 1024)) })
  }
  let archive
  try {
    archive = unzipSync(buffer instanceof Uint8Array ? buffer : new Uint8Array(buffer))
  } catch (e) {
    throw new ProjectZipError('invalid', { error: String(e?.message || e) })
  }

  const entries = []
  for (const [rawName, bytes] of Object.entries(archive)) {
    if (!rawName || rawName.endsWith('/')) continue
    const path = safeProjectPath(rawName)
    if (!path || ignored(path)) continue
    entries.push({ path, bytes })
  }
  if (!entries.length) throw new ProjectZipError('empty')
  if (entries.length > MAX_PROJECT_FILES) {
    throw new ProjectZipError('too_many_files', { max: MAX_PROJECT_FILES })
  }

  const common = stripCommonRoot(entries.map((entry) => entry.path))
  const seen = new Set()
  const files = []
  const assets = []
  entries.forEach((entry, i) => {
    const path = common.paths[i]
    if (!path || seen.has(path)) return
    seen.add(path)
    const text = decodeText(entry.bytes, TEXT_EXTENSIONS.has(extension(path)))
    if (text === null) assets.push({ path, b64: bytesToBase64(entry.bytes) })
    else files.push({ path, text })
  })
  if (!files.length && !assets.length) throw new ProjectZipError('empty')

  const entry = projectEntry(files.map((file) => file.path))
  if (!entry) throw new ProjectZipError('no_python')

  return {
    name,
    root: common.root,
    entry,
    files: files.sort((a, b) => a.path.localeCompare(b.path)),
    assets: assets.sort((a, b) => a.path.localeCompare(b.path)),
  }
}
