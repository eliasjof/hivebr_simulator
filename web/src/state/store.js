import { reactive, shallowRef, markRaw, ref, watch, computed } from 'vue'
import { SimClient } from '../runtime/client.js'
import { getCatalog, DEFAULT_EXAMPLE_ID, DEMO_EXAMPLE_ID } from '../examples/catalog.js'
import { t, tOr, locale, fmtNum } from '../i18n/index.js'
import { fileExtension, isPythonFile, normalizeFileName, safeProjectPath } from '../utils/fileNames.js'
import { readProjectZip, writeProjectZip, ProjectZipError, MAX_PROJECT_BYTES } from '../utils/project.js'
import { defaultFigureStyle } from '../utils/figureStyle.js'
import { learning, completeActivity, progressData, importProgressData } from '../learning/progress.js'
import { student, ensureStudent, applyStudent } from '../learning/identity.js'
import { activityById, trackById, ACTIVITIES, finalActivityForLevel } from '../learning/curriculum.js'
import { evaluateActivity, starsFor } from '../learning/validate.js'
import { buildLearningReport, updateReportIdentification } from '../learning/report.js'
import { isSessionUnlocked } from '../learning/teacher.js'

export { fileExtension, isPythonFile, normalizeFileName }

const LS = {
  windows: 'hivebr.web.windows.v1',
  prefs: 'hivebr.web.prefs.v1',
  code: 'hivebr.web.code.v1',
  baseline: 'hivebr.web.baseline.v1',
  tabs: 'hivebr.web.tabs.v1',
  project: 'hivebr.web.project.v1',
  reports: 'hivebr.web.reports.v1',
  openReports: 'hivebr.web.open_reports.v1',
  clientConfig: 'hivebr.web.client_config.v1',
}
function lsGet(key, fallback) {
  try { const v = localStorage.getItem(key); return v ? JSON.parse(v) : fallback } catch { return fallback }
}
// Depois de limpar os dados do site nada pode ser gravado de volta (layout,
// abas, traduções…) antes do recarregamento.
let siteDataClearing = false
function lsSet(key, value) {
  if (siteDataClearing) return
  try { localStorage.setItem(key, JSON.stringify(value)) } catch { /* cota cheia */ }
}

export const WINDOW_DEFS = {
  params: { titleKey: 'win.params', shortcut: 'P', icon: 'sliders', minW: 280, minH: 200, w: 340, h: 560 },
  plots: { titleKey: 'win.plots', shortcut: 'G', icon: 'chart', minW: 360, minH: 260, w: 780, h: 640 },
  map: { titleKey: 'win.map', shortcut: 'K', icon: 'map', minW: 300, minH: 240, w: 360, h: 580 },
  robots: { titleKey: 'win.robots', shortcut: 'B', icon: 'robot', minW: 260, minH: 200, w: 320, h: 480 },
}

// Alturas reais das barras vêm dos tokens CSS (nada de constantes mágicas).
function cssPx(name, fallback) {
  const v = parseFloat(getComputedStyle(document.documentElement).getPropertyValue(name))
  return Number.isFinite(v) ? v : fallback
}
export const menubarH = () => cssPx('--menubar-h', 38)
export const chromeTop = () => menubarH() + cssPx('--toolbar-h', 40)
export const chromeBottom = () => cssPx('--status-h', 24)
const zBase = () => cssPx('--z-float', 100)
const zCeil = () => cssPx('--z-banner', 6000) - 1
const VISIBLE_SIDE = 160 // px da janela que sempre ficam visíveis nas laterais
const KEEP_BELOW = 40    // px da barra de título que sempre ficam acima da borda inferior

function viewport() {
  return { vw: window.innerWidth, vh: window.innerHeight }
}

/** Posição inicial: ancorada à direita, abaixo das barras, em cascata de 16 px (k = ordem mod 5). */
export function defaultGeometry(id, order = 0) {
  const { vw, vh } = viewport()
  const def = WINDOW_DEFS[id] || { w: 420, h: 360 }
  const top = chromeTop()
  const avail = Math.max(240, vh - top - chromeBottom())
  if (vw < 900) {
    const off = Math.min(order * 14, 60)
    return { x: 8 + off, y: top + off, w: vw - 16 - off, h: Math.round(avail * 0.7) }
  }
  const k = order % 5
  const w = Math.min(def.w, vw - 40)
  return { x: Math.max(8, vw - w - 20 - 16 * k), y: top + 6 + 16 * k, w, h: Math.min(def.h, avail) }
}

const savedWin = lsGet(LS.windows, {})
let zCounter = zBase()
export const windows = reactive({})
Object.keys(WINDOW_DEFS).forEach((id, i) => {
  const s = savedWin[id] || {}
  const g = defaultGeometry(id, i)
  windows[id] = {
    open: s.open ?? false,
    minimized: !!s.minimized,
    maximized: !!s.maximized,
    x: s.x ?? g.x, y: s.y ?? g.y, w: s.w ?? g.w, h: s.h ?? g.h,
    z: ++zCounter,
  }
})
function persistWindows() {
  const out = {}
  for (const [id, w] of Object.entries(windows)) {
    out[id] = { open: w.open, minimized: w.minimized, maximized: w.maximized, x: w.x, y: w.y, w: w.w, h: w.h }
  }
  lsSet(LS.windows, out)
}
let winTimer = null
function schedulePersist() { clearTimeout(winTimer); winTimer = setTimeout(persistWindows, 250) }
window.addEventListener('pagehide', persistWindows)

const prefs = lsGet(LS.prefs, {})
const initialTheme = prefs.theme || 'light'

// Detecção do formato do aparelho. "phone" é o layout de uma coluna; "compact"
// cobre tablets e janelas estreitas; "desktop" mantém o IDE completo.
const coarseQuery = typeof window !== 'undefined' && window.matchMedia ? window.matchMedia('(pointer: coarse)') : null
function deviceForm(vw = window.innerWidth) {
  if (vw < 700) return 'phone'
  if (vw < 1100 || coarseQuery?.matches) return 'compact'
  return 'desktop'
}
const initialForm = deviceForm()

const defaultExample = getCatalog(locale.value).find((e) => e.id === DEFAULT_EXAMPLE_ID)
let tabsInit = lsGet(LS.tabs, null)
if (!tabsInit || !Array.isArray(tabsInit.tabs) || !tabsInit.tabs.length) {
  const legacy = localStorage.getItem(LS.code) != null ? lsGet(LS.code, '') : (defaultExample?.source ?? '')
  const base = localStorage.getItem(LS.baseline) != null ? lsGet(LS.baseline, '') : (defaultExample?.source ?? '')
  tabsInit = { activeId: 't1', tabs: [{ id: 't1', name: defaultExample ? defaultExample.filename : t('script.default_name'), code: legacy, baseline: base }] }
}
// Abas fechadas continuam salvas (open: false) e podem ser reabertas.
tabsInit.tabs.forEach((t) => { if (t.open === undefined) t.open = true })
if (!tabsInit.tabs.some((t) => t.id === tabsInit.activeId && t.open !== false)) {
  const firstOpen = tabsInit.tabs.find((t) => t.open !== false)
  tabsInit.activeId = firstOpen ? firstOpen.id : null
}
const activeInit = tabsInit.tabs.find((t) => t.id === tabsInit.activeId)
  || { name: t('script.default_name'), code: '', baseline: '' }
const savedProject = lsGet(LS.project, null)
const initialProject = savedProject && typeof savedProject === 'object' && Array.isArray(savedProject.assets)
  ? savedProject
  : null
const initialFolders = Array.isArray(tabsInit.folders)
  ? tabsInit.folders.map((path) => safeProjectPath(path)).filter(Boolean)
  : []

const DESKTOP_LAYOUT = { leftOpen: true, rightOpen: true, bottomOpen: true, leftW: 240, rightW: 460, bottomH: 220, bottomTab: 'console', rightMaximized: false, reportsOpen: false, reportsW: 460, reportsMaximized: false, activeReportId: null, showReportTemplateModal: false, centerTab: 'sim' }
const COMPACT_LAYOUT = { ...DESKTOP_LAYOUT, leftOpen: false, rightOpen: false, bottomOpen: false, leftW: 300, rightW: 420, reportsW: 420, bottomH: 180 }
const PHONE_LAYOUT = { ...COMPACT_LAYOUT, leftW: 320, rightW: 360, reportsW: 360, bottomH: 150 }
function layoutDefaults(form) {
  return { ...(form === 'desktop' ? DESKTOP_LAYOUT : form === 'phone' ? PHONE_LAYOUT : COMPACT_LAYOUT) }
}
function initialLayout(form) {
  const base = layoutDefaults(form)
  const saved = prefs.layout && prefs.form === form ? prefs.layout : null
  if (!saved) return base
  if (form === 'desktop') return { ...base, ...saved }
  // No celular/tablet os painéis sempre começam fechados: a simulação é a
  // primeira tela. Só os tamanhos escolhidos pelo usuário são reaproveitados.
  const out = { ...base }
  for (const k of ['leftW', 'rightW', 'bottomH', 'reportsW', 'bottomTab', 'centerTab']) {
    if (saved[k] != null) out[k] = saved[k]
  }
  return out
}
const client = new SimClient({ clientConfig: lsGet(LS.clientConfig, null) })

// ---- reports ----
const savedReports = lsGet(LS.reports, [])
const initialReports = savedReports.length ? savedReports : [{
  id: 'rpt_welcome',
  name: t('report.welcome_name'),
  content: t('report.welcome_content'),
  created: Date.now(),
  modified: Date.now()
}]
export const reports = reactive(initialReports)

