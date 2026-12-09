import { Redirect } from 'expo-router';
import { useState } from 'react';
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { useAuth } from '@/features/auth/AuthProvider';
import { authMessages } from '@/features/auth/messages';
import { palette } from '@/ui/palette';

export default function LoginScreen() {
  const { status, error, signIn } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [missingFields, setMissingFields] = useState(false);

  if (status === 'signedIn') return <Redirect href="/" />;

  const message = missingFields ? authMessages.missing_fields : error ? authMessages[error] : null;

  async function handleSubmit() {
    if (submitting) return;
    if (!email.trim() || !password) {
      setMissingFields(true);
      return;
    }
    setMissingFields(false);
    setSubmitting(true);
    await signIn(email, password);
    setSubmitting(false);
  }

  return (
    <SafeAreaView style={styles.safe}>
      <KeyboardAvoidingView style={styles.flex} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
          <Text style={styles.title} accessibilityRole="header">
            Entrar a Dosia
          </Text>

          <Text style={styles.label} nativeID="email-label">
            Correo
          </Text>
          <TextInput
            style={styles.input}
            value={email}
            onChangeText={setEmail}
            autoCapitalize="none"
            autoComplete="email"
            keyboardType="email-address"
            textContentType="emailAddress"
            returnKeyType="next"
            accessibilityLabel="Correo"
            accessibilityLabelledBy="email-label"
            editable={!submitting}
          />

          <Text style={styles.label} nativeID="password-label">
            Contraseña
          </Text>
          <View style={styles.passwordRow}>
            <TextInput
              style={[styles.input, styles.flex]}
              value={password}
              onChangeText={setPassword}
              secureTextEntry={!showPassword}
              autoCapitalize="none"
              autoComplete="password"
              textContentType="password"
              returnKeyType="go"
              onSubmitEditing={handleSubmit}
              accessibilityLabel="Contraseña"
              accessibilityLabelledBy="password-label"
              editable={!submitting}
            />
            <Pressable
              style={styles.toggle}
              onPress={() => setShowPassword((v) => !v)}
              accessibilityRole="button"
              accessibilityLabel={showPassword ? 'Ocultar contraseña' : 'Mostrar contraseña'}
            >
              <Text style={styles.toggleText}>{showPassword ? 'Ocultar' : 'Mostrar'}</Text>
            </Pressable>
          </View>

          {message && (
            <View style={styles.errorBox} accessibilityRole="alert" accessibilityLiveRegion="polite">
              <Text style={styles.errorText}>{message}</Text>
            </View>
          )}

          <Pressable
            style={[styles.button, submitting && styles.buttonDisabled]}
            onPress={handleSubmit}
            disabled={submitting}
            accessibilityRole="button"
            accessibilityLabel="Entrar"
            accessibilityState={{ disabled: submitting, busy: submitting }}
          >
            {submitting ? (
              <ActivityIndicator color={palette.onPrimary} size="large" />
            ) : (
              <Text style={styles.buttonText}>Entrar</Text>
            )}
          </Pressable>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: palette.background },
  flex: { flex: 1 },
  content: { padding: 24, gap: 12, flexGrow: 1, justifyContent: 'center' },
  title: { fontSize: 32, fontWeight: '700', color: palette.text, marginBottom: 16 },
  label: { fontSize: 22, fontWeight: '600', color: palette.text, marginTop: 8 },
  input: {
    minHeight: 64,
    fontSize: 22,
    color: palette.text,
    backgroundColor: palette.surface,
    borderWidth: 2,
    borderColor: palette.border,
    borderRadius: 12,
    paddingHorizontal: 16,
  },
  passwordRow: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  toggle: { minHeight: 64, minWidth: 64, paddingHorizontal: 12, justifyContent: 'center' },
  toggleText: { fontSize: 20, fontWeight: '700', color: palette.primary, textDecorationLine: 'underline' },
  errorBox: { backgroundColor: palette.alertBackground, borderRadius: 12, padding: 16, marginTop: 8 },
  errorText: { fontSize: 22, color: palette.alertText },
  button: {
    height: 80,
    borderRadius: 16,
    backgroundColor: palette.primary,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: 16,
  },
  buttonDisabled: { backgroundColor: palette.disabled },
  buttonText: { fontSize: 24, fontWeight: '700', color: palette.onPrimary },
});
