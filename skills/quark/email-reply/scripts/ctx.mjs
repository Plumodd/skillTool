import { createRequire } from 'node:module'

const require = createRequire(import.meta.url)
const { ctx: baseCtx } = require('@ali/qwen-agent-skill-sdk')
export const ctx = baseCtx
