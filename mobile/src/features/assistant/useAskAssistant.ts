import { useCallback, useEffect, useRef, useState } from 'react';

import { env } from '@/config/env';
import { apiClient } from '@/services/api/instance';
import {
  AskError,
  createAssistantService,
  createMockAssistantService,
  type AskFailure,
  type AskResponse,
  type AssistantService,
} from './assistantService';

export type AskState =
  | { status: 'idle' }
  | { status: 'sending'; question: string }
  | { status: 'answered'; question: string; answer: AskResponse }
  | { status: 'error'; question: string; reason: AskFailure };

let defaultService: AssistantService | null = null;
function getDefaultService(): AssistantService {
  defaultService ??= env.assistantMock ? createMockAssistantService() : createAssistantService(apiClient);
  return defaultService;
}

export function useAskAssistant(service?: AssistantService) {
  const [state, setState] = useState<AskState>({ status: 'idle' });
  const controllerRef = useRef<AbortController | null>(null);

  // Cancela la petición pendiente si la pantalla se cierra.
  useEffect(() => () => controllerRef.current?.abort(), []);

  const ask = useCallback(
    async (question: string) => {
      controllerRef.current?.abort();
      const controller = new AbortController();
      controllerRef.current = controller;
      setState({ status: 'sending', question });
      try {
        const answer = await (service ?? getDefaultService()).ask(question, controller.signal);
        if (!controller.signal.aborted) setState({ status: 'answered', question, answer });
      } catch (error) {
        if (controller.signal.aborted) return;
        const reason = error instanceof AskError ? error.reason : 'server';
        setState({ status: 'error', question, reason });
      }
    },
    [service],
  );

  const reset = useCallback(() => {
    controllerRef.current?.abort();
    setState({ status: 'idle' });
  }, []);

  return { state, ask, reset };
}