function persistReports() {
  lsSet(LS.reports, reports.map(r => ({ ...r })))
}
watch(reports, persistReports, { deep: true })

// Tabs abertas: fechar uma aba só a esconde; o relatório continua salvo e pode
// ser reaberto pelo navegador (seção Relatórios) ou pelo menu do painel.
const savedOpenReports = lsGet(LS.openReports, [])
export const openReportIds = reactive(
  (Array.isArray(savedOpenReports) ? savedOpenReports : [])
    .filter((id) => initialReports.some((r) => r.id === id)),
)
watch(openReportIds, () => lsSet(LS.openReports, [...openReportIds]), { deep: true })

// ---- captures (localStorage) ----
// capturas antigas de boas-vindas não fazem mais parte da galeria
const savedCaptures = lsGet('hivebr.web.captures.v1', []).filter((c) => c.id !== 'cap_welcome')
export const captures = reactive(savedCaptures)

function persistCaptures() {
  lsSet('hivebr.web.captures.v1', captures.map(c => ({ ...c })))
}
watch(captures, persistCaptures, { deep: true })
persistCaptures()

export const store = reactive({
  client: markRaw(client),
  // boot
  boot: { stage: 'init', progress: 0, detail: '', ready: false, dismissed: false, version: '' },
  interactive: true,
  warnDismissed: false,
  fatal: null,
  // execução
  run: { state: 'idle' }, // idle | starting | running | stopping
  hasRun: false,
  autostart: prefs.autostart ?? true,
  speed: prefs.speed ?? 1,
  selected: 0,
  // editor
  tabs: tabsInit.tabs,
  activeId: tabsInit.activeId,
  // uploaded .zip project (relative paths + binary assets); null for plain tabs
  project: initialProject,
  // empty/synthetic folders created by the user (files imply their own folders)
  folders: initialFolders,
  code: activeInit.code,
  codeRev: 0,
  baseline: activeInit.baseline ?? activeInit.code,
  readonly: false,
  saveState: 'saved', // saved | pending
  fileName: activeInit.name,
  editorApi: null,
  jumpLine: null,
  layout: initialLayout(initialForm),
  narrow: initialForm !== 'desktop',
  phone: initialForm === 'phone',
  form: initialForm,
  coarse: !!coarseQuery?.matches,
  vw: window.innerWidth,
  sceneCounts: { obstacles: 0, recharge: 0, waypoints: 0 },
  zoomPct: 100,
  error: null,
  // cena
  tool: 'select',
  options: {
    showGrid: prefs.options?.showGrid ?? true,
    showPaths: prefs.options?.showPaths ?? true,
    showLidar: prefs.options?.showLidar ?? true,
    showWaypoints: prefs.options?.showWaypoints ?? true,
    showLabels: prefs.options?.showLabels ?? true,
    showLinks: prefs.options?.showLinks ?? true,
    showFrames: prefs.options?.showFrames ?? true,
    themeOverride: initialTheme,
  },
  theme: initialTheme,
  obstacleRadius: prefs.obstacleRadius ?? 0.2,
  mapResolution: prefs.mapResolution ?? 0.05,
  lineWidth: prefs.lineWidth ?? 0.02,
  // estatísticas (≤4 Hz)
  stats: { t: 0, rtf: 0, fps: 0, running: false, step: 0, collisions: 0 },
  cursor: { x: null, y: null },
  // janelas
  windows,
  // reports
  reports,
  openReportIds,
  activeReportId: null,
  // last caret position in the report editor; captures are inserted there
  reportCursor: { reportId: null, start: 0, end: 0, seq: 0 },
  // captures
  captures,
  // UI
  toasts: [],
  ctx: null,
  modals: { examples: false, help: false, about: false, learning: false, profile: false, teacher: false },
  prompt: null,
  figures: [],
  consoleUnread: 0,
})

// The uploaded project keeps its binary assets and entry name across reloads;
// the editable text files already live in `store.tabs` (with their paths).
watch(() => store.project, () => lsSet(LS.project, store.project), { deep: true })

// ---- refs não reativos profundamente ----
export const scene = shallowRef(null)
export const telemetry = shallowRef(null)
export const logData = shallowRef(null)
export const files = shallowRef([])
export const canvasRef = shallowRef(null)

// The scene can be edited as soon as Python is ready. During a run this needs
// the SAB command channel (limited browsers only edit while idle).
export const editable = computed(() => store.boot.ready && (store.run.state === 'idle' || store.interactive))

// ---- console ----
export const consoleBus = {
  lines: [],
  subs: new Set(),
  push(kind, text) {
    const l = { kind, text: String(text), t: Date.now() }
    this.lines.push(l)
    if (this.lines.length > 5000) this.lines.splice(0, this.lines.length - 5000)
    this.subs.forEach((fn) => fn(l))
  },
  clear() {
    this.lines.length = 0
    this.subs.forEach((fn) => fn(null))
  },
}

// ---- toasts ----
let toastId = 0
export function toast(text, level = 'info', ms = 5000) {
  const id = ++toastId
  store.toasts.push({ id, text, level })
  if (store.toasts.length > 5) store.toasts.shift()
  setTimeout(() => dismissToast(id), ms)
}
export function dismissToast(id) {
  const i = store.toasts.findIndex((t) => t.id === id)
  if (i >= 0) store.toasts.splice(i, 1)
}

// ---- prompts ----
export function ask(cfg) {
  return new Promise((resolve) => {
    store.prompt = { cfg, resolve }
  })
}
export function resolvePrompt(value) {
  const p = store.prompt
  store.prompt = null
  p?.resolve(value)
}

// ---- janelas ----
export function clampWindow(w, id) {
  const { vw, vh } = viewport()
  const def = WINDOW_DEFS[id] || {}
  const minW = Math.min(def.minW ?? 280, vw), minH = Math.min(def.minH ?? 160, vh)
  w.w = Math.max(minW, Math.min(w.w, vw))
  w.h = Math.max(minH, Math.min(w.h, vh - 8))
  w.x = Math.max(-w.w + VISIBLE_SIDE, Math.min(w.x, vw - VISIBLE_SIDE))
  w.y = Math.max(menubarH(), Math.min(w.y, vh - KEEP_BELOW))
}
export function focusWindow(id) {
  if (zCounter >= zCeil()) {  // nunca alcança a camada dos banners: renormaliza a ordem
    Object.entries(windows).sort((a, b) => a[1].z - b[1].z).forEach(([k, w], i) => { w.z = zBase() + i })
    zCounter = zBase() + Object.keys(windows).length
  }
  windows[id].z = ++zCounter
}
export function openWindow(id) {
  const w = windows[id]
  w.open = true
  w.minimized = false
  // No celular as janelas flutuantes ocupam a tela; arrastar/redimensionar
  // continua disponível no tablet e no desktop.
  if (store.phone) w.maximized = true
  clampWindow(w, id)
  focusWindow(id)
}
export function closeWindow(id) { windows[id].open = false; windows[id].minimized = false }
export function toggleWindow(id) {
  const w = windows[id]
  if (w.open && !w.minimized) closeWindow(id)
  else openWindow(id)
}
export function resetLayout() {
  Object.keys(WINDOW_DEFS).forEach((id, i) => {
    Object.assign(windows[id], defaultGeometry(id, i), { maximized: false, minimized: false })
  })
  Object.assign(store.layout, layoutDefaults(store.form))
}
Object.entries(windows).forEach(([id, w]) => clampWindow(w, id)) // o monitor pode ter mudado
watch(windows, schedulePersist, { deep: true })

// ---- preferências ----
function persistPrefs() {
  lsSet(LS.prefs, {
    theme: store.theme, autostart: store.autostart, speed: store.speed, options: { ...store.options },
    obstacleRadius: store.obstacleRadius, mapResolution: store.mapResolution, layout: { ...store.layout }, form: store.form,
  })
}
watch(() => [store.theme, store.autostart, store.speed, store.obstacleRadius, store.mapResolution, store.lineWidth, store.form, { ...store.layout }, { ...store.options }], persistPrefs, { deep: true })

export function applyTheme(theme) {
  store.theme = theme
  store.options.themeOverride = theme
  document.documentElement.dataset.theme = theme
  const meta = document.querySelector('meta[name="theme-color"]')
  if (meta) meta.content = theme === 'dark' ? '#060b17' : '#0f172a'
}
export function toggleTheme() { applyTheme(store.theme === 'dark' ? 'light' : 'dark') }
applyTheme(initialTheme)

