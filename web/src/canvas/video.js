// Canvas video recording for the simulation.
//
// The browser encodes the canvas with MediaRecorder, so there is no extra
// dependency and no server round-trip. The clip lives in memory only: starting
// a new recording discards the previous one, which keeps it away from the small
// localStorage quota (videos are much larger than screenshots).

const MIME_CANDIDATES = [
  // MP4 first so the download is directly playable on phones and in video
  // editors. Chrome/Edge only emit MP4 when the stream also has an audio track,
  // so `start()` adds a silent one (see `silentAudioTrack`).
  'video/mp4;codecs=avc1.42E01E',
  'video/mp4;codecs=avc1',
  'video/mp4',
  'video/webm;codecs=vp9',
  'video/webm;codecs=vp8',
  'video/webm',
]

/** Returns the first video container the browser can record, or null. */
export function pickVideoMime(isTypeSupported) {
  if (typeof isTypeSupported !== 'function') return null
  for (const mime of MIME_CANDIDATES) {
    try {
      if (isTypeSupported(mime)) return mime
    } catch {
      /* some browsers throw for unknown types */
    }
  }
  return null
}

export function extensionForMime(mime) {
  return String(mime || '').includes('mp4') ? 'mp4' : 'webm'
}

export function videoFileName(date = new Date(), mime = 'video/webm', base = 'hivebr-simulacao') {
  const pad = (n) => String(n).padStart(2, '0')
  const stamp = `${date.getFullYear()}${pad(date.getMonth() + 1)}${pad(date.getDate())}-${pad(date.getHours())}${pad(date.getMinutes())}${pad(date.getSeconds())}`
  return `${base}-${stamp}.${extensionForMime(mime)}`
}

export function formatDuration(ms) {
  const total = Math.max(0, Math.floor(Number(ms) / 1000))
  const minutes = Math.floor(total / 60)
  const seconds = total % 60
  return `${minutes}:${String(seconds).padStart(2, '0')}`
}

/** True when the browser can record a canvas through MediaRecorder. */
export function canRecordVideo(win = globalThis) {
  return typeof win?.MediaRecorder === 'function'
    && typeof win?.HTMLCanvasElement?.prototype?.captureStream === 'function'
}

/**
 * Records a canvas in real time. The source canvas is copied to a smaller
 * helper canvas (maxWidth) so the file stays small even on high-DPI screens.
 *
 * `onStop(blob, reason)` fires after every stop, including the automatic stop
 * at `maxDurationMs`; the caller can then download or discard the clip.
 */
