import React from 'react';
import { View, Text, TouchableOpacity, StyleSheet, Linking } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { CandidateSite, ConfidenceLevel } from '../types';

interface Props {
  candidate: CandidateSite;
  isSelected: boolean;
  onSelect: () => void;
}

const CONFIDENCE_CONFIG: Record<ConfidenceLevel, { label: string; color: string; bg: string }> = {
  high: { label: 'High', color: '#065F46', bg: '#D1FAE5' },
  medium: { label: 'Medium', color: '#92400E', bg: '#FEF3C7' },
  low: { label: 'Low', color: '#991B1B', bg: '#FEE2E2' },
};

function getScoreColor(score: number): string {
  if (score >= 80) return '#22C55E';
  if (score >= 55) return '#F59E0B';
  return '#EF4444';
}

function truncateUrl(url: string): string {
  try {
    const u = new URL(url);
    return u.hostname.replace('www.', '');
  } catch {
    return url.length > 40 ? url.substring(0, 37) + '...' : url;
  }
}

export function CandidateCard({ candidate, isSelected, onSelect }: Props) {
  const confCfg = CONFIDENCE_CONFIG[candidate.confidence] || CONFIDENCE_CONFIG.low;
  const scoreColor = getScoreColor(candidate.score);
  const bullets: string[] = candidate.evidence_json?.bullets || [];

  const handleOpenUrl = () => {
    Linking.openURL(candidate.url).catch(() => {});
  };

  return (
    <View style={[styles.card, isSelected && styles.cardSelected]}>
      <View style={styles.header}>
        <View style={styles.urlRow}>
          <TouchableOpacity onPress={handleOpenUrl} style={styles.urlButton}>
            <Ionicons name="globe-outline" size={14} color="#2563EB" />
            <Text style={styles.url} numberOfLines={1}>
              {truncateUrl(candidate.url)}
            </Text>
          </TouchableOpacity>
          <View style={[styles.confBadge, { backgroundColor: confCfg.bg }]}>
            <Text style={[styles.confText, { color: confCfg.color }]}>
              {confCfg.label}
            </Text>
          </View>
        </View>

        {/* Score bar */}
        <View style={styles.scoreRow}>
          <Text style={styles.scoreLabel}>Match Score</Text>
          <View style={styles.scoreBarBg}>
            <View
              style={[
                styles.scoreBarFill,
                { width: `${candidate.score}%` as any, backgroundColor: scoreColor },
              ]}
            />
          </View>
          <Text style={[styles.scoreValue, { color: scoreColor }]}>
            {candidate.score}
          </Text>
        </View>
      </View>

      {/* Source type */}
      <Text style={styles.sourceType}>
        Source: {candidate.source_type === 'places' ? '📍 Google Places' : '🔍 Web Search'}
      </Text>

      {/* Evidence bullets */}
      {bullets.length > 0 && (
        <View style={styles.evidenceSection}>
          {bullets.map((bullet, i) => (
            <View key={i} style={styles.bulletRow}>
              <Ionicons name="checkmark-circle" size={14} color="#22C55E" />
              <Text style={styles.bulletText}>{bullet}</Text>
            </View>
          ))}
        </View>
      )}

      {/* Select button */}
      <TouchableOpacity
        style={[styles.selectButton, isSelected && styles.selectButtonActive]}
        onPress={onSelect}
      >
        <Ionicons
          name={isSelected ? 'checkmark-circle' : 'radio-button-off'}
          size={16}
          color={isSelected ? '#fff' : '#2563EB'}
        />
        <Text style={[styles.selectText, isSelected && styles.selectTextActive]}>
          {isSelected ? 'Selected' : 'Select as Match'}
        </Text>
      </TouchableOpacity>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: '#fff',
    borderRadius: 12,
    padding: 14,
    marginVertical: 6,
    borderWidth: 1.5,
    borderColor: '#E5E7EB',
  },
  cardSelected: {
    borderColor: '#2563EB',
    backgroundColor: '#EFF6FF',
  },
  header: {
    marginBottom: 8,
  },
  urlRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 8,
  },
  urlButton: {
    flexDirection: 'row',
    alignItems: 'center',
    flex: 1,
    gap: 4,
  },
  url: {
    fontSize: 14,
    color: '#2563EB',
    fontWeight: '500',
    flex: 1,
  },
  confBadge: {
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: 6,
    marginLeft: 8,
  },
  confText: {
    fontSize: 11,
    fontWeight: '700',
  },
  scoreRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  scoreLabel: {
    fontSize: 12,
    color: '#6B7280',
    width: 80,
  },
  scoreBarBg: {
    flex: 1,
    height: 6,
    backgroundColor: '#E5E7EB',
    borderRadius: 3,
    overflow: 'hidden',
  },
  scoreBarFill: {
    height: '100%',
    borderRadius: 3,
  },
  scoreValue: {
    fontSize: 13,
    fontWeight: '700',
    width: 28,
    textAlign: 'right',
  },
  sourceType: {
    fontSize: 12,
    color: '#6B7280',
    marginBottom: 8,
  },
  evidenceSection: {
    backgroundColor: '#F9FAFB',
    borderRadius: 8,
    padding: 8,
    marginBottom: 10,
    gap: 4,
  },
  bulletRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  bulletText: {
    fontSize: 12,
    color: '#374151',
    flex: 1,
  },
  selectButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 8,
    borderRadius: 8,
    borderWidth: 1.5,
    borderColor: '#2563EB',
    gap: 6,
  },
  selectButtonActive: {
    backgroundColor: '#2563EB',
    borderColor: '#2563EB',
  },
  selectText: {
    fontSize: 13,
    color: '#2563EB',
    fontWeight: '600',
  },
  selectTextActive: {
    color: '#fff',
  },
});