// ---- código (abas) ----
let saveTimer = null
let tabSeq = 1
store.tabs.forEach((t) => { const n = parseInt(String(t.id).slice(1), 10); if (n > tabSeq) tabSeq = n })
const activeTab = () => store.tabs.find((t) => t.id === store.activeId)
function syncActive() {
  const t = activeTab()
  if (!t || t.readonly) return
  t.code = store.code; t.baseline = store.baseline; t.name = store.fileName
  if (t.path) t.path = safeProjectPath(store.fileName)
}
function loadTab(t) {
  store.activeId = t.id
  store.code = t.code
  store.baseline = t.baseline ?? t.code
  store.fileName = t.path || t.name
  store.readonly = !!t.readonly
  store.codeRev++
}
export function switchTab(id) {
  const t = store.tabs.find((x) => x.id === id)
  if (!t) return
  if (t.id !== store.activeId) syncActive()
  t.open = true
  if (t.id !== store.activeId) { loadTab(t); store.error = null }
  saveNow()
}
export function addTab(name, code, { readonly = false, activate = true, path = null } = {}) {
  syncActive()
  const projectPath = path || (String(name).includes('/') ? safeProjectPath(name) : null)
  const t = { id: 't' + ++tabSeq, name, code, baseline: code, readonly, open: true }
  if (projectPath) t.path = projectPath
  store.tabs.push(t)
  if (activate) loadTab(t)
  saveNow()
  return t
}
// Abrir/reabrir uma aba fechada (o arquivo continua salvo em store.tabs).
export function openTab(id) {
  const t = store.tabs.find((x) => x.id === id)
  if (!t) return
  t.open = true
  switchTab(id)
  openPanel('right')
  saveNow()
}
export function closeTab(id) {
  const t = store.tabs.find((x) => x.id === id)
  if (!t) return
  const wasActive = id === store.activeId
  if (wasActive) syncActive()
  // Fechar só esconde: o arquivo permanece salvo em store.tabs para reabrir.
  const i = store.tabs.filter((x) => x.open !== false).indexOf(t)
  t.open = false
  if (wasActive) activateNeighbour(i)
  saveNow()
}
// Excluir de verdade (ação confirmada na interface).
export function deleteScript(id) {
  const t = store.tabs.find((x) => x.id === id)
  if (!t) return
  const wasActive = id === store.activeId
  if (wasActive) syncActive()
  const i = store.tabs.filter((x) => x.open !== false).indexOf(t)
  store.tabs.splice(store.tabs.indexOf(t), 1)
  if (wasActive) activateNeighbour(i)
  saveNow()
}
export function renameScript(id, name) {
  const tab = store.tabs.find((x) => x.id === id)
  const clean = String(name ?? '').trim()
  if (!tab || !clean) return null
  if (tab.path || clean.includes('/') || clean.includes('\\')) {
    // A bare name renames the file inside its current folder; a path with
    // slashes moves it (and its folder) explicitly.
    const dir = tab.path && !/[\\/]/.test(clean) ? tab.path.split('/').slice(0, -1).join('/') : ''
    tab.path = safeProjectPath(dir ? `${dir}/${clean}` : clean)
    tab.name = tab.path
  } else {
    tab.name = normalizeFileName(clean)
  }
  if (id === store.activeId) store.fileName = tab.path || tab.name
  saveNow()
  return tab
}
function activateNeighbour(from) {
  const open = store.tabs.filter((x) => x.open !== false)
  if (open.length) loadTab(open[Math.max(0, Math.min(from, open.length - 1))])
  else clearActive()
}
function clearActive() {
  store.activeId = null
  store.code = ''
  store.baseline = ''
  store.fileName = t('script.default_name')
  store.readonly = false
  store.error = null
  store.saveState = 'saved'
  store.codeRev++
}
export function setCode(text) {
  if (store.readonly) return
  store.code = text
  store.saveState = 'pending'
  clearTimeout(saveTimer)
  saveTimer = setTimeout(saveNow, 800)
}
export function saveNow() {
  clearTimeout(saveTimer)
  syncActive()
  const userTabs = store.tabs.filter((t) => !t.readonly)
  const firstOpen = userTabs.find((t) => t.open !== false)
  const activeUser = userTabs.find((t) => t.id === store.activeId && t.open !== false)
  lsSet(LS.tabs, {
    activeId: activeUser?.id ?? firstOpen?.id ?? userTabs[0]?.id ?? null,
    tabs: userTabs.map((t) => ({
      id: t.id, name: t.name, path: t.path || undefined, code: t.code, baseline: t.baseline, open: t.open !== false,
    })),
    folders: store.folders,
  })
  store.saveState = 'saved'
}
export function replaceCode(text, { baseline = true, fileName } = {}) {
  // Sem aba ativa (todos os scripts fechados) ou em modo somente leitura,
  // carregar um exemplo precisa criar uma nova aba de script.
  if (store.readonly || !activeTab()) {
    addTab(fileName || t('script.default_name'), text)
    store.error = null
    return
  }
  store.code = text
  if (baseline) store.baseline = text
  if (fileName) store.fileName = fileName
  store.codeRev++
  store.error = null
  saveNow()
}
export function hasUserEdits() { return !store.readonly && store.code !== store.baseline && store.code.trim() !== '' }

export async function confirmDiscard(what) {
  if (!hasUserEdits()) return true
  const r = await ask({
    title: t('discard.title'),
    message: t('discard.message', { what }),
    confirmText: t('discard.confirm'),
    danger: true,
  })
  return !!r
}
export async function loadExample(ex, { newTab = false } = {}) {
  const fileName = normalizeFileName(ex.filename || `${ex.id}.py`)
  if (newTab) {
    // Learning activities always get their own script. If the student already
    // opened this activity before, reopen that tab so their work is kept
    // instead of overwriting the script they were editing.
    const existing = store.tabs.find((tab) => tab.name === fileName)
    if (existing) {
      syncActive()
      existing.open = true
      loadTab(existing)
    } else {
      addTab(fileName, ex.source)
    }
  } else {
    if (!(await confirmDiscard(t('discard.what_example', { title: ex.title })))) return false
    replaceCode(ex.source, { fileName })
  }
  loadExampleFiles(ex.files, { preserve: newTab })
  store.modals.examples = false
  openPanel('right')
  toast(t('toast.example_loaded', { title: ex.title }))
  return true
}

// Exemplos com vários arquivos: cada módulo extra vira uma aba (sem ativá-la),
// para que o import no script principal funcione como em um projeto Python.
// Com `preserve`, abas já existentes são mantidas (usado ao reabrir uma
// atividade da trilha para não apagar as edições do aluno).
function loadExampleFiles(files, { preserve = false } = {}) {
  for (const f of files || []) {
    if (!f?.name || typeof f.source !== 'string') continue
    const existing = store.tabs.find((tab) => tab.name === f.name)
    if (existing) {
      existing.open = true
      if (preserve) continue
      existing.code = f.source
      existing.baseline = f.source
      existing.readonly = false
    } else {
      addTab(f.name, f.source, { activate: false })
    }
  }
  saveNow()
}
export function newFile() {
  addTab(`script_${tabSeq + 1}.py`, t('script.new_template'))
  openPanel('right')
}

function workspacePathTaken(path) {
  const folder = String(path).replace(/\/+$/, '')
  if (store.folders.includes(folder)) return 'folder'
  const tab = store.tabs.find((x) => x.path === folder)
  return tab || null
}

/** Creates a file anywhere in the workspace (e.g. `config/params.yaml`). */
export async function newWorkspaceFile() {
  const value = await ask({
    title: t('workspace.file_title'),
    message: t('workspace.file_msg'),
    fields: [{
      key: 'path',
      label: t('workspace.file_name'),
      value: `script_${tabSeq + 1}.py`,
      hint: t('workspace.file_hint'),
    }],
    confirmText: t('common.create'),
  })
  if (!value) return null
  const path = safeProjectPath(value.path)
  if (!path) { toast(t('workspace.invalid_name'), 'warn'); return null }
  const existing = workspacePathTaken(path)
  if (existing) {
    if (existing !== 'folder') { switchTab(existing.id); openPanel('right') }
    toast(t('workspace.exists', { name: path }), 'warn')
    return existing === 'folder' ? null : existing
  }
  const code = isPythonFile(path) ? t('script.new_template') : ''
  openPanel('right')
  const tab = addTab(path, code, { path })
  toast(t('workspace.created_file', { name: path }))
  return tab
}

/** Creates an empty folder in the workspace tree (files can be added to it). */
export async function newWorkspaceFolder() {
  const value = await ask({
    title: t('workspace.folder_title'),
    message: t('workspace.folder_msg'),
    fields: [{
      key: 'path',
      label: t('workspace.folder_name'),
      value: 'config',
      hint: t('workspace.folder_hint'),
    }],
    confirmText: t('common.create'),
  })
  if (!value) return null
  const path = safeProjectPath(value.path).replace(/\/+$/, '')
  if (!path) { toast(t('workspace.invalid_name'), 'warn'); return null }
  const existing = workspacePathTaken(path)
  if (existing) { toast(t('workspace.exists', { name: path }), 'warn'); return null }
  store.folders.push(path)
  saveNow()
  toast(t('workspace.created_folder', { name: path }))
  return path
}

/** Downloads every workspace file (text, binary assets and folders) as a zip. */
export function exportWorkspaceZip() {
  const textFiles = store.tabs
    .filter((tab) => !tab.readonly)
    .map((tab) => ({ path: scriptName(tab), text: tab.code ?? '' }))
  const assets = (store.project?.assets || []).map((asset) => ({ path: asset.path, b64: asset.b64 }))
  if (!textFiles.length && !assets.length && !store.folders.length) {
    toast(t('workspace.empty_export'), 'warn')
    return null
  }
  let bytes
  try {
    bytes = writeProjectZip({ files: textFiles, assets, folders: store.folders })
  } catch (err) {
    toast(t('workspace.export_failed', { error: String(err?.message || err) }), 'error')
    return null
  }
  const base = String(store.project?.name || 'hivebr_workspace').replace(/\.zip$/i, '') || 'hivebr_workspace'
  const name = `${base}.zip`
  download(name, new Blob([bytes], { type: 'application/zip' }))
  toast(t('workspace.exported', { name }))
  return name
}

