import { Stack } from 'expo-router';

export default function AppLayout() {
  return (
    <Stack
      screenOptions={{
        headerStyle: { backgroundColor: '#2563EB' },
        headerTintColor: '#fff',
        headerTitleStyle: { fontWeight: '700' },
      }}
    >
      <Stack.Screen name="index" options={{ title: 'SBM Scanning Tool' }} />
      <Stack.Screen name="scan" options={{ title: 'New Scan', headerShown: false }} />
      <Stack.Screen name="preview" options={{ title: 'Preview', headerShown: false }} />
      <Stack.Screen name="leads/[id]" options={{ title: 'Lead Detail' }} />
      <Stack.Screen name="leads/[id]/messages" options={{ title: 'Messages' }} />
    </Stack>
  );
}
