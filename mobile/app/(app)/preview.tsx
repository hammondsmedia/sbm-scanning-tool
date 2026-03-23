import React, { useState, useRef } from 'react';
import {
  View,
  Text,
  Image,
  TouchableOpacity,
  StyleSheet,
  ScrollView,
  ActivityIndicator,
  Alert,
  Dimensions,
} from 'react-native';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import * as ImageManipulator from 'expo-image-manipulator';
import { CropUI } from '../../components/CropUI';
import { leadsService } from '../../services/leads';
import { CropRect } from '../../types';
import { getApiErrorMessage } from '../../services/api';

const { width: SCREEN_W } = Dimensions.get('window');
const IMAGE_HEIGHT = SCREEN_W * 0.75;

type UploadStep = 'idle' | 'cropping' | 'uploading' | 'done' | 'error';

export default function PreviewScreen() {
  const router = useRouter();
  const { imageUri } = useLocalSearchParams<{ imageUri: string }>();

  const [cropMode, setCropMode] = useState(false);
  const [cropRect, setCropRect] = useState<CropRect | null>(null);
  const [step, setStep] = useState<UploadStep>('idle');
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState('');

  const handleUsePhoto = async () => {
    if (!imageUri) return;
    setStep('uploading');
    setError('');

    let finalUri = imageUri;

    // Apply crop if selected
    if (cropMode && cropRect) {
      try {
        setStep('cropping');
        const imgInfo = await ImageManipulator.manipulateAsync(imageUri, [], {});
        const imgWidth = imgInfo.width || SCREEN_W;
        const imgHeight = imgInfo.height || IMAGE_HEIGHT;

        const cropAction: ImageManipulator.Action = {
          crop: {
            originX: Math.floor(cropRect.x * imgWidth),
            originY: Math.floor(cropRect.y * imgHeight),
            width: Math.max(1, Math.floor(cropRect.width * imgWidth)),
            height: Math.max(1, Math.floor(cropRect.height * imgHeight)),
          },
        };

        const cropped = await ImageManipulator.manipulateAsync(
          imageUri,
          [cropAction],
          { compress: 0.9, format: ImageManipulator.SaveFormat.JPEG }
        );
        finalUri = cropped.uri;
      } catch (e) {
        console.warn('Crop failed, using original:', e);
        finalUri = imageUri;
      }
      setStep('uploading');
    }

    try {
      const lead = await leadsService.create(finalUri, undefined, (p) => {
        setUploadProgress(p);
      });
      setStep('done');
      router.replace(`/(app)/leads/${lead.id}`);
    } catch (err) {
      setStep('error');
      setError(getApiErrorMessage(err));
    }
  };

  if (!imageUri) {
    return (
      <SafeAreaView style={styles.safe}>
        <Text style={styles.errorText}>No image selected</Text>
        <TouchableOpacity onPress={() => router.back()}>
          <Text style={styles.linkText}>Go back</Text>
        </TouchableOpacity>
      </SafeAreaView>
    );
  }

  const isUploading = step === 'uploading' || step === 'cropping';

  return (
    <SafeAreaView style={styles.safe}>
      {/* Header */}
      <View style={styles.header}>
        <TouchableOpacity onPress={() => router.back()} style={styles.headerBtn}>
          <Ionicons name="arrow-back" size={24} color="#111827" />
        </TouchableOpacity>
        <Text style={styles.headerTitle}>Preview</Text>
        <View style={{ width: 40 }} />
      </View>

      <ScrollView contentContainerStyle={styles.content}>
        {/* Image + crop overlay */}
        <View style={[styles.imageContainer, { height: IMAGE_HEIGHT }]}>
          <Image source={{ uri: imageUri }} style={styles.image} resizeMode="contain" />
          <CropUI
            imageWidth={SCREEN_W}
            imageHeight={IMAGE_HEIGHT}
            onCropChange={setCropRect}
            isActive={cropMode}
          />
        </View>

        {/* Crop mode hint */}
        {cropMode && (
          <View style={styles.cropHint}>
            <Ionicons name="information-circle-outline" size={16} color="#2563EB" />
            <Text style={styles.cropHintText}>
              Drag the corner handles to select the area to scan
            </Text>
          </View>
        )}

        {/* Upload progress */}
        {isUploading && (
          <View style={styles.progressContainer}>
            <ActivityIndicator size="small" color="#2563EB" />
            <Text style={styles.progressText}>
              {step === 'cropping' ? 'Cropping image...' : `Uploading... ${uploadProgress}%`}
            </Text>
          </View>
        )}

        {/* Error */}
        {error ? (
          <View style={styles.errorBanner}>
            <Text style={styles.errorText}>{error}</Text>
          </View>
        ) : null}

        {/* Action buttons */}
        <View style={styles.actions}>
          <TouchableOpacity
            style={styles.secondaryButton}
            onPress={() => router.back()}
            disabled={isUploading}
          >
            <Ionicons name="camera-outline" size={20} color="#374151" />
            <Text style={styles.secondaryButtonText}>Retake</Text>
          </TouchableOpacity>

          <TouchableOpacity
            style={[styles.secondaryButton, cropMode && styles.secondaryButtonActive]}
            onPress={() => {
              setCropMode(!cropMode);
              if (!cropMode) setCropRect(null);
            }}
            disabled={isUploading}
          >
            <Ionicons
              name="crop-outline"
              size={20}
              color={cropMode ? '#2563EB' : '#374151'}
            />
            <Text style={[styles.secondaryButtonText, cropMode && styles.activeText]}>
              {cropMode ? 'Cancel Crop' : 'Crop'}
            </Text>
          </TouchableOpacity>

          <TouchableOpacity
            style={[styles.primaryButton, isUploading && styles.primaryButtonDisabled]}
            onPress={handleUsePhoto}
            disabled={isUploading}
          >
            {isUploading ? (
              <ActivityIndicator color="#fff" size="small" />
            ) : (
              <>
                <Ionicons name="checkmark" size={20} color="#fff" />
                <Text style={styles.primaryButtonText}>Use Photo</Text>
              </>
            )}
          </TouchableOpacity>
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: '#F9FAFB' },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 16,
    paddingVertical: 12,
    backgroundColor: '#fff',
    borderBottomWidth: 1,
    borderBottomColor: '#E5E7EB',
  },
  headerBtn: { padding: 4 },
  headerTitle: { fontSize: 17, fontWeight: '700', color: '#111827' },
  content: { paddingBottom: 32 },
  imageContainer: {
    width: SCREEN_W,
    backgroundColor: '#000',
    overflow: 'hidden',
  },
  image: { width: '100%', height: '100%' },
  cropHint: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 16,
    paddingVertical: 10,
    backgroundColor: '#EFF6FF',
  },
  cropHintText: { fontSize: 13, color: '#1D4ED8', flex: 1 },
  progressContainer: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    paddingHorizontal: 16,
    paddingVertical: 12,
  },
  progressText: { fontSize: 14, color: '#374151' },
  errorBanner: {
    margin: 16,
    padding: 12,
    backgroundColor: '#FEE2E2',
    borderRadius: 8,
  },
  errorText: { color: '#991B1B', fontSize: 14 },
  linkText: { color: '#2563EB', textAlign: 'center', marginTop: 8 },
  actions: {
    flexDirection: 'row',
    paddingHorizontal: 16,
    paddingTop: 20,
    gap: 10,
  },
  secondaryButton: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 12,
    borderRadius: 10,
    backgroundColor: '#fff',
    borderWidth: 1.5,
    borderColor: '#D1D5DB',
    gap: 6,
  },
  secondaryButtonActive: {
    borderColor: '#2563EB',
    backgroundColor: '#EFF6FF',
  },
  secondaryButtonText: { fontSize: 14, fontWeight: '600', color: '#374151' },
  activeText: { color: '#2563EB' },
  primaryButton: {
    flex: 1.4,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 12,
    borderRadius: 10,
    backgroundColor: '#2563EB',
    gap: 6,
  },
  primaryButtonDisabled: { opacity: 0.6 },
  primaryButtonText: { fontSize: 14, fontWeight: '700', color: '#fff' },
});
