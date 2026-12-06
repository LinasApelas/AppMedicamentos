import { useCallback, useEffect, useRef, useState, type ComponentRef } from 'react';
import {
  AccessibilityInfo, ActivityIndicator, KeyboardAvoidingView, Platform, Pressable,
  ScrollView, StyleSheet, Text, View,
} from 'react-native';
import MaterialIcons from '@expo/vector-icons/MaterialIcons';
import { useHeaderHeight } from '@react-navigation/elements';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Input from '../components/Input';
import {
  encerrarConversa, ErroAssistente, perguntarAssistente, type FonteAssistente,
} from '../services/assistente';

type Mensagem = { id: number; role: 'user' | 'assistant'; text: string; sources?: FonteAssistente[] };
const boasVindas: Mensagem = {
  id: 0, role: 'assistant',
  text: 'Olá! Sou o Assistente SyncMed. Posso tirar dúvidas sobre o uso do aplicativo. Como posso ajudar?',
};
const sugestoes = [
  'Como adiciono um medicamento?',
  'Consigo usar o aplicativo sem internet?',
  'Como encontro farmácias próximas?',
  'Meu alarme não apareceu. O que faço?',
];

export default function Assistente() {
  const insets = useSafeAreaInsets();
  const headerHeight = useHeaderHeight();
  const [mensagens, setMensagens] = useState<Mensagem[]>([boasVindas]);
  const [pergunta, setPergunta] = useState('');
  const [carregando, setCarregando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const scroll = useRef<ComponentRef<typeof ScrollView>>(null);
  const conversa = useRef<string | undefined>(undefined);
  const request = useRef<AbortController | null>(null);
  const rodada = useRef(0);
  const sequencia = useRef(0);

  const esquecer = useCallback((id?: string) => {
    // Se estiver offline, a memória do servidor expira por inatividade.
    if (id) void encerrarConversa(id).catch(() => {});
  }, []);

  useEffect(() => () => {
    rodada.current++;
    request.current?.abort();
    esquecer(conversa.current);
  }, [esquecer]);

  const novaConversa = () => {
    rodada.current++;
    request.current?.abort();
    request.current = null;
    esquecer(conversa.current);
    conversa.current = undefined;
    setMensagens([boasVindas]);
    setPergunta('');
    setErro(null);
    setCarregando(false);
    AccessibilityInfo.announceForAccessibility('Nova conversa iniciada.');
  };

  const enviar = async (texto = pergunta) => {
    const textoLimpo = texto.trim();
    if (!textoLimpo || request.current) return;
    const controller = new AbortController();
    request.current = controller;
    const atual = ++rodada.current;
    const id = ++sequencia.current;
    setMensagens(items => [...items, { id, role: 'user', text: textoLimpo }]);
    setPergunta('');
    setErro(null);
    setCarregando(true);
    try {
      const resposta = await perguntarAssistente(textoLimpo, conversa.current, controller.signal);
      if (atual !== rodada.current) { esquecer(resposta.conversation_id); return; }
      conversa.current = resposta.conversation_id;
      setMensagens(items => [...items, {
        id: ++sequencia.current, role: 'assistant', text: resposta.answer, sources: resposta.sources,
      }]);
      AccessibilityInfo.announceForAccessibility('O Assistente SyncMed respondeu.');
    } catch (error) {
      if (atual !== rodada.current || controller.signal.aborted) return;
      if (error instanceof ErroAssistente && error.status === 410) {
        conversa.current = undefined;
        setMensagens([boasVindas]);
      } else {
        setMensagens(items => items.filter(item => item.id !== id));
      }
      setPergunta(textoLimpo);
      setErro(error instanceof Error ? error.message : 'Não foi possível enviar. Tente novamente.');
    } finally {
      if (atual === rodada.current) { request.current = null; setCarregando(false); }
    }
  };

  return <KeyboardAvoidingView style={styles.screen} behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    keyboardVerticalOffset={headerHeight}>
    <View style={styles.toolbar}>
      <View style={styles.badge}><MaterialIcons name="auto-awesome" size={20} color="#235B67" />
        <Text style={styles.badgeText}>Ajuda com o aplicativo</Text></View>
      <Pressable onPress={novaConversa} accessibilityRole="button" accessibilityLabel="Iniciar nova conversa"
        style={styles.newButton}>
        <MaterialIcons name="add-comment" size={22} color="#12323A" />
        <Text style={styles.newText}>Nova conversa</Text>
      </Pressable>
    </View>
    <ScrollView ref={scroll} contentContainerStyle={styles.messages} keyboardShouldPersistTaps="handled"
      onContentSizeChange={() => scroll.current?.scrollToEnd({ animated: true })}>
      <Text style={styles.notice}>Precisa de internet. Ao enviar, sua pergunta e o contexto desta conversa serão enviados à IA. Não inclua dados pessoais ou de saúde.</Text>
      {mensagens.map(item => <View key={item.id} style={[
        styles.bubble, item.role === 'user' ? styles.userBubble : styles.assistantBubble,
      ]}>
        <Text style={styles.speaker}>{item.role === 'user' ? 'Você' : 'Assistente SyncMed'}</Text>
        <Text selectable style={styles.message}>{item.text}</Text>
        {!!item.sources?.length && <View style={styles.sources}>
          {item.sources.map(source => <Text key={source.id} style={styles.source}>
            FAQ · pergunta {source.id.replace('faq-', '')} · página {source.page}
          </Text>)}
        </View>}
      </View>)}
      {mensagens.length === 1 && !carregando && <View style={styles.suggestions}>
        <Text style={styles.suggestionTitle}>Você pode perguntar</Text>
        {sugestoes.map(texto => <Pressable key={texto} accessibilityRole="button" onPress={() => void enviar(texto)}
          style={styles.suggestion}><Text style={styles.suggestionText}>{texto}</Text>
          <MaterialIcons name="arrow-forward" size={20} color="#235B67" /></Pressable>)}
      </View>}
      {carregando && <View accessibilityLiveRegion="polite" style={styles.loading}>
        <ActivityIndicator color="#235B67" /><Text style={styles.loadingText}>Consultando o FAQ…</Text>
      </View>}
    </ScrollView>
    <View style={[styles.composer, { paddingBottom: Math.max(insets.bottom, 12) }]}>
      {erro && <Text accessibilityRole="alert" accessibilityLiveRegion="assertive" style={styles.error}>{erro}</Text>}
      <View style={styles.inputRow}>
        <View style={styles.input}>
          <Input placeholder="Digite sua dúvida" accessibilityLabel="Sua pergunta para o assistente"
            value={pergunta} onChangeText={setPergunta} editable={!carregando} multiline maxLength={1000}
            style={styles.textInput} />
        </View>
        <Pressable accessibilityRole="button" accessibilityLabel={erro ? 'Enviar pergunta novamente' : 'Enviar pergunta'}
          accessibilityState={{ disabled: carregando || !pergunta.trim(), busy: carregando }}
          disabled={carregando || !pergunta.trim()} onPress={() => void enviar()}
          style={[styles.send, (carregando || !pergunta.trim()) && styles.disabled]}>
          <MaterialIcons name="send" size={25} color="#12323A" />
          <Text style={styles.sendText}>Enviar</Text>
        </Pressable>
      </View>
      <Text style={styles.footer}>Guia de uso · Não oferece orientação médica</Text>
    </View>
  </KeyboardAvoidingView>;
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: '#F3F9FA' },
  toolbar: { paddingHorizontal: 16, paddingVertical: 8, flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: 8 },
  badge: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  badgeText: { fontSize: 14, lineHeight: 20, color: '#235B67', flexShrink: 1 },
  newButton: { flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: 48, paddingHorizontal: 10, borderRadius: 16, backgroundColor: '#E0F0F3' },
  newText: { fontSize: 14, lineHeight: 20, fontWeight: '600', color: '#12323A' },
  messages: { padding: 16, paddingBottom: 24, gap: 16, flexGrow: 1 },
  notice: { fontSize: 14, lineHeight: 21, color: '#52656B', marginBottom: 4 },
  bubble: { padding: 16, borderRadius: 20, maxWidth: '94%', gap: 6 },
  userBubble: { backgroundColor: '#CBEAF0', alignSelf: 'flex-end', borderBottomRightRadius: 6 },
  assistantBubble: { backgroundColor: '#FFFFFF', alignSelf: 'flex-start', borderBottomLeftRadius: 6, borderWidth: 1, borderColor: '#DCEAED' },
  speaker: { fontSize: 13, lineHeight: 20, color: '#37535B', fontWeight: '700' },
  message: { fontSize: 17, lineHeight: 26, color: '#12323A' },
  sources: { borderTopWidth: 1, borderTopColor: '#DCEAED', paddingTop: 8, marginTop: 6, gap: 4 },
  source: { fontSize: 13, lineHeight: 19, color: '#52656B' },
  suggestions: { gap: 10 },
  suggestionTitle: { fontSize: 15, lineHeight: 22, color: '#37535B', fontWeight: '600' },
  suggestion: { minHeight: 52, padding: 14, flexDirection: 'row', alignItems: 'center', gap: 12, borderRadius: 16, backgroundColor: '#E6F3F6', borderWidth: 1, borderColor: '#C7E1E7' },
  suggestionText: { flex: 1, fontSize: 16, lineHeight: 24, color: '#12323A' },
  loading: { flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 44 },
  loadingText: { fontSize: 16, lineHeight: 24, color: '#37535B' },
  composer: { paddingHorizontal: 16, paddingTop: 12, backgroundColor: '#FFFFFF', borderTopWidth: 1, borderTopColor: '#DCEAED' },
  inputRow: { flexDirection: 'row', alignItems: 'flex-start', gap: 10 },
  input: { flex: 1, minWidth: 0, marginBottom: -8 },
  textInput: { maxHeight: 130, textAlignVertical: 'top' },
  send: { minWidth: 64, minHeight: 58, padding: 10, alignItems: 'center', justifyContent: 'center', borderRadius: 18, backgroundColor: '#9DD7E2', gap: 2 },
  sendText: { fontSize: 12, lineHeight: 16, fontWeight: '700', color: '#12323A' },
  disabled: { opacity: 0.45 },
  error: { color: '#8F2735', backgroundColor: '#FFF0F0', padding: 12, borderRadius: 12, fontSize: 15, lineHeight: 22, marginBottom: 10 },
  footer: { fontSize: 12, lineHeight: 18, color: '#52656B', textAlign: 'center' },
});
