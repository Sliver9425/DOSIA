import { Redirect } from 'expo-router';
import { LogOut, Mic, MicOff, Send, Square, TriangleAlert, Volume2 } from 'lucide-react-native';
import { useEffect, useRef, useState, type ComponentRef } from 'react';
import {
  AccessibilityInfo,
  ActivityIndicator,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { MAX_QUESTION_LENGTH } from '@/features/assistant/assistantService';
import { askMessages, QUICK_QUESTIONS, voiceMessages } from '@/features/assistant/messages';
import { useAskAssistant } from '@/features/assistant/useAskAssistant';
import { useSpeakAnswer } from '@/features/assistant/useSpeakAnswer';
import { useSpeechInput } from '@/features/assistant/useSpeechInput';
import { useAuth } from '@/features/auth/AuthProvider';
import { palette } from '@/ui/palette';

export default function AskScreen() {
  const { status, signOut } = useAuth();
  const { state, ask } = useAskAssistant();
  const [text, setText] = useState('');
  const inputRef = useRef<ComponentRef<typeof TextInput>>(null);
  // El texto reconocido va al campo para que la persona lo revise antes de enviarlo.
  const voice = useSpeechInput(setText);
  const reader = useSpeakAnswer();
  const listening = voice.status === 'listening';
  const voiceProblem =
    voice.status === 'unavailable' || voice.status === 'denied' || voice.status === 'error'
      ? voiceMessages[voice.status]
      : null;

  const sending = state.status === 'sending';
  const answer = state.status === 'answered' ? state.answer : null;
  const danger = answer?.is_danger_alert ?? false;

  // Anuncia la alerta al lector de pantalla en cuanto aparece.
  useEffect(() => {
    if (danger && answer) {
      AccessibilityInfo.announceForAccessibility(`Interacción peligrosa. ${answer.answer_text}`);
    }
  }, [danger, answer]);

  if (status === 'signedOut') return <Redirect href="/login" />;

  function send(question: string) {
    if (sending) return;
    if (listening) voice.stop();
    reader.stop();
    setText(question);
    ask(question);
  }

  async function handleMic() {
    if (listening) {
      voice.stop();
      return;
    }
    reader.stop();
    await voice.start();
  }

  const listenButton = answer && (
    <Pressable
      style={styles.listenButton}
      onPress={() => (reader.speaking ? reader.stop() : reader.speak(answer.answer_text))}
      accessibilityRole="button"
      accessibilityLabel={reader.speaking ? 'Detener lectura' : 'Escuchar respuesta'}
    >
      {reader.speaking ? <Square color={palette.primary} size={24} /> : <Volume2 color={palette.primary} size={24} />}
      <Text style={styles.listenText}>{reader.speaking ? 'Detener' : 'Escuchar respuesta'}</Text>
    </Pressable>
  );

  return (
    <SafeAreaView style={styles.safe}>
      <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
        <View style={styles.header}>
          <Text style={styles.title} accessibilityRole="header">
            Preguntar
          </Text>
          <Pressable
            onPress={signOut}
            style={styles.headerButton}
            accessibilityRole="button"
            accessibilityLabel="Cerrar sesión"
          >
            <LogOut color={palette.primary} size={28} />
          </Pressable>
        </View>

        {danger && answer && (
          <View style={styles.alert} accessibilityRole="alert" accessibilityLiveRegion="assertive">
            <View style={styles.alertHeader}>
              <TriangleAlert color={palette.alert} size={32} />
              <Text style={styles.alertTitle}>Interacción peligrosa</Text>
            </View>
            <Text style={styles.alertText}>{answer.answer_text}</Text>
            {listenButton}
          </View>
        )}

        <Pressable
          style={[styles.micBlock, listening && styles.micBlockActive]}
          onPress={handleMic}
          disabled={sending}
          accessibilityRole="button"
          accessibilityLabel={listening ? 'Escuchando. Toca para detener' : 'Toca y pregunta sobre tus pastillas'}
          accessibilityState={{ busy: listening, disabled: sending }}
        >
          <View style={[styles.micCircle, listening && styles.micCircleActive]}>
            {listening ? <MicOff color={palette.onPrimary} size={48} /> : <Mic color={palette.onPrimary} size={48} />}
          </View>
          {/* El estado se dice con texto, no solo con color. */}
          <Text style={styles.micText} accessibilityLiveRegion="polite">
            {listening ? 'Escuchando… toca para detener' : 'Toca y pregunta sobre tus pastillas'}
          </Text>
        </Pressable>

        {voiceProblem && (
          <View style={styles.errorBox} accessibilityRole="alert" accessibilityLiveRegion="polite">
            <Text style={styles.errorText}>{voiceProblem}</Text>
          </View>
        )}

        <Text style={styles.label} nativeID="question-label">
          O escribe tu pregunta
        </Text>
        <View style={styles.inputRow}>
          <TextInput
            ref={inputRef}
            style={styles.input}
            value={text}
            onChangeText={setText}
            maxLength={MAX_QUESTION_LENGTH}
            multiline
            accessibilityLabel="Tu pregunta"
            accessibilityLabelledBy="question-label"
            editable={!sending}
          />
          <Pressable
            style={[styles.sendButton, sending && styles.disabled]}
            onPress={() => send(text)}
            disabled={sending}
            accessibilityRole="button"
            accessibilityLabel="Enviar pregunta"
            accessibilityState={{ disabled: sending, busy: sending }}
          >
            <Send color={palette.onPrimary} size={28} />
          </Pressable>
        </View>

        {sending && (
          <View style={styles.statusRow} accessibilityLiveRegion="polite">
            <ActivityIndicator size="large" color={palette.primary} />
            <Text style={styles.statusText}>Buscando la respuesta…</Text>
          </View>
        )}

        {state.status === 'error' && (
          <View style={styles.errorBox} accessibilityRole="alert" accessibilityLiveRegion="polite">
            <Text style={styles.errorText}>{askMessages[state.reason]}</Text>
          </View>
        )}

        {answer && !danger && (
          <View style={styles.card} accessibilityLiveRegion="polite">
            <Text style={styles.cardQuestion}>{state.status === 'answered' ? state.question : ''}</Text>
            <Text style={styles.cardAnswer}>{answer.answer_text}</Text>
            {listenButton}
          </View>
        )}

        <Text style={styles.sectionTitle} accessibilityRole="header">
          Preguntas rápidas
        </Text>
        {QUICK_QUESTIONS.map((question) => (
          <Pressable
            key={question}
            style={[styles.quick, sending && styles.disabled]}
            onPress={() => send(question)}
            disabled={sending}
            accessibilityRole="button"
            accessibilityLabel={question}
          >
            <Text style={styles.quickText}>{question}</Text>
          </Pressable>
        ))}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: palette.background },
  content: { padding: 24, gap: 16 },
  header: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  title: { fontSize: 32, fontWeight: '700', color: palette.text },
  headerButton: { minWidth: 56, minHeight: 56, alignItems: 'center', justifyContent: 'center' },
  alert: {
    backgroundColor: palette.alertBackground,
    borderLeftWidth: 6,
    borderLeftColor: palette.alert,
    borderRadius: 12,
    padding: 16,
    gap: 8,
  },
  alertHeader: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  alertTitle: { fontSize: 24, fontWeight: '700', color: palette.alertText },
  alertText: { fontSize: 22, color: palette.alertText, lineHeight: 30 },
  micBlock: {
    backgroundColor: palette.surface,
    borderRadius: 16,
    padding: 24,
    alignItems: 'center',
    gap: 16,
  },
  micCircle: {
    width: 112,
    height: 112,
    borderRadius: 56,
    backgroundColor: palette.primary,
    alignItems: 'center',
    justifyContent: 'center',
  },
  micBlockActive: { borderWidth: 3, borderColor: palette.primary },
  micCircleActive: { backgroundColor: palette.alert },
  micText: { fontSize: 22, fontWeight: '600', color: palette.text, textAlign: 'center' },
  listenButton: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    minHeight: 56,
    alignSelf: 'flex-start',
    paddingHorizontal: 4,
  },
  listenText: { fontSize: 20, fontWeight: '700', color: palette.primary, textDecorationLine: 'underline' },
  label: { fontSize: 22, fontWeight: '600', color: palette.text },
  inputRow: { flexDirection: 'row', gap: 8, alignItems: 'stretch' },
  input: {
    flex: 1,
    minHeight: 64,
    fontSize: 22,
    color: palette.text,
    backgroundColor: palette.surface,
    borderWidth: 2,
    borderColor: palette.border,
    borderRadius: 12,
    paddingHorizontal: 16,
    paddingVertical: 12,
  },
  sendButton: {
    width: 64,
    minHeight: 64,
    borderRadius: 12,
    backgroundColor: palette.primary,
    alignItems: 'center',
    justifyContent: 'center',
  },
  disabled: { opacity: 0.5 },
  statusRow: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  statusText: { fontSize: 22, color: palette.text },
  errorBox: { backgroundColor: palette.alertBackground, borderRadius: 12, padding: 16 },
  errorText: { fontSize: 22, color: palette.alertText },
  card: { backgroundColor: palette.surface, borderRadius: 16, padding: 20, gap: 8 },
  cardQuestion: { fontSize: 18, color: palette.textMuted },
  cardAnswer: { fontSize: 22, color: palette.text, lineHeight: 30 },
  sectionTitle: { fontSize: 24, fontWeight: '700', color: palette.text, marginTop: 8 },
  quick: {
    minHeight: 64,
    backgroundColor: palette.surface,
    borderWidth: 2,
    borderColor: palette.primary,
    borderRadius: 12,
    paddingHorizontal: 16,
    justifyContent: 'center',
  },
  quickText: { fontSize: 22, fontWeight: '600', color: palette.primary },
});