// ---- demonstração (aba somente leitura, não altera o script do usuário) ----
export async function runDemo() {
  const ex = catalog.value.find((e) => e.id === DEMO_EXAMPLE_ID)
  if (!ex) { toast(t('toast.demo_unavailable'), 'warn'); return }
  const existing = store.tabs.find((x) => x.readonly)
  if (existing) { syncActive(); existing.code = ex.source; existing.open = true; loadTab(existing) } else addTab(t('tab.demo'), ex.source, { readonly: true })
  store.error = null
  openPanel('right')
  if (store.run.state !== 'idle') {
    await new Promise((resolve) => {
      let off = null
      const done = () => { off?.(); resolve() }
      off = client.on('finished', done)
      setTimeout(done, 6000)
      stopCode()
    })
  }
  if (!store.boot.ready) { toast(t('toast.wait_python'), 'warn'); return }
  runCode()
}
export function duplicateDemo() {
  const tab = activeTab()
  if (!tab?.readonly) return
  addTab(t('script.demo_copy_name'), tab.code)
  toast(t('toast.demo_duplicated'))
}

// ---- painéis ----
// Guarda o layout antes de maximizar um painel: ao restaurar, os demais painéis
// voltam exatamente como estavam (antes só left/bottom eram salvos).
function rememberLayout(key) {
  store.layout[key] = {
    leftOpen: store.layout.leftOpen,
    rightOpen: store.layout.rightOpen,
    reportsOpen: store.layout.reportsOpen,
    bottomOpen: store.layout.bottomOpen,
  }
}
function restoreLayout(key) {
  const prev = store.layout[key]
  if (!prev) return
  if (typeof prev.leftOpen === 'boolean') store.layout.leftOpen = prev.leftOpen
  if (typeof prev.rightOpen === 'boolean') store.layout.rightOpen = prev.rightOpen
  if (typeof prev.reportsOpen === 'boolean') store.layout.reportsOpen = prev.reportsOpen
  if (typeof prev.bottomOpen === 'boolean') store.layout.bottomOpen = prev.bottomOpen
  delete store.layout[key]
}
// Em modo estreito só um painel lateral fica visível por vez; registra a escolha
// do usuário para que, ao alargar a janela, o layout anterior volte.
function rememberNarrow(which, open) {
  const prev = store.layout._narrowPrev
  if (!prev) return
  prev[which + 'Open'] = open
  if (open) {
    if (which === 'left') { prev.rightOpen = false; prev.reportsOpen = false }
    if (which === 'right') { prev.leftOpen = false; prev.reportsOpen = false }
    if (which === 'reports') { prev.leftOpen = false; prev.rightOpen = false }
  }
}

export function openPanel(which, tab) {
  if (which === 'left') store.layout.leftOpen = true
  if (which === 'right') store.layout.rightOpen = true
  if (which === 'bottom') { store.layout.bottomOpen = true; if (tab) store.layout.bottomTab = tab }
  if (store.narrow && which !== 'bottom') {
    if (which === 'left') { store.layout.rightOpen = false; store.layout.reportsOpen = false }
    else { store.layout.leftOpen = false; if (which === 'right') store.layout.reportsOpen = false }
    rememberNarrow(which, true)
  }
  // No celular o editor ocupa a tela toda; o botão Código da barra inferior
  // alterna entre ele e a simulação.
  if (which === 'right' && store.phone && !store.layout.rightMaximized) toggleRightMaximized()
}
// Fecha os painéis laterais e o scrim (celular/tablet), preservando o dock.
export function closeSidePanels() {
  if (store.layout.rightMaximized) { store.layout.rightMaximized = false; delete store.layout._prevRightMax }
  if (store.layout.reportsMaximized) { store.layout.reportsMaximized = false; delete store.layout._prevReportsMax }
  store.layout.leftOpen = false
  store.layout.rightOpen = false
  store.layout.reportsOpen = false
}
export function togglePanel(which) {
  const k = which + 'Open'
  if (store.layout[k]) {
    // Fechar um painel maximizado precisa sair do modo maximizado; senão o
    // centro/esquerda continuam ocultos e não há botão para reabrir o painel.
    if (which === 'right' && store.layout.rightMaximized) toggleRightMaximized()
    store.layout[k] = false
    if (store.narrow) rememberNarrow(which, false)
  } else openPanel(which)
}
export function toggleRightMaximized() {
  if (store.layout.rightMaximized) {
    store.layout.rightMaximized = false
    restoreLayout('_prevRightMax')
    return
  }
  if (store.layout.reportsMaximized) toggleReportsMaximized()
  rememberLayout('_prevRightMax')
  store.layout.rightMaximized = true
  store.layout.reportsMaximized = false
  store.layout.reportsOpen = false
  store.layout.leftOpen = false
  store.layout.bottomOpen = false
  store.layout.rightOpen = true
}
export function toggleReportsMaximized() {
  if (store.layout.reportsMaximized) {
    store.layout.reportsMaximized = false
    restoreLayout('_prevReportsMax')
    return
  }
  if (store.layout.rightMaximized) toggleRightMaximized()
  rememberLayout('_prevReportsMax')
  store.layout.reportsMaximized = true
  store.layout.rightMaximized = false
  store.layout.rightOpen = false
  store.layout.leftOpen = false
  store.layout.bottomOpen = false
  store.layout.reportsOpen = true
}
export function toggleReportsPanel() {
  if (store.layout.reportsOpen) {
    if (store.layout.reportsMaximized) toggleReportsMaximized()
    store.layout.reportsOpen = false
    if (store.narrow) rememberNarrow('reports', false)
    return
  }
  if (store.layout.rightMaximized) toggleRightMaximized()
  store.layout.reportsOpen = true
  store.layout.reportsMaximized = false
  store.layout.rightOpen = false // close code panel when opening reports
  if (store.narrow) { store.layout.leftOpen = false; rememberNarrow('reports', true) }
  if (store.phone && !store.layout.reportsMaximized) toggleReportsMaximized()
}
export function toggleReportTemplateModal() {
  const opening = !store.layout.showReportTemplateModal
  if (opening) {
    if (store.layout.rightMaximized) toggleRightMaximized()
    store.layout.reportsOpen = true
    store.layout.rightOpen = false
    if (store.narrow) { store.layout.leftOpen = false; rememberNarrow('reports', true) }
    if (store.phone && !store.layout.reportsMaximized) toggleReportsMaximized()
  }
  store.layout.showReportTemplateModal = opening
}
export function openReport(id) {
  if (!reports.some((r) => r.id === id)) return
  if (!openReportIds.includes(id)) openReportIds.push(id)
  store.activeReportId = id
  if (store.layout.rightMaximized) toggleRightMaximized()
  store.layout.reportsOpen = true
  store.layout.rightOpen = false
  if (store.narrow) { store.layout.leftOpen = false; rememberNarrow('reports', true) }
  if (store.phone && !store.layout.reportsMaximized) toggleReportsMaximized()
}
export function closeReportsPanel() {
  // Keep the open tabs (and the active one) so reopening the panel returns to
  // the same report; closing a tab is what hides a report.
  if (store.layout.reportsMaximized) toggleReportsMaximized()
  store.layout.reportsOpen = false
}
// ---- reports ----
export function createReport() {
  const id = 'rpt_' + Date.now()
  const r = { id, name: t('report.default_name', { n: reports.length + 1 }), content: t('report.new_content'), created: Date.now(), modified: Date.now() }
  reports.push(r)
  openReport(id)
  return r
}
export function renameReport(id, name) {
  const r = reports.find(r => r.id === id)
  const clean = String(name ?? '').trim()
  if (!r || !clean) return null
  r.name = /\.md$/i.test(clean) ? clean : `${clean}.md`
  r.modified = Date.now()
  return r
}
export function deleteReport(id) {
  const i = reports.findIndex(r => r.id === id)
  if (i < 0) return null
  const wasActive = store.activeReportId === id
  let next = store.activeReportId
  if (wasActive) {
    const oi = openReportIds.indexOf(id)
    const remaining = openReportIds.filter(x => x !== id)
    next = remaining[oi - 1] ?? remaining[oi] ?? remaining[0] ?? null
  }
  const removed = reports.splice(i, 1)[0]
  const oi = openReportIds.indexOf(id)
  if (oi >= 0) openReportIds.splice(oi, 1)
  if (wasActive) store.activeReportId = next
  return removed
}
// ---- captures ----
export function addCapture(dataUrl, name = null) {
  const id = 'cap_' + Date.now()
  const capture = { id, name: name || t('capture.default_name', { n: captures.length + 1 }), dataUrl, created: Date.now() }
  captures.unshift(capture) // newest first
  if (captures.length > 50) captures.pop() // limit to 50
  return capture
}
export function deleteCapture(id) {
  const i = captures.findIndex(c => c.id === id)
  if (i >= 0) captures.splice(i, 1)
}
export function renameCapture(id, name) {
  const c = captures.find(c => c.id === id)
  const clean = String(name ?? '').trim()
  if (!c || !clean) return null
  c.name = clean
  return c
}
export function getCaptureDataUrl(id) {
  const c = captures.find(c => c.id === id)
  return c?.dataUrl
}
export function getCapture(id) {
  return captures.find(c => c.id === id)
}
// Guarda a posição do cursor do editor de relatórios. A inserção de capturas
// usa essa posição para não jogar a imagem sempre no fim do texto.
export function setReportCursor(reportId, start, end = start) {
  const s = Math.max(0, Number(start) || 0)
  const e = Math.max(s, Number(end) || s)
  store.reportCursor.reportId = reportId || null
  store.reportCursor.start = s
  store.reportCursor.end = e
}

