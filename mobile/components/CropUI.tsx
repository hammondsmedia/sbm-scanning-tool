import React, { useRef, useState, useCallback } from 'react';
import {
  View,
  PanResponder,
  StyleSheet,
  Dimensions,
  Animated,
} from 'react-native';
import { CropRect } from '../types';

interface Props {
  imageWidth: number;
  imageHeight: number;
  onCropChange: (crop: CropRect | null) => void;
  isActive: boolean;
}

const HANDLE_SIZE = 22;
const MIN_CROP_SIZE = 40;

type Corner = 'topLeft' | 'topRight' | 'bottomLeft' | 'bottomRight';

interface CropState {
  x: number;
  y: number;
  width: number;
  height: number;
}

export function CropUI({ imageWidth, imageHeight, onCropChange, isActive }: Props) {
  const [crop, setCrop] = useState<CropState>({
    x: imageWidth * 0.1,
    y: imageHeight * 0.1,
    width: imageWidth * 0.8,
    height: imageHeight * 0.8,
  });

  const cropRef = useRef(crop);
  const dragCorner = useRef<Corner | null>(null);
  const startTouch = useRef({ x: 0, y: 0 });
  const startCrop = useRef(crop);

  const updateCrop = useCallback((newCrop: CropState) => {
    // Clamp to image bounds
    const clamped: CropState = {
      x: Math.max(0, Math.min(newCrop.x, imageWidth - MIN_CROP_SIZE)),
      y: Math.max(0, Math.min(newCrop.y, imageHeight - MIN_CROP_SIZE)),
      width: Math.max(MIN_CROP_SIZE, Math.min(newCrop.width, imageWidth - newCrop.x)),
      height: Math.max(MIN_CROP_SIZE, Math.min(newCrop.height, imageHeight - newCrop.y)),
    };
    cropRef.current = clamped;
    setCrop(clamped);

    // Report normalized crop (0.0-1.0)
    onCropChange({
      x: clamped.x / imageWidth,
      y: clamped.y / imageHeight,
      width: clamped.width / imageWidth,
      height: clamped.height / imageHeight,
    });
  }, [imageWidth, imageHeight, onCropChange]);

  const createHandlePanResponder = (corner: Corner) =>
    PanResponder.create({
      onStartShouldSetPanResponder: () => isActive,
      onPanResponderGrant: (evt) => {
        dragCorner.current = corner;
        startTouch.current = { x: evt.nativeEvent.pageX, y: evt.nativeEvent.pageY };
        startCrop.current = { ...cropRef.current };
      },
      onPanResponderMove: (evt) => {
        const dx = evt.nativeEvent.pageX - startTouch.current.x;
        const dy = evt.nativeEvent.pageY - startTouch.current.y;
        const sc = startCrop.current;
        let newCrop = { ...sc };

        switch (corner) {
          case 'topLeft':
            newCrop = {
              x: sc.x + dx,
              y: sc.y + dy,
              width: sc.width - dx,
              height: sc.height - dy,
            };
            break;
          case 'topRight':
            newCrop = {
              x: sc.x,
              y: sc.y + dy,
              width: sc.width + dx,
              height: sc.height - dy,
            };
            break;
          case 'bottomLeft':
            newCrop = {
              x: sc.x + dx,
              y: sc.y,
              width: sc.width - dx,
              height: sc.height + dy,
            };
            break;
          case 'bottomRight':
            newCrop = {
              x: sc.x,
              y: sc.y,
              width: sc.width + dx,
              height: sc.height + dy,
            };
            break;
        }
        updateCrop(newCrop);
      },
    });

  const tlPan = useRef(createHandlePanResponder('topLeft')).current;
  const trPan = useRef(createHandlePanResponder('topRight')).current;
  const blPan = useRef(createHandlePanResponder('bottomLeft')).current;
  const brPan = useRef(createHandlePanResponder('bottomRight')).current;

  if (!isActive) return null;

  const hs = HANDLE_SIZE / 2;

  return (
    <View style={[StyleSheet.absoluteFillObject, styles.overlay]} pointerEvents="box-none">
      {/* Dark overlay - top */}
      <View style={[styles.dark, { height: crop.y }]} />
      {/* Middle row */}
      <View style={[styles.row, { top: crop.y, height: crop.height }]}>
        <View style={[styles.dark, { width: crop.x }]} />
        {/* Crop window */}
        <View style={[styles.cropWindow, { width: crop.width, height: crop.height }]}>
          {/* Border lines */}
          <View style={[styles.border, styles.borderTop]} />
          <View style={[styles.border, styles.borderBottom]} />
          <View style={[styles.border, styles.borderLeft]} />
          <View style={[styles.border, styles.borderRight]} />
          {/* Grid lines */}
          <View style={[styles.gridLine, styles.gridH1]} />
          <View style={[styles.gridLine, styles.gridH2]} />
          <View style={[styles.gridLine, styles.gridV1]} />
          <View style={[styles.gridLine, styles.gridV2]} />
        </View>
        <View style={[styles.dark, { flex: 1 }]} />
      </View>
      {/* Dark overlay - bottom */}
      <View style={[styles.dark, { flex: 1 }]} />

      {/* Corner handles */}
      <View
        {...tlPan.panHandlers}
        style={[styles.handle, { left: crop.x - hs, top: crop.y - hs }]}
      />
      <View
        {...trPan.panHandlers}
        style={[styles.handle, { left: crop.x + crop.width - hs, top: crop.y - hs }]}
      />
      <View
        {...blPan.panHandlers}
        style={[styles.handle, { left: crop.x - hs, top: crop.y + crop.height - hs }]}
      />
      <View
        {...brPan.panHandlers}
        style={[styles.handle, { left: crop.x + crop.width - hs, top: crop.y + crop.height - hs }]}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  overlay: {
    flex: 1,
  },
  dark: {
    backgroundColor: 'rgba(0,0,0,0.5)',
  },
  row: {
    position: 'absolute',
    left: 0,
    right: 0,
    flexDirection: 'row',
  },
  cropWindow: {
    position: 'relative',
  },
  border: {
    position: 'absolute',
    backgroundColor: '#fff',
  },
  borderTop: { top: 0, left: 0, right: 0, height: 2 },
  borderBottom: { bottom: 0, left: 0, right: 0, height: 2 },
  borderLeft: { top: 0, bottom: 0, left: 0, width: 2 },
  borderRight: { top: 0, bottom: 0, right: 0, width: 2 },
  gridLine: {
    position: 'absolute',
    backgroundColor: 'rgba(255,255,255,0.3)',
  },
  gridH1: { top: '33%', left: 0, right: 0, height: 1 },
  gridH2: { top: '66%', left: 0, right: 0, height: 1 },
  gridV1: { left: '33%', top: 0, bottom: 0, width: 1 },
  gridV2: { left: '66%', top: 0, bottom: 0, width: 1 },
  handle: {
    position: 'absolute',
    width: HANDLE_SIZE,
    height: HANDLE_SIZE,
    backgroundColor: '#fff',
    borderRadius: HANDLE_SIZE / 2,
    borderWidth: 2,
    borderColor: '#2563EB',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.3,
    shadowRadius: 2,
    elevation: 4,
  },
});
