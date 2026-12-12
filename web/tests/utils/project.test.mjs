// Unit tests for the .zip project reader used by the browser edition.
import test from 'node:test'
import assert from 'node:assert/strict'
import { zipSync, strToU8 } from 'fflate'
import {
  ProjectZipError, projectEntry, readProjectZip, stripCommonRoot,
} from '../../src/utils/project.js'

const zip = (files) => zipSync(Object.fromEntries(
  Object.entries(files).map(([name, value]) => [name, typeof value === 'string' ? strToU8(value) : value]),
))

test('stripCommonRoot removes the wrapping folder of an archive', () => {
  assert.deepEqual(
    stripCommonRoot(['project/main.py', 'project/config/default.yaml']),
    { root: 'project', paths: ['main.py', 'config/default.yaml'] },
  )
  assert.deepEqual(
    stripCommonRoot(['main.py', 'config/default.yaml']),
    { root: '', paths: ['main.py', 'config/default.yaml'] },
  )
})

test('projectEntry prefers main.py and then the shallowest script', () => {
  assert.equal(projectEntry(['pkg/helper.py', 'main.py', 'src/app.py']), 'main.py')
  assert.equal(projectEntry(['pkg/deep/helper.py', 'src/app.py']), 'src/app.py')
  assert.equal(projectEntry(['pkg/helper.py', 'run.py']), 'run.py')
  assert.equal(projectEntry(['pkg/__init__.py']), null)
})

test('readProjectZip keeps folders, text files and binary assets', () => {
  const project = readProjectZip(zip({
    'demo/main.py': 'from helper import VALUE\nprint(VALUE)\n',
    'demo/helper.py': 'VALUE = 42\n',
    'demo/config/default.yaml': 'speed: 1\n',
    'demo/images/logo.png': new Uint8Array([137, 80, 78, 71]),
    'demo/__pycache__/helper.pyc': new Uint8Array([0, 1, 2]),
    'demo/.DS_Store': new Uint8Array([0]),
  }), 'demo.zip')

  assert.equal(project.root, 'demo')
  assert.equal(project.entry, 'main.py')
  assert.deepEqual(project.files.map((f) => f.path), ['config/default.yaml', 'helper.py', 'main.py'])
  assert.deepEqual(project.assets.map((a) => a.path), ['images/logo.png'])
  assert.equal(project.files.find((f) => f.path === 'config/default.yaml').text, 'speed: 1\n')
})

test('readProjectZip rejects archives without Python or without files', () => {
  assert.throws(
    () => readProjectZip(zip({ 'notes.txt': 'hello' })),
    (err) => err instanceof ProjectZipError && err.code === 'no_python',
  )
  assert.throws(
    () => readProjectZip(zip({})),
    (err) => err instanceof ProjectZipError && err.code === 'empty',
  )
  assert.throws(
    () => readProjectZip(new Uint8Array([1, 2, 3])),
    (err) => err instanceof ProjectZipError && err.code === 'invalid',
  )
})