// Insere uma captura no relatório ativo (ou cria um relatório se não houver
// nenhum aberto), na posição do cursor quando ela pertence a esse relatório.
// O painel de relatórios resolve o esquema `capture:<id>`.
export function insertCaptureIntoReport(capture, alt = null) {
  if (!capture) return null
  let report = reports.find((r) => r.id === store.activeReportId)
  if (!report) report = createReport()
  const label = String(alt || capture.name || '').replace(/[[\]]/g, '').trim() || capture.name
  const markdown = `![${label}](capture:${capture.id})`
  const content = String(report.content || '')
  const cursor = store.reportCursor
  let start = content.length
  let end = content.length
  if (cursor && cursor.reportId === report.id) {
    start = Math.min(Math.max(0, cursor.start), content.length)
    end = Math.min(Math.max(start, cursor.end), content.length)
  }
  const before = content.slice(0, start)
  const after = content.slice(end)
  // Keep the image as its own Markdown block without breaking the text that
  // surrounds the caret.
  const lead = !before ? '' : before.endsWith('\n\n') ? '' : before.endsWith('\n') ? '\n' : '\n\n'
  const tail = !after ? '\n' : after.startsWith('\n\n') ? '' : after.startsWith('\n') ? '\n' : '\n\n'
  const inserted = `${lead}${markdown}${tail}`
  report.content = before + inserted + after
  report.modified = Date.now()
  const pos = before.length + inserted.length
  store.reportCursor.reportId = report.id
  store.reportCursor.start = pos
  store.reportCursor.end = pos
  store.reportCursor.seq += 1
  openReport(report.id)
  return report
}
export function focusEditor() { openPanel('right'); setTimeout(() => store.editorApi?.focus(), 30) }
export function gotoLine(n) { openPanel('right'); store.jumpLine = { line: n, n: Date.now() } }

export function download(name, blob) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url; a.download = name
  document.body.appendChild(a); a.click(); a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 2000)
}
export function b64ToBlob(b64, mime = 'application/octet-stream') {
  const bin = atob(b64)
  const bytes = new Uint8Array(bin.length)
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i)
  return new Blob([bytes], { type: mime })
}
export function bytesToB64(buf) {
  const bytes = new Uint8Array(buf)
  let s = ''
  const chunk = 0x8000
  for (let i = 0; i < bytes.length; i += chunk) s += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk))
  return btoa(s)
}

// ---- comandos ----
let lastWarn = 0
export function send(cmd) {
  let ok = false
  try {
    const live = client.state === 'running' || client.state === 'stopping'
    ok = live ? client.send(cmd) : client.edit(cmd)
  } catch (e) { console.warn('send falhou', e) }
  if (!ok && Date.now() - lastWarn > 4000) {
    lastWarn = Date.now()
    toast(t(store.interactive ? 'toast.run_first' : 'toast.limited_mode'), 'warn')
  }
  return ok
}
function scriptName(tab) {
  const raw = tab?.path || tab?.name || store.fileName || 'user_script.py'
  return tab?.path ? safeProjectPath(raw) : normalizeFileName(tab?.name || store.fileName || 'user_script.py')
}

export function runCode() {
  if (!store.boot.ready || store.run.state !== 'idle') return
  const active = store.tabs.find((tab) => tab.id === store.activeId)
  if (!active) { toast(t('toast.no_script'), 'warn'); return }
  // Helper files (JSON, CSV, extra modules…) can stay open, but the entry
  // script that Python executes must be a .py file.
  if (!isPythonFile(scriptName(active))) { toast(t('toast.entry_not_python'), 'warn'); return }
  consoleBus.clear()
  store.error = null
  store.run.state = 'starting'
  store.hasRun = true
  telemetry.value = null
  store.stats.running = false
  files.value = []
  store.figures = []
  saveNow()
  // Every editor tab is a file; the active one is the entry script. This lets
  // the main script import modules kept in the other tabs.
  const userFiles = store.tabs.map((tab) => ({ path: scriptName(tab), code: tab.code }))
  // Uploaded zip projects run with the project folder as CWD, so the entry
  // script can open `config/...` and other folders that came in the archive.
  const projectRun = !!(store.project && active.path)
  // Snapshot what the learning layer needs: the source of the run and the
  // geometric goal of the active activity (used to measure reach time/path).
  runSource = store.code
  const activeActivity = activityById(learning.activeId)
  runGoal = activeActivity?.goals?.find((goal) => goal.kind === 'reach_goal') || null
  // `store.project` is reactive: copy the assets to plain objects, otherwise
  // the worker `postMessage` fails with DataCloneError (Proxy cannot be cloned).
  const assets = projectRun ? store.project.assets.map((asset) => ({ path: asset.path, b64: asset.b64 })) : null
  client.run(store.code, {
    autostart: store.autostart,
    files: userFiles,
    mainName: scriptName(active),
    project: projectRun,
    assets,
  }).catch((e) => {
    store.run.state = 'idle'
    toast(t('toast.run_failed', { error: String(e?.message || e) }), 'error')
  })
}
export function stopCode() {
  if (store.run.state === 'idle' || store.run.state === 'stopping') return
  store.run.state = 'stopping'
  client.stop()
}
export function toggleRun() { store.run.state === 'idle' ? runCode() : stopCode() }
export function toggleSim() { send({ cmd: 'toggle' }) }
export function stepOnce() { send({ cmd: 'step_once' }) }
export function resetSim() { send({ cmd: 'reset' }) }

/**
 * Discards the edits made to the idle scene and reruns the active script, so
 * the scene goes back to the one defined by the user's run file.
 */
export async function restartScene() {
  if (!store.boot.ready || store.run.state !== 'idle') return false
  const tab = activeTab()
  const rerun = !!tab && isPythonFile(scriptName(tab))
  const ok = await ask({
    title: t('sim.restart_scene_title'),
    message: t(rerun ? 'sim.restart_scene_msg' : 'sim.restart_scene_msg_no_run'),
    confirmText: t('sim.restart_scene'),
    danger: true,
  })
  if (!ok) return false
  if (!client.resetEdits()) { toast(t('toast.wait_python'), 'warn'); return false }
  toast(t(rerun ? 'toast.scene_reset' : 'toast.scene_reset_no_run'))
  // The worker handles reset_edits and the run message in order, so the run
  // already starts without the discarded edits.
  if (rerun) runCode()
  return true
}

/** Reloads the page after confirmation; scripts/reports/captures persist in the browser. */
export async function restartPage() {
  const ok = await ask({
    title: t('sim.restart_page_title'),
    message: t('sim.restart_page_msg'),
    confirmText: t('sim.restart_page'),
    danger: true,
  })
  if (ok) window.location.reload()
}

/**
 * Removes every cached code file (scripts, helper modules and .zip project
 * assets) from the browser and starts again with one empty script. Reports,
 * captures and preferences are left untouched; use `clearSiteData` to wipe
 * everything.
 */
export async function clearCachedFiles() {
  if (store.run.state !== 'idle') { toast(t('toast.wait_python'), 'warn'); return false }
  const ok = await ask({
    title: t('cache.files_title'),
    message: t('cache.files_msg'),
    confirmText: t('cache.files_confirm'),
    danger: true,
  })
  if (!ok) return false
  clearTimeout(saveTimer)
  // Forget the editor tabs and the imported project before writing a new tab.
  store.tabs.splice(0, store.tabs.length)
  store.activeId = null
  tabSeq = 0
  store.project = null
  store.folders.splice(0, store.folders.length)
  files.value = []
  store.error = null
  try {
    localStorage.removeItem(LS.tabs)
    localStorage.removeItem(LS.project)
    localStorage.removeItem(LS.code)
    localStorage.removeItem(LS.baseline)
  } catch { /* armazenamento indisponível */ }
  addTab(t('script.default_name'), '')
  toast(t('cache.files_cleared'))
  return true
}

/**
 * Clears everything this site stored in the browser (scripts, reports,
 * captures, configs, preferences, Cache Storage and IndexedDB) and reloads
 * the page. The COI service worker is kept: Pyodide needs cross-origin
 * isolation, and JavaScript cannot clear the HTTP cache.
 */
export async function clearSiteData() {
  const ok = await ask({
    title: t('cache.clear_title'),
    message: t('cache.clear_msg'),
    confirmText: t('cache.clear_confirm'),
    danger: true,
  })
  if (!ok) return false
  siteDataClearing = true
  clearTimeout(saveTimer)
  clearTimeout(winTimer)
  const wipeStorage = () => {
    try {
      localStorage.clear()
      sessionStorage.clear()
    } catch { /* armazenamento indisponível */ }
  }
  wipeStorage()
  try {
    const keys = await caches.keys()
    await Promise.allSettled(keys.map((key) => caches.delete(key)))
  } catch { /* Cache Storage indisponível */ }
  try {
    if (indexedDB.databases) {
      const dbs = await indexedDB.databases()
      await Promise.allSettled(dbs.map((db) => new Promise((resolve) => {
        if (!db.name) { resolve(); return }
        const req = indexedDB.deleteDatabase(db.name)
        req.onsuccess = req.onerror = req.onblocked = () => resolve()
      })))
    }
  } catch { /* IndexedDB indisponível */ }
  // Limpa de novo: alguma gravação pode ter terminado durante as esperas acima.
  wipeStorage()
  window.location.reload()
  return true
}
export function setSpeed(f) { store.speed = f; send({ cmd: 'set_speed', factor: f === Infinity ? 0 : f }) }
export function selectRobot(i) { store.selected = i; send({ cmd: 'select_robot', index: i }) }
export function robotCount() { return scene.value?.robots?.length ?? 0 }

