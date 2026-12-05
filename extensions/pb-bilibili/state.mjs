// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
import { parse } from './vendor/acorn.mjs'

// Decode the site's serialized Pinia data, not its program. No server code is
// evaluated: only literal trees or a literal-return IIFE are supported.
export function decodeState(source) {
  if (typeof source !== 'string' || source.length > 512 * 1024) return null
  let remaining = 50000
  function data(node, bindings = new Map(), depth = 0) {
    if (!node || --remaining < 0 || depth > 64) throw Error('state limit')
    const visit = value => data(value, bindings, depth + 1)
    if (node.type === 'Literal' && !node.regex && !node.bigint &&
        (node.value === null || ['string', 'number', 'boolean'].includes(typeof node.value))) return node.value
    if (node.type === 'Identifier') {
      if (bindings.has(node.name)) return bindings.get(node.name)
      if (node.name === 'undefined') return undefined
      if (node.name === 'NaN') return NaN
      if (node.name === 'Infinity') return Infinity
    }
    if (node.type === 'UnaryExpression' && ['-', '+', '!', 'void'].includes(node.operator)) {
      const value = visit(node.argument)
      if (value !== null && typeof value === 'object') throw Error('non-scalar unary')
      return node.operator === '-' ? -value : node.operator === '+' ? +value : node.operator === '!' ? !value : undefined
    }
    if (node.type === 'ArrayExpression') return node.elements.map(value => value ? visit(value) : undefined)
    if (node.type === 'ObjectExpression') {
      const result = Object.create(null)
      for (const property of node.properties) {
        if (property.type !== 'Property' || property.kind !== 'init' || property.method || property.computed) throw Error('non-data property')
        const key = property.key.type === 'Identifier' ? property.key.name : property.key.type === 'Literal' ? String(property.key.value) : null
        if (key === null || ['__proto__', 'constructor', 'prototype'].includes(key)) throw Error('unsafe key')
        result[key] = visit(property.value)
      }
      return result
    }
    throw Error('non-data node')
  }
  try {
    const ast = parse(source, { ecmaVersion: 2022 })
    if (ast.body.length !== 1 || ast.body[0].type !== 'ExpressionStatement') return null
    const assignment = ast.body[0].expression, left = assignment.left
    if (assignment.type !== 'AssignmentExpression' || assignment.operator !== '=' || left?.type !== 'MemberExpression' ||
        left.computed || left.object.type !== 'Identifier' || left.object.name !== 'window' || left.property.name !== '__pinia') return null
    const expression = assignment.right
    if (expression.type !== 'CallExpression') return data(expression)
    const fn = expression.callee
    if (fn.type !== 'FunctionExpression' || fn.async || fn.generator || fn.id || fn.params.length > 2048 ||
        fn.params.length !== expression.arguments.length || fn.body.body.length !== 1 || fn.body.body[0].type !== 'ReturnStatement') return null
    const bindings = new Map()
    for (let i = 0; i < fn.params.length; i++) {
      if (fn.params[i].type !== 'Identifier' || bindings.has(fn.params[i].name)) return null
      bindings.set(fn.params[i].name, data(expression.arguments[i]))
    }
    return data(fn.body.body[0].argument, bindings)
  } catch (_) { return null }
}

export function searchRows(source, page) {
  const state = decodeState(source), result = state?.searchTypeResponse?.searchTypeResponse
  // The all-search response may contain recommendations and a different sort.
  // Use only the dedicated video response for this exact requested page.
  if (!result || result.page !== page || !Array.isArray(result.result) || result.result.length > 100 ||
      !Number.isInteger(result.pagesize) || result.pagesize < 1 || result.pagesize > 100) return null
  return result.result
}
