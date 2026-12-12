import test from 'node:test'
import assert from 'node:assert/strict'

import {
  pickVideoMime, extensionForMime, videoFileName, formatDuration, canRecordVideo,
} from '../../src/canvas/video.js'

test('video mime selection prefers mp4 and falls back to webm', () => {
  assert.equal(pickVideoMime((type) => type === 'video/mp4'), 'video/mp4')
  assert.equal(pickVideoMime((type) => type === 'video/webm;codecs=vp9'), 'video/webm;codecs=vp9')
  assert.equal(pickVideoMime((type) => type === 'video/webm;codecs=vp8'), 'video/webm;codecs=vp8')
  assert.equal(pickVideoMime((type) => type === 'video/webm'), 'video/webm')
  assert.equal(pickVideoMime(() => false), null)
  assert.equal(pickVideoMime(null), null)
  // Prefers H.264/MP4 when everything is available.
  assert.equal(pickVideoMime(() => true), 'video/mp4;codecs=avc1.42E01E')
  // A browser that throws for a type is skipped.
  assert.equal(
    pickVideoMime((type) => {
      if (type.includes('vp9')) throw new Error('unsupported')
      return type === 'video/webm'
    }),
    'video/webm',
  )
})

test('video file name and duration are predictable', () => {
  const date = new Date(2026, 11, 2, 3, 4, 5)
  assert.equal(videoFileName(date, 'video/webm;codecs=vp9'), 'hivebr-simulacao-20261202-030405.webm')
  assert.equal(videoFileName(date, 'video/mp4', 'hivebr-simulation'), 'hivebr-simulation-20261202-030405.mp4')
  assert.equal(extensionForMime('video/webm;codecs=vp8'), 'webm')
  assert.equal(extensionForMime('video/mp4'), 'mp4')
  assert.equal(extensionForMime(null), 'webm')
  assert.equal(formatDuration(0), '0:00')
  assert.equal(formatDuration(65_000), '1:05')
  assert.equal(formatDuration(120_000), '2:00')
  assert.equal(formatDuration(-5), '0:00')
})

test('video support requires MediaRecorder and canvas captureStream', () => {
  assert.equal(canRecordVideo({}), false)
  assert.equal(canRecordVideo({
    MediaRecorder: function MediaRecorder() {},
    HTMLCanvasElement: { prototype: { captureStream() {} } },
  }), true)
  assert.equal(canRecordVideo({
    MediaRecorder: function MediaRecorder() {},
  }), false)
})