// ---- learning evidence ------------------------------------------------------
// Accumulated from frames so an activity can be validated even when the script
// loops until the student presses Stop (the demo and most templates do).
const TRAIL_MAX = 4000
const TRAIL_DT = 0.1

const runEvidence = reactive({
  t: 0,
  robots: 0,
  collisions: 0,
  maxLineError: 0,
  lineSamples: 0,
  laps: 0,
  bestLap: null,
  finished: false,
  finishTime: null,
  // geometric evidence (phase 3)
  trail: [],
  trails: [],
  pathLength: 0,
  pathLengthAtGoal: null,
  reachTime: null,
  waypointCount: 0,
  wpTotal: 0,
  // SCARA cell: parts placed in the matching basket and parts lost on the belt.
  scaraPlaced: 0,
  scaraRejected: 0,
})
let lastFinished = null
let runGoal = null
let runSource = ''
let lastSample = []
let lastPos = []

function resetRunEvidence() {
  runEvidence.t = 0
  runEvidence.robots = 0
  runEvidence.collisions = 0
  runEvidence.maxLineError = 0
  runEvidence.lineSamples = 0
  runEvidence.laps = 0
  runEvidence.bestLap = null
  runEvidence.finished = false
  runEvidence.finishTime = null
  runEvidence.trail = []
  runEvidence.trails = []
  runEvidence.pathLength = 0
  runEvidence.pathLengthAtGoal = null
  runEvidence.reachTime = null
  runEvidence.waypointCount = 0
  runEvidence.wpTotal = 0
  runEvidence.scaraPlaced = 0
  runEvidence.scaraRejected = 0
  lastFinished = null
  lastSample = []
  lastPos = []
}

function trackEvidence(frame) {
  if (!frame) return
  if (typeof frame.t === 'number') runEvidence.t = frame.t
  if (typeof frame.collisions_total === 'number') runEvidence.collisions = frame.collisions_total
  if (Array.isArray(frame.robots)) runEvidence.robots = frame.robots.length
  // The SCARA cell has its own scene, so its counters live in frame.scara.
  if (frame.scara) {
    if (typeof frame.scara.placed === 'number') runEvidence.scaraPlaced = frame.scara.placed
    if (typeof frame.scara.rejected === 'number') runEvidence.scaraRejected = frame.scara.rejected
  }
  if (Array.isArray(frame.waypoints)) {
    const total = frame.waypoints.reduce((acc, list) => acc + (list?.length || 0), 0)
    if (total > runEvidence.waypointCount) runEvidence.waypointCount = total
    if ((frame.waypoints[0]?.length || 0) > runEvidence.wpTotal) runEvidence.wpTotal = frame.waypoints[0].length
  }

  const robots = frame.robots || []
  for (let i = 0; i < robots.length; i += 1) {
    const robot = robots[i]
    const extra = robot.extra || {}
    if (typeof extra.line_error === 'number') {
      runEvidence.lineSamples += 1
      const error = Math.abs(extra.line_error)
      if (error > runEvidence.maxLineError) runEvidence.maxLineError = error
    }
    if (typeof extra.lap_count === 'number' && extra.lap_count > runEvidence.laps) runEvidence.laps = extra.lap_count
    if (typeof extra.best_lap === 'number' && (runEvidence.bestLap == null || extra.best_lap < runEvidence.bestLap)) {
      runEvidence.bestLap = extra.best_lap
    }
    if (extra.finished) runEvidence.finished = true
    if (typeof extra.finish_time === 'number') runEvidence.finishTime = extra.finish_time

    const x = Number(robot.x)
    const y = Number(robot.y)
    const theta = Number(robot.theta)
    if (!Number.isFinite(x) || !Number.isFinite(y)) continue

    // Path length and the first moment the robot reaches the active goal.
    const previous = lastPos[i]
    if (previous) {
      const step = Math.hypot(x - previous.x, y - previous.y)
      // Ignore teleports caused by a reset or a scene change.
      if (step < 5) {
        runEvidence.pathLength += step
        if (i === 0 && runGoal && runEvidence.reachTime == null) {
          const goalDistance = Math.hypot(x - runGoal.x, y - runGoal.y)
          if (goalDistance <= (runGoal.tolerance ?? 0.4)) {
            runEvidence.reachTime = frame.t
            runEvidence.pathLengthAtGoal = runEvidence.pathLength
          }
        }
      }
    }
    lastPos[i] = { x, y }

    // Downsampled trail: ~10 samples per simulated second.
    if (!runEvidence.trails[i]) runEvidence.trails[i] = []
    const sampledAt = lastSample[i]
    if (sampledAt == null || (frame.t - sampledAt) >= TRAIL_DT) {
      runEvidence.trails[i].push({ x, y, theta, t: frame.t })
      lastSample[i] = frame.t
      if (runEvidence.trails[i].length > TRAIL_MAX) {
        runEvidence.trails[i] = runEvidence.trails[i].filter((_, index) => index % 2 === 0)
      }
    }
  }
  runEvidence.trail = runEvidence.trails[0] || []
}

function learningContext() {
  return {
    finished: lastFinished,
    evidence: { ...runEvidence },
    figures: store.figures,
    reports,
    captures,
    console: consoleBus.lines,
    source: runSource,
  }
}

export function learningSnapshot() {
  return learningContext()
}

// ---- student bundle ---------------------------------------------------------
// The exported bundle carries the identity, the progress and the reports (and
// optionally the captures and the code tabs). Encryption is handled by
// learning/bundle.js; this module only assembles and applies the payload.
export function learningBundlePayload({ includeCaptures = true, includeTabs = false } = {}) {
  ensureStudent()
  const payload = {
    app: 'hivebr',
    exportedAt: Date.now(),
    student: {
      id: student.id,
      name: student.name,
      group: student.group,
      createdAt: student.createdAt,
    },
    progress: progressData(),
    reports: reports.map((report) => ({ ...report })),
  }
  if (includeCaptures) payload.captures = captures.map((capture) => ({ ...capture }))
  if (includeTabs) {
    saveNow()
    payload.tabs = store.tabs
      .filter((tab) => !tab.readonly)
      .map((tab) => ({ id: tab.id, name: tab.name, path: tab.path || undefined, code: tab.code, baseline: tab.baseline, open: tab.open !== false }))
  }
  return payload
}

/** Applies a decoded v1/v2 bundle payload. Returns false when it is unusable. */
export function applyLearningBundle(payload) {
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) return false
  const progress = payload.progress && typeof payload.progress === 'object' ? payload.progress : payload
  if (!importProgressData(progress)) return false

  if (payload.student && typeof payload.student === 'object') applyStudent(payload.student)

  if (Array.isArray(payload.reports)) {
    const clean = payload.reports
      .filter((report) => report && typeof report === 'object' && typeof report.id === 'string' && typeof report.content === 'string')
      .map((report) => {
        const level = Number(report.level)
        return {
          id: report.id,
          name: String(report.name || t('report.default_name', { n: 1 })),
          content: report.content,
          learning: !!report.learning,
          // Old single-capstone bundles have no level/finalId; reportLevelOf()
          // treats those learning reports as level 4.
          ...(Number.isFinite(level) && level > 0 ? { level } : {}),
          ...(typeof report.finalId === 'string' && report.finalId ? { finalId: report.finalId } : {}),
          ...(typeof report.template === 'string' && report.template ? { template: report.template } : {}),
          created: Number(report.created) || Date.now(),
          modified: Number(report.modified) || Date.now(),
        }
      })
    if (clean.length) {
      reports.splice(0, reports.length, ...clean)
      openReportIds.splice(0, openReportIds.length)
      store.activeReportId = null
    }
  }

  if (Array.isArray(payload.captures)) {
    const clean = payload.captures
      .filter((capture) => capture && typeof capture === 'object' && typeof capture.id === 'string' && typeof capture.dataUrl === 'string')
      .map((capture) => ({
        id: capture.id,
        name: String(capture.name || capture.id),
        dataUrl: capture.dataUrl,
        created: Number(capture.created) || Date.now(),
      }))
    captures.splice(0, captures.length, ...clean)
  }

  if (Array.isArray(payload.tabs) && payload.tabs.length) {
    const clean = payload.tabs.filter((tab) => tab && typeof tab.code === 'string')
    if (clean.length) {
      const tabs = clean.map((tab, i) => {
        const path = typeof tab.path === 'string' && tab.path ? safeProjectPath(tab.path) : ''
        return {
          id: 't' + (i + 1),
          name: path || normalizeFileName(tab.name || `script_${i + 1}.py`),
          ...(path ? { path } : {}),
          code: tab.code,
          baseline: typeof tab.baseline === 'string' ? tab.baseline : tab.code,
          open: tab.open !== false,
        }
      })
      store.tabs.splice(0, store.tabs.length, ...tabs)
      store.project = null
      store.folders.splice(0, store.folders.length)
      const first = tabs.find((tab) => tab.open !== false) || tabs[0]
      loadTab(first)
      saveNow()
    }
  }

  return true
}

const teacherXpNotices = new Set()

