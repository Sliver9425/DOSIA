import * as Speech from 'expo-speech';
import { useCallback, useEffect, useState } from 'react';

/** Lee en voz alta la respuesta del asistente y permite detenerla. */
export function useSpeakAnswer() {
  const [speaking, setSpeaking] = useState(false);

  useEffect(() => () => void Speech.stop(), []);

  const speak = useCallback((text: string) => {
    Speech.stop();
    setSpeaking(true);
    const done = () => setSpeaking(false);
    Speech.speak(text, { language: 'es', rate: 0.9, onDone: done, onStopped: done, onError: done });
  }, []);

  const stop = useCallback(() => {
    Speech.stop();
    setSpeaking(false);
  }, []);

  return { speaking, speak, stop };
}
