import React, { useRef, useState, useEffect } from 'react';
import { Camera, RefreshCw, RotateCw, Check, X, AlertCircle } from 'lucide-react';

interface CameraCaptureProps {
  onCapture: (file: File) => void;
  onCancel: () => void;
}

export const CameraCapture: React.FC<CameraCaptureProps> = ({ onCapture, onCancel }) => {
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const mountedRef = useRef(true);
  const [capturedImage, setCapturedImage] = useState<string | null>(null);
  const [rotation, setRotation] = useState<number>(0);
  const [permissionError, setPermissionError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  useEffect(() => {
    mountedRef.current = true;
    startCamera();
    return () => {
      mountedRef.current = false;
      stopCamera();
    };
  }, []);

  useEffect(() => {
    attachStream();
  }, [capturedImage, permissionError, isLoading]);

  const startCamera = async () => {
    setIsLoading(true);
    setPermissionError(null);
    try {
      const mediaStream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: 'environment' },
          width: { ideal: 1920 },
          height: { ideal: 1080 },
        },
      });
      // Unmounted (or superseded) while the permission prompt was open: release immediately
      if (!mountedRef.current) {
        mediaStream.getTracks().forEach((t) => t.stop());
        return;
      }
      stopCamera();
      streamRef.current = mediaStream;
      attachStream();
    } catch (err: any) {
      console.warn('Camera access error:', err);
      if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
        setPermissionError('Camera permission was denied. Please allow camera access in your browser settings to scan receipts directly.');
      } else if (err.name === 'NotFoundError' || err.name === 'DevicesNotFoundError') {
        setPermissionError('No camera device was detected on your device. Please use standard file upload.');
      } else {
        setPermissionError('Unable to access camera. Please check your camera permissions or use file upload.');
      }
    } finally {
      setIsLoading(false);
    }
  };

  // The <video> element is re-mounted after "Retake", so (re)attach the stream whenever it appears.
  const attachStream = () => {
    const video = videoRef.current;
    if (video && streamRef.current && video.srcObject !== streamRef.current) {
      video.srcObject = streamRef.current;
      video.play().catch(() => {});
    }
  };

  const stopCamera = () => {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
  };

  const capturePhoto = () => {
    if (!videoRef.current) return;
    const video = videoRef.current;
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth || 1280;
    canvas.height = video.videoHeight || 720;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    const dataUrl = canvas.toDataURL('image/jpeg', 0.92);
    setCapturedImage(dataUrl);
    setRotation(0);
    stopCamera();
  };

  const retakePhoto = () => {
    setCapturedImage(null);
    setRotation(0);
    startCamera();
  };

  const rotateImage = () => {
    setRotation((prev) => (prev + 90) % 360);
  };

  const confirmUpload = () => {
    if (!capturedImage) return;

    // Convert dataURL to File, applying rotation if needed
    const img = new Image();
    img.src = capturedImage;
    img.onload = () => {
      const canvas = document.createElement('canvas');
      const ctx = canvas.getContext('2d');
      if (!ctx) return;

      if (rotation === 90 || rotation === 270) {
        canvas.width = img.height;
        canvas.height = img.width;
      } else {
        canvas.width = img.width;
        canvas.height = img.height;
      }

      ctx.translate(canvas.width / 2, canvas.height / 2);
      ctx.rotate((rotation * Math.PI) / 180);
      ctx.drawImage(img, -img.width / 2, -img.height / 2);

      canvas.toBlob((blob) => {
        if (!blob) return;
        const file = new File([blob], `receipt_capture_${Date.now()}.jpg`, {
          type: 'image/jpeg',
        });
        onCapture(file);
      }, 'image/jpeg', 0.92);
    };
  };

  return (
    <div className="fixed inset-0 z-50 bg-ink/70 backdrop-blur-sm flex items-end sm:items-center justify-center p-0 sm:p-4">
      <div className="bg-white rounded-t-3xl sm:rounded-3xl max-w-2xl w-full max-h-[100dvh] overflow-hidden shadow-pop-lg flex flex-col border-2 border-ink">
        {/* Header */}
        <div className="px-4 sm:px-6 py-3 sm:py-4 border-b-2 border-ink bg-butter-100 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Camera className="w-5 h-5 text-ink" />
            <h3 className="font-display font-extrabold text-ink">Capture Invoice Document</h3>
          </div>
          <button
            onClick={() => {
              stopCamera();
              onCancel();
            }}
            className="p-1 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Camera / Preview Content */}
        <div className="relative bg-slate-950 aspect-[3/4] sm:aspect-[4/3] max-h-[60dvh] flex items-center justify-center overflow-hidden">
          {isLoading && (
            <div className="text-white text-sm animate-pulse flex items-center gap-2">
              <RefreshCw className="w-4 h-4 animate-spin" /> Starting camera...
            </div>
          )}

          {permissionError ? (
            <div className="p-8 text-center max-w-md">
              <div className="w-12 h-12 rounded-full bg-rose-500/20 text-rose-400 flex items-center justify-center mx-auto mb-3">
                <AlertCircle className="w-6 h-6" />
              </div>
              <p className="text-white font-medium mb-1">Camera Access Issue</p>
              <p className="text-slate-400 text-xs mb-4">{permissionError}</p>
              <button
                onClick={startCamera}
                className="px-4 py-2 bg-emerald-600 text-white rounded-lg text-xs font-medium hover:bg-emerald-700 transition"
              >
                Retry Camera
              </button>
            </div>
          ) : !capturedImage ? (
            <>
              <video
                ref={videoRef}
                autoPlay
                playsInline
                className="w-full h-full object-contain"
              />
              {/* Document Guide Overlay */}
              <div className="absolute inset-4 sm:inset-8 border-2 border-dashed border-blush-400/60 rounded-xl pointer-events-none flex items-center justify-center">
                <span className="text-[11px] text-white/80 bg-slate-900/60 px-3 py-1 rounded-full backdrop-blur-xs">
                  Align invoice within box
                </span>
              </div>
            </>
          ) : (
            <div className="w-full h-full flex items-center justify-center p-4">
              <img
                src={capturedImage}
                alt="Captured Receipt"
                className="max-w-full max-h-full object-contain transition-transform duration-200 rounded-lg shadow-lg"
                style={{ transform: `rotate(${rotation}deg)` }}
              />
            </div>
          )}
        </div>

        {/* Footer Actions */}
        <div className="p-3 sm:p-4 bg-cream border-t-2 border-ink flex flex-wrap items-center justify-between gap-2 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
          {!capturedImage ? (
            <>
              <button
                onClick={() => {
                  stopCamera();
                  onCancel();
                }}
                className="px-3 sm:px-4 py-2 text-sm font-medium text-ink hover:bg-butter-100 rounded-full"
              >
                Cancel
              </button>
              <button
                onClick={capturePhoto}
                disabled={!!permissionError || isLoading}
                className="px-5 py-2.5 bg-ink hover:bg-stone-700 disabled:bg-slate-300 text-white font-semibold text-sm rounded-full flex items-center gap-2 shadow-pop transition"
              >
                <Camera className="w-4 h-4" /> Capture Photo
              </button>
            </>
          ) : (
            <>
              <div className="flex items-center gap-1 sm:gap-2">
                <button
                  onClick={retakePhoto}
                  className="px-3 sm:px-4 py-2 text-sm font-medium text-ink hover:bg-butter-100 rounded-full flex items-center gap-1.5"
                >
                  <RefreshCw className="w-4 h-4" /> Retake
                </button>
                <button
                  onClick={rotateImage}
                  className="px-3 sm:px-4 py-2 text-sm font-medium text-ink hover:bg-butter-100 rounded-full flex items-center gap-1.5"
                >
                  <RotateCw className="w-4 h-4" /> Rotate ({rotation}°)
                </button>
              </div>
              <button
                onClick={confirmUpload}
                className="px-5 py-2.5 bg-ink hover:bg-stone-700 text-white font-semibold text-sm rounded-full flex items-center gap-2 shadow-pop transition"
              >
                <Check className="w-4 h-4" /> Process Document
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
