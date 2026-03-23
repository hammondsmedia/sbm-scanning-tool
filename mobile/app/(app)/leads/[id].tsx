import React, { useState } from 'react';
import {
  View,
  Text,
  ScrollView,
  TouchableOpacity,
  StyleSheet,
  Image,
  TextInput,
  Alert,
  ActivityIndicator,
} from 'react-native';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { useLeadPolling } from '../../../hooks/useLeadPolling';
import { ProgressSteps } from '../../../components/ProgressSteps';
import { CandidateCard } from '../../../components/CandidateCard';
import { leadsService } from '../../../services/leads';
import { ExtractedInfo, Lead, PROCESSING_STATUSES } from '../../../types';
import { getApiErrorMessage } from '../../../services/api';

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <View style={styles.section}>
      <Text style={styles.sectionTitle}>{title}</Text>
      {children}
    </View>
  );
}

function InfoRow({ label, value }: { label: string; value?: string }) {
  if (!value) return null;
  return (
    <View style={styles.infoRow}>
      <Text style={styles.infoLabel}>{label}</Text>
      <Text style={styles.infoValue}>{value}</Text>
    </View>
  );
}

export default function LeadDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();

  const { lead, isPolling, error, refresh } = useLeadPolling(
    id,
    undefined
  );

  const [editMode, setEditMode] = useState(false);
  const [editedFields, setEditedFields] = useState<Partial<ExtractedInfo>>({});
  const [selectedCandidate, setSelectedCandidate] = useState<string | undefined>(undefined);
  const [saving, setSaving] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const [actionError, setActionError] = useState('');

  const isProcessing = lead ? PROCESSING_STATUSES.includes(lead.status) : true;
  const effective = lead ? (lead.edited_json || lead.extracted_json) : null;
  const chosen = selectedCandidate ?? lead?.chosen_candidate_id;

  const handleSaveEdits = async () => {
    if (!lead) return;
    setSaving(true);
    try {
      const merged: ExtractedInfo = {
        name: editedFields.name ?? effective?.name,
        phones: editedFields.phones ?? effective?.phones ?? [],
        urls: editedFields.urls ?? effective?.urls ?? [],
        emails: editedFields.emails ?? effective?.emails ?? [],
        address: editedFields.address ?? effective?.address,
        socials: editedFields.socials ?? effective?.socials ?? {},
      };
      await leadsService.patch(lead.id, { edited_json: merged });
      setEditMode(false);
      refresh();
    } catch (err) {
      Alert.alert('Error', getApiErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleApprove = async () => {
    if (!lead) return;
    setActionLoading(true);
    setActionError('');
    try {
      await leadsService.approve(lead.id, chosen);
      refresh();
    } catch (err) {
      setActionError(getApiErrorMessage(err));
    } finally {
      setActionLoading(false);
    }
  };

  const handleReject = async () => {
    if (!lead) return;
    Alert.alert('Reject Lead', 'Are you sure you want to reject this lead?', [
      { text: 'Cancel', style: 'cancel' },
      {
        text: 'Reject',
        style: 'destructive',
        onPress: async () => {
          setActionLoading(true);
          setActionError('');
          try {
            await leadsService.reject(lead.id);
            refresh();
          } catch (err) {
            setActionError(getApiErrorMessage(err));
          } finally {
            setActionLoading(false);
          }
        },
      },
    ]);
  };

  if (!lead && !error) {
    return (
      <View style={styles.centered}>
        <ActivityIndicator size="large" color="#2563EB" />
      </View>
    );
  }

  if (error && !lead) {
    return (
      <SafeAreaView style={styles.safe}>
        <View style={styles.errorContainer}>
          <Text style={styles.errorText}>{error}</Text>
          <TouchableOpacity style={styles.retryButton} onPress={refresh}>
            <Text style={styles.retryText}>Retry</Text>
          </TouchableOpacity>
        </View>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.safe}>
      <ScrollView contentContainerStyle={styles.scrollContent}>
        {/* Do Not Contact Banner */}
        {lead?.do_not_contact && (
          <View style={styles.dncBanner}>
            <Ionicons name="ban" size={16} color="#991B1B" />
            <Text style={styles.dncText}>
              This contact has opted out. Do not contact.
            </Text>
          </View>
        )}

        {/* Processing state */}
        {isPolling && isProcessing && lead && (
          <View style={styles.processingCard}>
            <ProgressSteps status={lead.status} />
          </View>
        )}

        {/* Image */}
        {lead?.image_url && (
          <Section title="Photo">
            <Image
              source={{ uri: lead.image_url }}
              style={styles.image}
              resizeMode="cover"
            />
          </Section>
        )}

        {/* Extracted Fields */}
        {effective && (
          <Section title="Extracted Information">
            {editMode ? (
              <View style={styles.editForm}>
                <EditField
                  label="Business Name"
                  value={editedFields.name ?? effective.name ?? ''}
                  onChangeText={(v) => setEditedFields((p) => ({ ...p, name: v }))}
                />
                <EditField
                  label="Phone"
                  value={(editedFields.phones ?? effective.phones ?? []).join(', ')}
                  onChangeText={(v) =>
                    setEditedFields((p) => ({
                      ...p,
                      phones: v.split(',').map((s) => s.trim()).filter(Boolean),
                    }))
                  }
                  placeholder="+12125551234"
                  keyboardType="phone-pad"
                />
                <EditField
                  label="Website"
                  value={(editedFields.urls ?? effective.urls ?? []).join(', ')}
                  onChangeText={(v) =>
                    setEditedFields((p) => ({
                      ...p,
                      urls: v.split(',').map((s) => s.trim()).filter(Boolean),
                    }))
                  }
                  placeholder="https://example.com"
                  keyboardType="url"
                />
                <EditField
                  label="Email"
                  value={(editedFields.emails ?? effective.emails ?? []).join(', ')}
                  onChangeText={(v) =>
                    setEditedFields((p) => ({
                      ...p,
                      emails: v.split(',').map((s) => s.trim()).filter(Boolean),
                    }))
                  }
                  keyboardType="email-address"
                />
                <EditField
                  label="Address"
                  value={editedFields.address ?? effective.address ?? ''}
                  onChangeText={(v) => setEditedFields((p) => ({ ...p, address: v }))}
                  multiline
                />
                <View style={styles.editButtons}>
                  <TouchableOpacity
                    style={styles.cancelEditBtn}
                    onPress={() => { setEditMode(false); setEditedFields({}); }}
                  >
                    <Text style={styles.cancelEditText}>Cancel</Text>
                  </TouchableOpacity>
                  <TouchableOpacity
                    style={[styles.saveEditBtn, saving && styles.disabledBtn]}
                    onPress={handleSaveEdits}
                    disabled={saving}
                  >
                    {saving ? (
                      <ActivityIndicator color="#fff" size="small" />
                    ) : (
                      <Text style={styles.saveEditText}>Save</Text>
                    )}
                  </TouchableOpacity>
                </View>
              </View>
            ) : (
              <View>
                <InfoRow label="Name" value={effective.name} />
                <InfoRow label="Phone(s)" value={effective.phones?.join(', ')} />
                <InfoRow label="Website(s)" value={effective.urls?.join(', ')} />
                <InfoRow label="Email(s)" value={effective.emails?.join(', ')} />
                <InfoRow label="Address" value={effective.address} />
                {effective.socials && Object.keys(effective.socials).length > 0 && (
                  <InfoRow
                    label="Socials"
                    value={Object.entries(effective.socials)
                      .map(([k, v]) => `${k}: ${v}`)
                      .join(', ')}
                  />
                )}
                {!isProcessing && lead?.status !== 'rejected' && (
                  <TouchableOpacity
                    style={styles.editFieldsBtn}
                    onPress={() => {
                      setEditedFields({});
                      setEditMode(true);
                    }}
                  >
                    <Ionicons name="pencil-outline" size={14} color="#2563EB" />
                    <Text style={styles.editFieldsBtnText}>Edit Fields</Text>
                  </TouchableOpacity>
                )}
              </View>
            )}
          </Section>
        )}

        {/* Candidate Sites */}
        {lead?.candidate_sites && lead.candidate_sites.length > 0 && (
          <Section title={`Candidate Sites (${lead.candidate_sites.length})`}>
            {lead.candidate_sites.map((candidate) => (
              <CandidateCard
                key={candidate.id}
                candidate={candidate}
                isSelected={chosen === candidate.id}
                onSelect={() =>
                  setSelectedCandidate(
                    selectedCandidate === candidate.id ? undefined : candidate.id
                  )
                }
              />
            ))}
          </Section>
        )}

        {/* Action error */}
        {actionError ? (
          <View style={styles.errorBanner}>
            <Text style={styles.errorText}>{actionError}</Text>
          </View>
        ) : null}

        {/* Actions */}
        {!isProcessing && lead?.status !== 'approved' && lead?.status !== 'rejected' && (
          <Section title="Actions">
            <View style={styles.actionRow}>
              <TouchableOpacity
                style={[styles.rejectBtn, actionLoading && styles.disabledBtn]}
                onPress={handleReject}
                disabled={actionLoading}
              >
                <Ionicons name="close-circle-outline" size={18} color="#EF4444" />
                <Text style={styles.rejectBtnText}>Reject</Text>
              </TouchableOpacity>

              <TouchableOpacity
                style={[styles.approveBtn, actionLoading && styles.disabledBtn]}
                onPress={handleApprove}
                disabled={actionLoading}
              >
                {actionLoading ? (
                  <ActivityIndicator color="#fff" size="small" />
                ) : (
                  <>
                    <Ionicons name="checkmark-circle-outline" size={18} color="#fff" />
                    <Text style={styles.approveBtnText}>Approve</Text>
                  </>
                )}
              </TouchableOpacity>
            </View>
          </Section>
        )}

        {/* Messages button (if approved) */}
        {lead?.status === 'approved' && (
          <Section title="">
            <TouchableOpacity
              style={styles.messagesBtn}
              onPress={() => router.push(`/(app)/leads/${id}/messages`)}
            >
              <Ionicons name="chatbubble-outline" size={18} color="#fff" />
              <Text style={styles.messagesBtnText}>
                {lead.do_not_contact ? 'View Messages' : 'Draft & Send SMS'}
              </Text>
            </TouchableOpacity>
          </Section>
        )}

        {/* Status badge */}
        {lead && (
          <View style={styles.statusFooter}>
            <Text style={styles.statusFooterText}>
              Status: <Text style={styles.statusFooterBold}>{lead.status}</Text>
              {lead.status_detail ? ` — ${lead.status_detail}` : ''}
            </Text>
          </View>
        )}
      </ScrollView>
    </SafeAreaView>
  );
}

function EditField({
  label,
  value,
  onChangeText,
  placeholder,
  keyboardType,
  multiline,
}: {
  label: string;
  value: string;
  onChangeText: (v: string) => void;
  placeholder?: string;
  keyboardType?: any;
  multiline?: boolean;
}) {
  return (
    <View style={styles.editField}>
      <Text style={styles.editFieldLabel}>{label}</Text>
      <TextInput
        style={[styles.editFieldInput, multiline && styles.editFieldMultiline]}
        value={value}
        onChangeText={onChangeText}
        placeholder={placeholder || label}
        placeholderTextColor="#9CA3AF"
        keyboardType={keyboardType}
        multiline={multiline}
        numberOfLines={multiline ? 3 : 1}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: '#F9FAFB' },
  centered: { flex: 1, alignItems: 'center', justifyContent: 'center' },
  scrollContent: { paddingBottom: 32 },
  dncBanner: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    backgroundColor: '#FEE2E2',
    paddingHorizontal: 16,
    paddingVertical: 12,
  },
  dncText: { color: '#991B1B', fontSize: 14, fontWeight: '600', flex: 1 },
  processingCard: {
    backgroundColor: '#fff',
    margin: 16,
    borderRadius: 12,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.06,
    shadowRadius: 4,
    elevation: 2,
  },
  section: {
    backgroundColor: '#fff',
    marginHorizontal: 16,
    marginTop: 16,
    borderRadius: 12,
    padding: 16,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.06,
    shadowRadius: 4,
    elevation: 2,
  },
  sectionTitle: {
    fontSize: 14,
    fontWeight: '700',
    color: '#6B7280',
    textTransform: 'uppercase',
    letterSpacing: 0.5,
    marginBottom: 12,
  },
  image: {
    width: '100%',
    height: 200,
    borderRadius: 8,
    backgroundColor: '#F3F4F6',
  },
  infoRow: {
    flexDirection: 'row',
    paddingVertical: 6,
    borderBottomWidth: 1,
    borderBottomColor: '#F3F4F6',
  },
  infoLabel: {
    width: 80,
    fontSize: 13,
    color: '#6B7280',
    fontWeight: '500',
  },
  infoValue: { flex: 1, fontSize: 14, color: '#111827' },
  editFieldsBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    marginTop: 12,
    alignSelf: 'flex-start',
  },
  editFieldsBtnText: { fontSize: 14, color: '#2563EB', fontWeight: '600' },
  editForm: {},
  editField: { marginBottom: 12 },
  editFieldLabel: { fontSize: 13, color: '#374151', fontWeight: '600', marginBottom: 4 },
  editFieldInput: {
    borderWidth: 1.5,
    borderColor: '#D1D5DB',
    borderRadius: 8,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 15,
    color: '#111827',
    backgroundColor: '#F9FAFB',
  },
  editFieldMultiline: { minHeight: 80, textAlignVertical: 'top' },
  editButtons: { flexDirection: 'row', gap: 10, marginTop: 8 },
  cancelEditBtn: {
    flex: 1,
    paddingVertical: 10,
    borderRadius: 8,
    borderWidth: 1.5,
    borderColor: '#D1D5DB',
    alignItems: 'center',
  },
  cancelEditText: { fontSize: 14, fontWeight: '600', color: '#374151' },
  saveEditBtn: {
    flex: 1,
    paddingVertical: 10,
    borderRadius: 8,
    backgroundColor: '#2563EB',
    alignItems: 'center',
  },
  saveEditText: { fontSize: 14, fontWeight: '700', color: '#fff' },
  disabledBtn: { opacity: 0.5 },
  actionRow: { flexDirection: 'row', gap: 12 },
  rejectBtn: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 12,
    borderRadius: 10,
    borderWidth: 1.5,
    borderColor: '#EF4444',
    gap: 6,
  },
  rejectBtnText: { fontSize: 15, fontWeight: '700', color: '#EF4444' },
  approveBtn: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 12,
    borderRadius: 10,
    backgroundColor: '#22C55E',
    gap: 6,
  },
  approveBtnText: { fontSize: 15, fontWeight: '700', color: '#fff' },
  messagesBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 14,
    borderRadius: 10,
    backgroundColor: '#2563EB',
    gap: 8,
  },
  messagesBtnText: { fontSize: 15, fontWeight: '700', color: '#fff' },
  errorContainer: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 32 },
  errorBanner: {
    marginHorizontal: 16,
    marginTop: 12,
    padding: 12,
    backgroundColor: '#FEE2E2',
    borderRadius: 8,
  },
  errorText: { color: '#991B1B', fontSize: 14 },
  retryButton: { marginTop: 16, padding: 12 },
  retryText: { color: '#2563EB', fontSize: 15 },
  statusFooter: { margin: 16, alignItems: 'center' },
  statusFooterText: { fontSize: 12, color: '#9CA3AF' },
  statusFooterBold: { fontWeight: '700', color: '#6B7280' },
});
