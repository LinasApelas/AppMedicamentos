import Constants from 'expo-constants';
import { Platform } from 'react-native';

export type FonteAssistente = { id: string; question: string; page: number };
export type RespostaAssistente = {
  conversation_id: string;
  answer: string;
  sources: FonteAssistente[];
  status: 'answered' | 'not_found' | 'blocked' | 'greeting';
};

const metro = Constants.expoConfig?.hostUri;
const host = Platform.OS === 'web' && typeof window !== 'undefined'
  ? window.location.hostname
  : metro ? new URL(`http://${metro}`).hostname
  : Platform.OS === 'android' ? '10.0.2.2' : 'localhost';
// Serviço independente do Spring Boot. Nenhuma chave ou sessão de conta é enviada.
export const ASSISTENTE_URL = (process.env.EXPO_PUBLIC_AI_AGENT_URL || `http://${host}:8000`).replace(/\/+$/, '');

export class ErroAssistente extends Error {
  constructor(message: string, public status = 0) { super(message); this.name = 'ErroAssistente'; }
}

function mensagemErro(status: number): string {
  if (status === 410) return 'A conversa expirou e o histórico foi reiniciado. Envie sua pergunta novamente.';
  if (status === 429) return 'Você enviou muitas perguntas. Aguarde um minuto e tente novamente.';
  if (status === 409) return 'Aguarde a resposta anterior antes de enviar outra pergunta.';
  if (status === 422 || status === 413) return 'Confira a pergunta: use de 1 a 1.000 caracteres.';
  return 'O assistente está indisponível no momento. Tente novamente em instantes.';
}

function validarResposta(data: unknown): data is RespostaAssistente {
  if (!data || typeof data !== 'object') return false;
  const value = data as Partial<RespostaAssistente>;
  return typeof value.conversation_id === 'string' && /^[A-Za-z0-9_-]{43}$/.test(value.conversation_id)
    && typeof value.answer === 'string' && value.answer.length > 0 && value.answer.length <= 4000
    && ['answered', 'not_found', 'blocked', 'greeting'].includes(value.status ?? '')
    && Array.isArray(value.sources) && value.sources.length <= 2 && value.sources.every(source =>
      source && typeof source.id === 'string' && typeof source.question === 'string'
      && Number.isInteger(source.page) && source.page > 0);
}

export async function perguntarAssistente(
  message: string, conversationId?: string, signal?: AbortSignal,
): Promise<RespostaAssistente> {
  const trimmed = message.trim();
  if (!trimmed || trimmed.length > 1000) throw new ErroAssistente(mensagemErro(422), 422);
  const controller = new AbortController();
  const cancel = () => controller.abort();
  if (signal?.aborted) controller.abort();
  signal?.addEventListener('abort', cancel, { once: true });
  const timeout = setTimeout(cancel, 55_000);
  try {
    const response = await fetch(`${ASSISTENTE_URL}/chat`, {
      method: 'POST', credentials: 'omit',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: trimmed, ...(conversationId ? { conversation_id: conversationId } : {}) }),
      signal: controller.signal,
    });
    if (!response.ok) throw new ErroAssistente(mensagemErro(response.status), response.status);
    const data: unknown = await response.json();
    if (!validarResposta(data)) throw new ErroAssistente('O assistente enviou uma resposta inválida. Tente novamente.');
    return data;
  } catch (error) {
    if (signal?.aborted) throw error;
    if (error instanceof ErroAssistente) throw error;
    throw new ErroAssistente(controller.signal.aborted
      ? 'O assistente demorou para responder. Tente novamente.'
      : 'Não foi possível conectar ao assistente. Confira sua internet e tente novamente.');
  } finally {
    clearTimeout(timeout);
    signal?.removeEventListener('abort', cancel);
  }
}

export async function encerrarConversa(conversationId: string): Promise<void> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 5000);
  try {
    const response = await fetch(`${ASSISTENTE_URL}/conversations/forget`, {
      method: 'POST', credentials: 'omit', signal: controller.signal,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ conversation_id: conversationId }),
    });
    if (!response.ok) throw new ErroAssistente(mensagemErro(response.status), response.status);
  } finally { clearTimeout(timer); }
}
