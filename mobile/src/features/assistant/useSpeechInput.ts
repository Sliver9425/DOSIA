import { useCallback, useEffect, useRef, useState } from 'react';

// El módulo nativo no existe en Expo Go: si no se puede cargar, la voz queda
// "no disponible" y la pantalla ofrece el campo de texto.
type SpeechModule = typeof import('expo-speech-recognition');
let speech: SpeechModule | null = null;
try {
  speech = require('expo-speech-recognition') as SpeechModule;
} catch {
  speech = null;
}

export type SpeechStatus = 'idle' | 'listening' | 'unavailable' | 'denied' | 'error';

const PREFERRED_LOCALE = 'es-EC';
const FALLBACK_LOCALE = 'es';

async function pickLocale(module: SpeechModule['ExpoSpeechRecognitionModule']): Promise<string> {
  try {
    const { locales } = await module.getSupportedLocales({});
    if (locales.includes(PREFERRED_LOCALE)) return PREFERRED_LOCALE;
    return locales.find((l) => l === FALLBACK_LOCALE || l.startsWith(`${FALLBACK_LOCALE}-`)) ?? FALLBACK_LOCALE;
  } catch {
    return PREFERRED_LOCALE;
  }
}

/** Reconocimiento de voz en español. El texto reconocido se entrega con onTranscript para poder corregirlo. */
export function useSpeechInput(onTranscript: (text: string) => void) {
  const [status, setStatus] = useState<SpeechStatus>('idle');
  const onTranscriptRef = useRef(onTranscript);
  onTranscriptRef.current = onTranscript;

  useEffect(() => {
    const module = speech?.ExpoSpeechRecognitionModule;
    if (!module) return;
    const subscriptions = [
      module.addListener('result', (event) => {
        const text = event.results[0]?.transcript;
        if (text) onTranscriptRef.current(text);
      }),
      module.addListener('end', () => setStatus((s) => (s === 'listening' ? 'idle' : s))),
      module.addListener('error', (event) => {
        if (event.error === 'not-allowed') setStatus('denied');
        else if (event.error === 'aborted' || event.error === 'no-speech') setStatus('idle');
        else if (event.error === 'service-not-allowed' || event.error === 'language-not-supported') setStatus('unavailable');
        else setStatus('error');
      }),
    ];
    return () => {
      subscriptions.forEach((s) => s.remove());
      module.abort();
    };
  }, []);

  const start = useCallback(async () => {
    const module = speech?.ExpoSpeechRecognitionModule;
    if (!module || !module.isRecognitionAvailable()) {
      setStatus('unavailable');
      return;
    }
    const permission = await module.requestPermissionsAsync();
    if (!permission.granted) {
      setStatus('denied');
      return;
    }
    const lang = await pickLocale(module);
    setStatus('listening');
    module.start({ lang, interimResults: true, continuous: false });
  }, []);

  const stop = useCallback(() => {
    speech?.ExpoSpeechRecognitionModule.stop();
    setStatus('idle');
  }, []);

  return { status, start, stop };
}
