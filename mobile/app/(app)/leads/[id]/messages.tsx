import React, { useState, useEffect, useRef } from 'react';
import {
  View,
  Text,
  ScrollView,
  TextInput,
  TouchableOpacity,
  StyleSheet,
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  Alert,
} from 'react-native';
import { useLocalSearchParams } from 'expo-router';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { leadsService } from '../../../../services/leads';
import { MessageBubble } from '../../../../components/MessageBubble';
import { Lead, Message, SMSDraft } from '../../../../types';
import { getApiErrorMessage } from '../../../../services/api';

export default function MessagesScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const scrollRef = useRef<ScrollView>(null);

  const [lead, setLead] = useState<Lead | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState<SMSDraft | null>(null);
  const [messageBody, setMessageBody] = useState('');
  const [toPhone, setToPhone] = useState('');
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  useEffect(() => {
    loadData();
  }, [id]);

  async function loadData() {
    setLoading(true);
    try {
      const [leadData, msgsData] = await Promise.all([
        leadsService.get(id),
        leadsService.getMessages(id),
      ]);
      setLead(leadData);
      setMessages(msgsData);

      // Pre-fill phone from lead
      const effective = leadData.edited_json || leadData.extracted_json;
      const phone = effective?.phones?.[0] || '';
      setToPhone(phone);

      setError('');
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  async function handleLoadDraft() {
    try {
      const d = await leadsService.draftSMS(id);
      setDraft(d);
      setMessageBody(d.body);
      if (d.to) setToPhone(d.to);
    } catch (err) {
      Alert.alert('Error', getApiErrorMessage(err));
    }
  }

  async function handleSend() {
    if (!messageBody.trim()) {
      Alert.alert('Error', 'Message body cannot be empty');
      return;
    }
    if (!toPhone.trim()) {
      Alert.alert('Error', 'Please enter a phone number');
      return;
    }
    if (!messageBody.toLowerCase().includes('stop')) {
      Alert.alert(
        'Missing opt-out',
        "Your message must include opt-out instructions. Please add 'Reply STOP to opt out.' to your message.",
        [{ text: 'OK' }]
      );
      return;
    }
    setSending(true);
    setError('');
    setSuccessMsg('');
    try {
      await leadsService.sendSMS(id, toPhone.trim(), messageBody.trim());
      setSuccessMsg('SMS sent successfully!');
      setMessageBody('');
      // Refresh messages
      const updated = await leadsService.getMessages(id);
      setMessages(updated);
      setTimeout(() => scrollRef.current?.scrollToEnd({ animated: true }), 300);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setSending(false);
    }
  }

  if (loading) {
    return (
      <View style={styles.centered}>
        <ActivityIndicator size="large" color="#2563EB" />
      </View>
    );
  }

  const isApproved = lead?.status === 'approved';
  const isDNC = lead?.do_not_contact;

  return (
    <SafeAreaView style={styles.safe} edges={['bottom']}>
      <KeyboardAvoidingView
        style={styles.flex}
        behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
        keyboardVerticalOffset={88}
      >
        {/* DNC warning */}
        {isDNC && (
          <View style={styles.dncBanner}>
            <Ionicons name="ban" size={14} color="#991B1B" />
            <Text style={styles.dncText}>This contact has opted out (STOP). Do not send SMS.</Text>
          </View>
        )}

        {/* Messages list */}
        <ScrollView
          ref={scrollRef}
          style={styles.messageList}
          contentContainerStyle={styles.messageListContent}
          onContentSizeChange={() => scrollRef.current?.scrollToEnd({ animated: false })}
        >
          {messages.length === 0 ? (
            <View style={styles.emptyMessages}>
              <Text style={styles.emptyIcon}>💬</Text>
              <Text style={styles.emptyText}>No messages yet</Text>
            </View>
          ) : (
            messages.map((msg) => <MessageBubble key={msg.id} message={msg} />)
          )}
        </ScrollView>

        {/* Compose area */}
        {isApproved && !isDNC && (
          <View style={styles.composeArea}>
            {error ? (
              <View style={styles.errorBanner}>
                <Text style={styles.errorText}>{error}</Text>
              </View>
            ) : null}
            {successMsg ? (
              <View style={styles.successBanner}>
                <Text style={styles.successText}>{successMsg}</Text>
              </View>
            ) : null}

            {/* To field */}
            <View style={styles.toRow}>
              <Text style={styles.toLabel}>To:</Text>
              <TextInput
                style={styles.toInput}
                value={toPhone}
                onChangeText={setToPhone}
                placeholder="+12125551234"
                keyboardType="phone-pad"
                placeholderTextColor="#9CA3AF"
              />
            </View>

            {/* Draft button */}
            {!messageBody && (
              <TouchableOpacity style={styles.draftButton} onPress={handleLoadDraft}>
                <Ionicons name="document-text-outline" size={16} color="#2563EB" />
                <Text style={styles.draftButtonText}>Load SMS Draft Template</Text>
              </TouchableOpacity>
            )}

            {/* Message body */}
            <TextInput
              style={styles.messageInput}
              value={messageBody}
              onChangeText={setMessageBody}
              placeholder="Type your message here. Must include 'Reply STOP to opt out.'"
              placeholderTextColor="#9CA3AF"
              multiline
              numberOfLines={5}
              textAlignVertical="top"
            />

            {/* Send button */}
            <TouchableOpacity
              style={[styles.sendButton, sending && styles.sendButtonDisabled]}
              onPress={handleSend}
              disabled={sending}
            >
              {sending ? (
                <ActivityIndicator color="#fff" size="small" />
              ) : (
                <>
                  <Ionicons name="send" size={16} color="#fff" />
                  <Text style={styles.sendButtonText}>Send SMS</Text>
                </>
              )}
            </TouchableOpacity>

            <Text style={styles.complianceNote}>
              ⚠️ Sending requires manual approval. Message will include opt-out instructions.
            </Text>
          </View>
        )}

        {!isApproved && (
          <View style={styles.notApprovedBanner}>
            <Ionicons name="lock-closed-outline" size={16} color="#92400E" />
            <Text style={styles.notApprovedText}>
              Lead must be approved before sending SMS
            </Text>
          </View>
        )}
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: '#F9FAFB' },
  flex: { flex: 1 },
  centered: { flex: 1, alignItems: 'center', justifyContent: 'center' },
  dncBanner: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    backgroundColor: '#FEE2E2',
    paddingHorizontal: 16,
    paddingVertical: 10,
  },
  dncText: { color: '#991B1B', fontSize: 13, flex: 1 },
  messageList: { flex: 1 },
  messageListContent: { paddingVertical: 12 },
  emptyMessages: {
    alignItems: 'center',
    paddingTop: 60,
  },
  emptyIcon: { fontSize: 40, marginBottom: 8 },
  emptyText: { fontSize: 15, color: '#9CA3AF' },
  composeArea: {
    backgroundColor: '#fff',
    padding: 12,
    borderTopWidth: 1,
    borderTopColor: '#E5E7EB',
  },
  errorBanner: {
    backgroundColor: '#FEE2E2',
    padding: 10,
    borderRadius: 8,
    marginBottom: 8,
  },
  errorText: { color: '#991B1B', fontSize: 13 },
  successBanner: {
    backgroundColor: '#D1FAE5',
    padding: 10,
    borderRadius: 8,
    marginBottom: 8,
  },
  successText: { color: '#065F46', fontSize: 13 },
  toRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 8,
    gap: 8,
  },
  toLabel: { fontSize: 14, fontWeight: '600', color: '#374151', width: 24 },
  toInput: {
    flex: 1,
    height: 40,
    borderWidth: 1.5,
    borderColor: '#D1D5DB',
    borderRadius: 8,
    paddingHorizontal: 10,
    fontSize: 15,
    color: '#111827',
  },
  draftButton: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingVertical: 8,
    marginBottom: 8,
  },
  draftButtonText: { fontSize: 14, color: '#2563EB', fontWeight: '600' },
  messageInput: {
    borderWidth: 1.5,
    borderColor: '#D1D5DB',
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 15,
    color: '#111827',
    backgroundColor: '#F9FAFB',
    minHeight: 100,
    marginBottom: 10,
  },
  sendButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: '#2563EB',
    paddingVertical: 13,
    borderRadius: 10,
    gap: 6,
    marginBottom: 8,
  },
  sendButtonDisabled: { opacity: 0.6 },
  sendButtonText: { color: '#fff', fontWeight: '700', fontSize: 15 },
  complianceNote: { fontSize: 11, color: '#9CA3AF', textAlign: 'center' },
  notApprovedBanner: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    backgroundColor: '#FEF3C7',
    paddingVertical: 14,
    paddingHorizontal: 16,
  },
  notApprovedText: { fontSize: 13, color: '#92400E', fontWeight: '500' },
});