export function createCanvasRecorder({
  getCanvas,
  fps = 30,
  maxWidth = 1280,
  bitsPerSecond = 2_500_000,
  maxDurationMs = 120_000,
  onTick = null,
  onStop = null,
  win = globalThis,
} = {}) {
  const supported = canRecordVideo(win)
  let mime = supported
    ? pickVideoMime((type) => win.MediaRecorder.isTypeSupported(type))
    : null

  let recorder = null
  let stream = null
  let aux = null
  let auxCtx = null
  let audioCtx = null
  let raf = 0
  let ticker = 0
  let startedAt = 0
  let chunks = []
  let blob = null
  let url = ''
  let recording = false
  let disposed = false

  const canRecord = (type) => {
    try {
      return win.MediaRecorder.isTypeSupported(type)
    } catch {
      return false
    }
  }

  /** Silent audio track: Chrome/Edge need it to actually emit MP4 data. */
  function silentAudioTrack() {
    const AudioCtor = win?.AudioContext || win?.webkitAudioContext
    if (typeof AudioCtor !== 'function') return null
    try {
      audioCtx = new AudioCtor()
      const osc = audioCtx.createOscillator()
      const gain = audioCtx.createGain()
      const dest = audioCtx.createMediaStreamDestination()
      gain.gain.value = 0
      osc.connect(gain)
      gain.connect(dest)
      osc.start()
      const track = dest.stream.getAudioTracks?.()[0] || null
      if (track) return track
    } catch {
      /* fall through to the webm fallback */
    }
    stopAudio()
    return null
  }

  function stopAudio() {
    if (audioCtx) {
      try { audioCtx.close?.() } catch { /* already closed */ }
      audioCtx = null
    }
  }

  const requestFrame = typeof win?.requestAnimationFrame === 'function'
    ? (cb) => win.requestAnimationFrame(cb)
    : (cb) => win.setTimeout(cb, Math.max(8, Math.round(1000 / fps)))
  const cancelFrame = typeof win?.cancelAnimationFrame === 'function'
    ? (id) => win.cancelAnimationFrame(id)
    : (id) => win.clearTimeout(id)

  function discard() {
    stopAudio()
    if (url) {
      win.URL?.revokeObjectURL?.(url)
      url = ''
    }
    blob = null
  }

  function sizeFor(canvas) {
    const w = canvas?.width || 0
    const h = canvas?.height || 0
    if (!w || !h) return { width: 0, height: 0 }
    const scale = Math.min(1, maxWidth / w)
    return {
      width: Math.max(2, Math.round(w * scale)),
      height: Math.max(2, Math.round(h * scale)),
    }
  }

  function drawFrame() {
    if (!recording || !auxCtx) return
    const canvas = getCanvas?.()
    if (canvas && canvas.width && canvas.height) {
      auxCtx.drawImage(canvas, 0, 0, aux.width, aux.height)
    }
    raf = requestFrame(drawFrame)
  }

  function stopTicker() {
    if (ticker) {
      win.clearInterval(ticker)
      ticker = 0
    }
    if (raf) {
      cancelFrame(raf)
      raf = 0
    }
  }

  function start() {
    if (!supported || recording) return false
    const canvas = getCanvas?.()
    if (!canvas) return false
    discard()
    const { width, height } = sizeFor(canvas)
    if (!width || !height) return false
    aux = win.document.createElement('canvas')
    aux.width = width
    aux.height = height
    auxCtx = aux.getContext('2d')
    if (!auxCtx) return false
    stream = aux.captureStream(fps)
    if (String(mime).includes('mp4')) {
      const track = silentAudioTrack()
      if (track) {
        stream.addTrack(track)
      } else {
        // A browser that advertises MP4 but cannot mux without audio would
        // otherwise produce an empty file; fall back to the WebM stream.
        const fallback = pickVideoMime((type) => !type.includes('mp4') && canRecord(type))
        if (fallback) mime = fallback
      }
    }
    chunks = []
    try {
      recorder = new win.MediaRecorder(stream, {
        ...(mime ? { mimeType: mime } : {}),
        videoBitsPerSecond: bitsPerSecond,
      })
    } catch {
      recorder = null
      stream?.getTracks?.().forEach((track) => track.stop())
      stream = null
      stopAudio()
      return false
    }
    recorder.ondataavailable = (event) => {
      if (event.data && event.data.size) chunks.push(event.data)
    }
    recorder.onstop = () => {
      if (disposed) return
      blob = new Blob(chunks, { type: mime || 'video/webm' })
      chunks = []
      if (win.URL?.createObjectURL) url = win.URL.createObjectURL(blob)
      stream?.getTracks?.().forEach((track) => track.stop())
      stream = null
      stopAudio()
      onTick?.(0)
      onStop?.(blob)
    }
    recording = true
    startedAt = Date.now()
    recorder.start(1000)
    drawFrame()
    ticker = win.setInterval(() => {
      const elapsed = Date.now() - startedAt
      onTick?.(elapsed)
      if (elapsed >= maxDurationMs) stop()
    }, 250)
    return true
  }

  function stop() {
    if (!recording || !recorder) return Promise.resolve(blob)
    recording = false
    stopTicker()
    const current = recorder
    recorder = null
    return new Promise((resolve) => {
      current.onstop = () => {
        if (disposed) {
          resolve(null)
          return
        }
        blob = new Blob(chunks, { type: mime || 'video/webm' })
        chunks = []
        if (win.URL?.createObjectURL) url = win.URL.createObjectURL(blob)
        stream?.getTracks?.().forEach((track) => track.stop())
        stream = null
        stopAudio()
        onTick?.(0)
        onStop?.(blob)
        resolve(blob)
      }
      try {
        current.stop()
      } catch {
        resolve(blob)
      }
    })
  }

  function download(name = null) {
    if (!blob || !blob.size) return false
    const href = url || win.URL.createObjectURL(blob)
    const a = win.document.createElement('a')
    a.href = href
    a.download = name || videoFileName(new Date(), mime)
    a.click()
    if (!url) win.setTimeout(() => win.URL.revokeObjectURL(href), 0)
    return true
  }

  function dispose() {
    disposed = true
    const pending = stop()
    stopTicker()
    discard()
    aux = null
    auxCtx = null
    return pending
  }

  return {
    supported: supported && !!mime,
    get recording() { return recording },
    get blob() { return blob },
    get url() { return url },
    get mime() { return mime },
    start,
    stop,
    download,
    discard,
    dispose,
  }
}
