import React from 'react';
import { View, Text, StyleSheet } from 'react-native';
import { Message, MessageStatus } from '../types';

interface Props {
  message: Message;
}

const STATUS_ICONS: Record<MessageStatus, string> = {
  queued: '⏳',
  sent: '✓',
  delivered: '✓✓',
  failed: '✗',
  replied: '↩',
};

function formatTime(dateStr: string): string {
  const date = new Date(dateStr);
  return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

export function MessageBubble({ message }: Props) {
  const isOutbound = message.direction === 'outbound';

  return (
    <View style={[styles.wrapper, isOutbound ? styles.wrapperRight : styles.wrapperLeft]}>
      <View style={[styles.bubble, isOutbound ? styles.bubbleOut : styles.bubbleIn]}>
        <Text style={[styles.body, isOutbound ? styles.bodyOut : styles.bodyIn]}>
          {message.body}
        </Text>
        <View style={styles.meta}>
          <Text style={[styles.time, isOutbound ? styles.timeOut : styles.timeIn]}>
            {formatTime(message.created_at)}
          </Text>
          {isOutbound && (
            <Text style={styles.statusIcon}>
              {STATUS_ICONS[message.status] || ''}
            </Text>
          )}
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrapper: {
    paddingHorizontal: 16,
    marginVertical: 4,
  },
  wrapperRight: {
    alignItems: 'flex-end',
  },
  wrapperLeft: {
    alignItems: 'flex-start',
  },
  bubble: {
    maxWidth: '80%',
    borderRadius: 16,
    paddingHorizontal: 14,
    paddingVertical: 10,
  },
  bubbleOut: {
    backgroundColor: '#2563EB',
    borderBottomRightRadius: 4,
  },
  bubbleIn: {
    backgroundColor: '#F3F4F6',
    borderBottomLeftRadius: 4,
  },
  body: {
    fontSize: 15,
    lineHeight: 20,
  },
  bodyOut: {
    color: '#fff',
  },
  bodyIn: {
    color: '#111827',
  },
  meta: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'flex-end',
    marginTop: 4,
    gap: 4,
  },
  time: {
    fontSize: 11,
  },
  timeOut: {
    color: 'rgba(255,255,255,0.7)',
  },
  timeIn: {
    color: '#9CA3AF',
  },
  statusIcon: {
    fontSize: 11,
    color: 'rgba(255,255,255,0.7)',
  },
});