function awardActivity(activity, ctx) {
  // Teacher mode is for demonstrating and testing: it never changes the
  // student's XP, stars, badges or achievements on this browser.
  if (isSessionUnlocked()) {
    if (!teacherXpNotices.has(activity.id)) {
      teacherXpNotices.add(activity.id)
      toast(t('learn.teacher_xp_paused'))
    }
    return { first: false, skipped: true }
  }
  const stars = starsFor(activity, ctx)
  const info = completeActivity(activity, { stars, evidence: ctx.evidence }, stars)
  if (!info.first) return info
  toast(t('learn.completed_toast', { title: t(activity.titleKey), xp: info.xp }))
  if (info.badge) toast(t('learn.badge_toast', { name: t(activity.badgeKey) }))
  for (const achievement of info.achievements || []) {
    toast(t('learn.achievement_toast', { name: t(achievement.labelKey) }))
  }
  if (info.leveledUp) toast(t('learn.level_up', { level: info.level }))
  return info
}

function checkActiveActivity() {
  const activity = activityById(learning.activeId)
  if (!activity || learning.activities[activity.id]?.done) return
  const ctx = learningContext()
  if (!evaluateActivity(activity, ctx).ok) return
  awardActivity(activity, ctx)
}

// ---- final learning reports (one per level) --------------------------------
/** Reports saved by the old single-capstone version have no `level`. */
function reportLevelOf(report) {
  const n = Number(report?.level)
  return Number.isFinite(n) && n > 0 ? n : 4
}

/** Finds the learning report of a level (or the first one when level is null). */
export function findLearningReport(level = null) {
  const list = reports.filter((report) => report.learning)
  if (level == null) return list[0] || null
  return list.find((report) => reportLevelOf(report) === Number(level)) || null
}

/** Localized labels used by the report builder and by the identification sync. */
function reportLabels(title = t('learn.report.title')) {
  return {
    title,
    identification: t('learn.report.identification'),
    student: t('learn.report.student'),
    group: t('learn.report.group'),
    date: t('learn.report.date'),
    professor: t('learn.report.professor'),
    subject: t('learn.report.subject'),
    subjectValue: t('learn.report.subject_value'),
    notInformed: t('learn.report.not_informed'),
    introduction: t('learn.report.introduction'),
    development: t('learn.report.development'),
    resultsDiscussion: t('learn.report.results_discussion'),
    activities: t('learn.report.activities'),
    results: t('learn.report.results'),
    figures: t('learn.report.figures'),
    conclusion: t('learn.report.conclusion'),
    references: t('learn.report.references'),
    todo: t('learn.report.todo'),
    none: t('learn.report.none'),
    level: t('learn.report.level'),
    activity: t('learn.report.activity'),
    stars: t('learn.report.stars'),
    xp: t('learn.report.xp'),
  }
}

/**
 * Keeps the report identification in sync with the local profile: the student
 * can fix their name or class after writing the report without losing the text.
 */
export function syncLearningReportIdentity() {
  const list = reports.filter((report) => report.learning)
  if (!list.length) return false
  ensureStudent()
  for (const report of list) {
    report.content = updateReportIdentification(report.content, {
      labels: reportLabels(),
      studentName: student.name || student.id,
      groupName: student.group,
      date: new Date(report.created || Date.now()),
    })
    report.modified = Date.now()
  }
  return true
}

watch(
  () => [student.name, student.group],
  () => { syncLearningReportIdentity() },
)

/**
 * Creates (or reopens) the final report skeleton of a level and opens the
 * reports panel. Each level has its own report, so a student can submit one
 * project per level without overwriting the previous one.
 */
export function createLearningReport(level = 4) {
  const n = Number(level) || 4
  const existing = findLearningReport(n)
  if (existing) {
    openReport(existing.id)
    return { report: existing, created: false }
  }
  const rows = ACTIVITIES
    .filter((activity) => activity.level === n && learning.activities[activity.id]?.done)
    .map((activity) => ({
      level: activity.level,
      track: t(trackById(activity.track).titleKey),
      title: t(activity.titleKey),
      stars: learning.activities[activity.id]?.stars ?? 0,
      xp: activity.xp,
    }))
  const labels = reportLabels(t('learn.report.title_level', { n }))
  ensureStudent()
  const report = {
    id: `rpt_${Date.now()}_${n}`,
    name: t('learn.report.name_level', { n }),
    content: buildLearningReport({
      labels,
      rows,
      captures: captures.slice(0, 3),
      studentName: student.name || student.id,
      groupName: student.group,
    }),
    learning: true,
    level: n,
    finalId: finalActivityForLevel(n)?.id ?? null,
    // Generated reports follow the institutional IFMG layout, so the panel
    // renders the banner and the academic styling without extra steps.
    template: 'ifmg',
    created: Date.now(),
    modified: Date.now(),
  }
  reports.push(report)
  openReport(report.id)
  return { report, created: true }
}

/** Validates the saved report of a level and completes its final project. */
export function submitLearningReport(level = 4) {
  const n = Number(level) || 4
  const activity = finalActivityForLevel(n)
  if (!activity) return { ok: false, results: [] }
  const ctx = learningContext()
  const evaluation = evaluateActivity(activity, ctx)
  if (!evaluation.ok) return { ok: false, results: evaluation.results }
  const info = awardActivity(activity, ctx)
  return { ok: true, info }
}

// ---- frames ----
let latest = null
let fpsCount = 0
let lastTele = 0
let seq = 0
let teleSeq = 0
export function latestFrame() { return latest }

function onFrame(f) {
  latest = f
  seq++
  fpsCount++
  trackEvidence(f)
  // Keep the pause/resume controls honest between the 5 Hz stats updates.
  if (typeof f.running === 'boolean') store.stats.running = f.running
  canvasRef.value?.pushFrame(f)
  if (f.obstacles) { store.sceneCounts.obstacles = f.obstacles.length; store.sceneCounts.recharge = f.recharge?.length || 0 }
  if (f.waypoints) store.sceneCounts.waypoints = f.waypoints.reduce((a, l) => a + l.length, 0)
}
setInterval(() => {
  const now = performance.now()
  const dt = now - lastTele
  lastTele = now
  const fps = Math.round((fpsCount * 1000) / Math.max(dt, 1))
  fpsCount = 0
  if (seq !== teleSeq && latest) {
    teleSeq = seq
    telemetry.value = latest
    const s = store.stats
    s.t = latest.t; s.rtf = latest.realtime_factor ?? 0; s.running = !!latest.running
    s.step = latest.step ?? 0; s.collisions = latest.collisions_total ?? 0
    if (typeof latest.selected === 'number') store.selected = latest.selected
    if (latest.speed != null && latest.speed !== store.speed && !(latest.speed === 0 && store.speed === Infinity)) {
      store.speed = latest.speed === 0 ? Infinity : latest.speed
    }
  }
  store.stats.fps = fps
  checkActiveActivity()
}, 200)

// ---- cursor (rAF) ----
let curRaf = 0
export function setCursor(p) {
  if (curRaf) return
  curRaf = requestAnimationFrame(() => { curRaf = 0; store.cursor.x = p.x; store.cursor.y = p.y })
}

// ---- eventos do cliente ----
function wire() {
  const on = (t, fn) => client.on(t, fn)
  on('boot', (p) => {
    // Pacotes carregados sob demanda durante uma execução não bloqueiam a interface.
    // Depois de pronto, mensagens de carregamento (scipy, imports) não reabrem o estado de boot.
    if (store.boot.ready || client.state === 'running' || client.state === 'stopping' || store.run.state !== 'idle') return
    store.boot.stage = p.stage; store.boot.progress = p.progress ?? 0; store.boot.detail = p.text || ''
    store.boot.ready = false
    store.boot.dismissed = false
  })
  on('restart', () => { store.boot.ready = false; store.boot.progress = 0; store.boot.stage = 'restart'; store.boot.detail = ''; store.boot.dismissed = false })
  on('ready', (p) => {
    store.boot.ready = true
    store.boot.progress = 1
    store.boot.version = p?.pyodide_version || ''
    store.interactive = p?.interactive !== false
    if (store.run.state !== 'idle') store.run.state = 'idle'
  })
  on('stdout', (p) => consoleBus.push('out', p.text))
  on('stderr', (p) => consoleBus.push('err', p.text))
  on('run_started', () => { store.run.state = 'running'; store.hasRun = true; resetRunEvidence() })
  on('scene', (p) => {
    scene.value = markRaw(p)
    
  })
  on('frame', onFrame)
  on('log_data', (p) => {
    logData.value = markRaw(p)
    if (p.open) openWindow('plots')
  })
  on('file', (p) => {
    download(p.name, b64ToBlob(p.b64, p.mime))
    toast(t('toast.file_downloaded', { name: p.name }))
  })
  on('figure', (p) => {
    // Metadados editáveis no visualizador: o título e as legendas criados no
    // matplotlib são carregados nos campos; os valores originais ficam
    // guardados para o visualizador só trocar o que foi alterado.
    const norm = (v) => String(v ?? '').replace(/\s*\n+\s*/g, ' ').trim()
    const plotTitle = norm(p.plot_title)
    const legends = (Array.isArray(p.legends) ? p.legends : []).map((leg) => {
      const title = norm(leg?.title)
      const labels = (Array.isArray(leg?.labels) ? leg.labels : []).map(norm)
      return { title, labels, position: 'original', originalTitle: title, originalLabels: [...labels] }
    }).filter((leg) => leg.title || leg.labels.length)
    store.figures.push({
      png_b64: p.png_b64,
      svg_b64: p.svg_b64 || '',
      name: String(p.title || '').trim() || t('plots.fig_n', { n: store.figures.length + 1 }),
      title: plotTitle,
      titleOriginal: plotTitle,
      legends,
      caption: '',
      captionPos: 'bottom',
      xLabel: '',
      yLabel: '',
      font: 'sans-serif',
      fontSize: 16,
      style: defaultFigureStyle(),
    })
    // Descoberta: uma figura criada por plt.show()/savefig() aparece na
    // aba Figuras em vez de ficar escondida atrás do editor.
    store.layout.centerTab = 'figs'
    if (store.phone) closeSidePanels()
    toast(t('toast.figure_captured', { title: p.title || t('plots.untitled') }))
  })
  on('notice', (p) => {
    // `code` + `params` (Python/worker) são traduzidos aqui; sem tradução, vale o texto em inglês.
    const text = p.code ? tOr('notice.' + p.code, p.params, p.text) : p.text
    toast(text, p.level === 'warn' ? 'warn' : p.level === 'error' ? 'error' : 'info', p.level === 'error' ? 9000 : 5000)
    consoleBus.push('notice', text)
  })
  on('client_config', (p) => {
    // Persiste o YAML atualizado para reaplicá-lo no próximo boot; "reset" volta ao padrão do build.
    if (p?.reset) {
      try { localStorage.removeItem(LS.clientConfig) } catch { /* storage indisponível */ }
    } else if (p?.b64) {
      lsSet(LS.clientConfig, { path: p.path, b64: p.b64 })
    }
  })
  on('finished', (p) => {
    store.run.state = 'idle'
    store.stats.running = false
    files.value = p.files || []
    lastFinished = p
    checkActiveActivity()
    if (p.error) {
      store.error = p.error
      openPanel('right')
      openPanel('bottom', 'problems')
    } else if (p.stopped) {
      consoleBus.push('notice', t('console.stopped'))
    } else {
      consoleBus.push('notice', t('console.finished'))
    }
  })
  on('fatal', (p) => { store.fatal = typeof p === 'string' ? p : (p?.message || p?.text || 'Fatal error while starting Python.') })
}
wire()

