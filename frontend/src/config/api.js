/**
 * API配置文件
 *
 * 安全约定：
 * - 所有密钥都从 Vite 环境变量读取（frontend/.env.local），不要写进源码；
 * - 以 VITE_ 开头的变量会被打包进前端代码，仍然不能放真正的“服务端密钥”，
 *   生产环境应改为“前端请求自己的后端 -> 后端代理调用 AI 服务”；
 * - 仓库里曾提交过一个明文 API Key，请到服务商控制台吊销并重新生成。
 *
 * 使用方式：复制 frontend/.env.example 为 frontend/.env.local，填入自己的值。
 */

// API基础URL配置
export const apiConfig = {
  // 后端API基础URL（可通过 VITE_API_BASE_URL 覆盖）
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000',
}

// AI 问答配置
export const aiChatConfig = {
  // OpenAI 兼容的 Chat Completions 地址
  apiEndpoint: import.meta.env.VITE_AI_API_ENDPOINT || 'https://api.moonshot.cn/v1/chat/completions',

  // API Key 只从环境变量读取；未配置时 AIChat 会提示“API Key未配置”
  apiKey: import.meta.env.VITE_AI_API_KEY || '',

  // 使用的模型
  model: import.meta.env.VITE_AI_MODEL || 'kimi-k3',
}
