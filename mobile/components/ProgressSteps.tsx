import React from 'react';
import { View, Text, StyleSheet, ActivityIndicator } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { LeadStatus } from '../types';

interface Step {
  label: string;
  statuses: LeadStatus[];
}

const STEPS: Step[] = [
  { label: 'Uploading', statuses: ['pending'] },
  { label: 'OCR', statuses: ['ocr_processing', 'ocr_complete'] },
  { label: 'Enrichment', statuses: ['enriching'] },
  { label: 'Ready', statuses: ['enrichment_complete', 'approved', 'rejected'] },
];

function getStepIndex(status: LeadStatus): number {
  for (let i = 0; i < STEPS.length; i++) {
    if (STEPS[i].statuses.includes(status)) return i;
  }
  return 0;
}

interface Props {
  status: LeadStatus;
}

export function ProgressSteps({ status }: Props) {
  const currentIndex = getStepIndex(status);
  const isError = status === 'error';

  return (
    <View style={styles.container}>
      <Text style={styles.title}>
        {isError ? 'Processing Error' : 'Processing...'}
      </Text>
      <View style={styles.steps}>
        {STEPS.map((step, index) => {
          const isDone = index < currentIndex;
          const isCurrent = index === currentIndex && !isError;

          return (
            <React.Fragment key={step.label}>
              <View style={styles.step}>
                <View
                  style={[
                    styles.circle,
                    isDone && styles.circleDone,
                    isCurrent && styles.circleCurrent,
                    isError && index === currentIndex && styles.circleError,
                  ]}
                >
                  {isDone ? (
                    <Ionicons name="checkmark" size={14} color="#fff" />
                  ) : isCurrent ? (
                    <ActivityIndicator size="small" color="#fff" />
                  ) : isError && index === currentIndex ? (
                    <Ionicons name="close" size={14} color="#fff" />
                  ) : (
                    <View style={styles.dot} />
                  )}
                </View>
                <Text
                  style={[
                    styles.label,
                    isDone && styles.labelDone,
                    isCurrent && styles.labelCurrent,
                  ]}
                >
                  {step.label}
                </Text>
              </View>
              {index < STEPS.length - 1 && (
                <View style={[styles.connector, isDone && styles.connectorDone]} />
              )}
            </React.Fragment>
          );
        })}
      </View>
      {status !== 'error' && (
        <Text style={styles.subtitle}>
          {STEPS[currentIndex]?.label
            ? `${STEPS[currentIndex].label} in progress...`
            : 'Processing...'}
        </Text>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    alignItems: 'center',
    paddingVertical: 24,
    paddingHorizontal: 16,
  },
  title: {
    fontSize: 18,
    fontWeight: '600',
    color: '#1F2937',
    marginBottom: 24,
  },
  steps: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  step: {
    alignItems: 'center',
  },
  circle: {
    width: 32,
    height: 32,
    borderRadius: 16,
    backgroundColor: '#E5E7EB',
    alignItems: 'center',
    justifyContent: 'center',
  },
  circleDone: {
    backgroundColor: '#22C55E',
  },
  circleCurrent: {
    backgroundColor: '#2563EB',
  },
  circleError: {
    backgroundColor: '#EF4444',
  },
  dot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    backgroundColor: '#9CA3AF',
  },
  connector: {
    width: 40,
    height: 2,
    backgroundColor: '#E5E7EB',
    marginBottom: 20,
  },
  connectorDone: {
    backgroundColor: '#22C55E',
  },
  label: {
    fontSize: 11,
    color: '#9CA3AF',
    marginTop: 6,
    textAlign: 'center',
  },
  labelDone: {
    color: '#22C55E',
  },
  labelCurrent: {
    color: '#2563EB',
    fontWeight: '600',
  },
  subtitle: {
    marginTop: 16,
    fontSize: 14,
    color: '#6B7280',
  },
});