export function startClient() {
  const r = client.init()
  if (r?.catch) r.catch((e) => { store.fatal = String(e?.message || e) })
}

export async function readClientFile(path) {
  return client.readFile(path)
}

/** Validates and writes the client config YAML; resolves once the worker confirms. */
export function writeClientConfig(yaml, path = '/hivebr/config/default.yaml') {
  return new Promise((resolve, reject) => {
    if (!client.worker) { reject(new Error('Worker unavailable')); return }
    const off = client.on('config_write', (p) => {
      off()
      if (p?.ok) resolve(p)
      else reject(new Error(p?.error || 'config write failed'))
    })
    if (!client.writeConfig(yaml, path)) { off(); reject(new Error('Worker unavailable')) }
  })
}
export const params = ref(null)

/**
 * Atualiza o formato do aparelho (phone/compact/desktop) e os sinalizadores
 * usados pela interface. É chamada no mount e no resize; também escuta a
 * mudança de ponteiro (mouse x toque) do sistema.
 */
function syncDeviceForm() {
  const form = deviceForm()
  const coarse = !!coarseQuery?.matches
  const changed = form !== store.form
  const wasDesktop = store.form === 'desktop'
  store.coarse = coarse
  store.form = form
  store.phone = form === 'phone'
  store.narrow = form !== 'desktop'

  if (!changed) return false
  if (form === 'desktop') {
    // Ao alargar, devolve os painéis que estavam abertos no desktop.
    const prev = store.layout._desktopPrev
    if (prev) {
      if (typeof prev.leftOpen === 'boolean') store.layout.leftOpen = prev.leftOpen
      if (typeof prev.rightOpen === 'boolean') store.layout.rightOpen = prev.rightOpen
      if (typeof prev.reportsOpen === 'boolean') store.layout.reportsOpen = prev.reportsOpen
      if (typeof prev.bottomOpen === 'boolean') store.layout.bottomOpen = prev.bottomOpen
      delete store.layout._desktopPrev
    }
    delete store.layout._narrowPrev
    return true
  }

  if (wasDesktop) {
    store.layout._desktopPrev = {
      leftOpen: store.layout.leftOpen,
      rightOpen: store.layout.rightOpen,
      reportsOpen: store.layout.reportsOpen,
      bottomOpen: store.layout.bottomOpen,
    }
  }
  // Entrando no modo estreito: fecha os painéis, mas mantém um painel
  // maximizado (editor/relatórios) se o usuário estiver trabalhando nele.
  if (!store.layout.rightMaximized && !store.layout.reportsMaximized) {
    store.layout.leftOpen = false
    store.layout.rightOpen = false
    store.layout.reportsOpen = false
    store.layout.bottomOpen = false
  } else {
    store.layout.leftOpen = false
    store.layout.bottomOpen = false
    store.layout.rightOpen = !!store.layout.rightMaximized
    store.layout.reportsOpen = !!store.layout.reportsMaximized
  }
  if (!store.layout._narrowPrev) {
    store.layout._narrowPrev = { leftOpen: false, rightOpen: false, reportsOpen: false }
  }
  return true
}
export function setNarrow(_v) {
  syncDeviceForm()
}
if (coarseQuery?.addEventListener) coarseQuery.addEventListener('change', () => syncDeviceForm())


// ---- arquivos ----
function projectErrorToast(err) {
  const key = {
    too_large: 'project.too_large',
    too_many_files: 'project.too_many_files',
    empty: 'project.empty',
    no_python: 'project.no_python',
    invalid: 'project.invalid',
  }[err?.code] || 'project.failed'
  const params = { ...(err?.params || {}) }
  if (key === 'project.failed') params.error = String(err?.message || err)
  toast(t(key, params), 'error')
}

/** Opens the file picker that loads a whole .zip project. */
export function openProjectZip() {
  const input = document.createElement('input')
  input.type = 'file'
  input.accept = '.zip,application/zip,application/x-zip-compressed'
  input.style.display = 'none'
  input.addEventListener('cancel', () => input.remove())
  input.onchange = async () => {
    const file = input.files?.[0]
    input.remove()
    if (file) await loadProjectFile(file)
  }
  document.body.appendChild(input)
  input.click()
}

async function loadProjectFile(file) {
  if (store.run.state !== 'idle') { toast(t('toast.wait_python'), 'warn'); return }
  if (!/\.zip$/i.test(file.name) && !/zip/i.test(file.type || '')) {
    toast(t('project.not_zip'), 'warn')
    return
  }
  if (file.size > MAX_PROJECT_BYTES) {
    toast(t('project.too_large', { mb: Math.round(MAX_PROJECT_BYTES / (1024 * 1024)) }), 'error')
    return
  }
  if (store.tabs.length) {
    const ok = await ask({
      title: t('project.replace_title'),
      message: t('project.replace_msg'),
      confirmText: t('project.replace_confirm'),
      danger: true,
    })
    if (!ok) return
  }

  let project
  try {
    project = readProjectZip(await file.arrayBuffer(), file.name)
  } catch (err) {
    projectErrorToast(err)
    return
  }

  // Replace the open tabs with the project tree. Text files keep their relative
  // path in `tab.path`; binary files are stored as assets for the worker.
  store.tabs.splice(0, store.tabs.length)
  store.activeId = null
  tabSeq = 0
  store.folders.splice(0, store.folders.length, ...project.folders)
  for (const entry of project.files) {
    store.tabs.push({
      id: 't' + ++tabSeq,
      name: entry.path,
      path: entry.path,
      code: entry.text,
      baseline: entry.text,
      readonly: false,
      open: entry.path === project.entry,
    })
  }
  const entryTab = store.tabs.find((tab) => tab.path === project.entry) || store.tabs[0]
  const total = project.files.length + project.assets.length
  store.project = {
    name: file.name,
    root: project.root,
    entry: project.entry,
    files: total,
    assets: project.assets,
    created: Date.now(),
  }
  store.error = null
  loadTab(entryTab)
  openPanel('right')
  saveNow()
  toast(t('project.loaded', { name: file.name, count: total }))
}

export function pickFile() {
  const i = document.createElement('input')
  i.type = 'file'
  i.multiple = true
  // `.py` scripts plus common text/data helpers used by a script.
  i.accept = '.py,.txt,.json,.yaml,.yml,.csv,.md,.xml,.ini,.cfg,.toml,text/*'
  i.style.display = 'none'
  i.addEventListener('cancel', () => i.remove())
  i.onchange = async () => {
    const picked = [...(i.files || [])]
    i.remove()
    if (!picked.length) return
    for (const f of picked) addTab(normalizeFileName(f.name), await f.text())
    openPanel('right')
    toast(t('toast.file_opened', { name: picked.map((f) => f.name).join(', ') }))
  }
  document.body.appendChild(i)
  i.click()
}
export function downloadScript(tab = null) {
  if (!tab && !activeTab()) return
  const name = scriptName(tab || activeTab()).split('/').pop()
  const code = tab ? tab.code : store.code
  const type = isPythonFile(name) ? 'text/x-python' : 'text/plain'
  download(name, new Blob([code], { type }))
  if (!tab) saveNow()
}
/** Catálogo no idioma atual (reativo). */
export const catalog = computed(() => getCatalog(locale.value))
