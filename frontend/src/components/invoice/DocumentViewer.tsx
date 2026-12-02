import React, { useEffect, useState } from 'react';
import { ZoomIn, ZoomOut, RotateCw, FileText, Download, ExternalLink, AlertCircle, Loader2 } from 'lucide-react';
import { invoiceApi } from '../../services/api';

interface DocumentViewerProps {
  invoiceId?: string;
  fileUrl?: string;
  originalFilename?: string;
  mimeType?: string;
}

export const DocumentViewer: React.FC<DocumentViewerProps> = ({
  invoiceId,
  fileUrl,
  originalFilename,
  mimeType,
}) => {
  const [zoom, setZoom] = useState<number>(100);
  const [rotation, setRotation] = useState<number>(0);
  const [blobUrl, setBlobUrl] = useState<string | null>(null);
  const [resolvedMime, setResolvedMime] = useState<string | undefined>(mimeType);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const isPdf =
    (resolvedMime || mimeType) === 'application/pdf' ||
    originalFilename?.toLowerCase().endsWith('.pdf');

  useEffect(() => {
    let active = true;
    let currentObjectUrl: string | null = null;

    if (!fileUrl || !invoiceId) {
      setBlobUrl(null);
      setError(null);
      setIsLoading(false);
      return;
    }

    const loadFile = async () => {
      setIsLoading(true);
      setError(null);
      try {
        const blob = await invoiceApi.fetchFileBlob(invoiceId, false);
        if (!active) return;
        const typedBlob =
          blob.type || !mimeType ? blob : new Blob([blob], { type: mimeType });
        setResolvedMime(typedBlob.type || mimeType);
        currentObjectUrl = URL.createObjectURL(typedBlob);
        setBlobUrl(currentObjectUrl);
      } catch (err: any) {
        if (!active) return;
        const status = err?.response?.status;
        if (status === 404) {
          setError('Original document file could not be found in storage.');
        } else if (status === 401 || status === 403) {
          setError('You are not authorized to view this document.');
        } else {
          setError('Unable to load the original document right now. Please try again.');
        }
        setBlobUrl(null);
      } finally {
        if (active) setIsLoading(false);
      }
    };

    loadFile();

    return () => {
      active = false;
      if (currentObjectUrl) {
        URL.revokeObjectURL(currentObjectUrl);
      }
    };
  }, [invoiceId, fileUrl, mimeType]);

  const handleZoomIn = () => setZoom((prev) => Math.min(prev + 25, 250));
  const handleZoomOut = () => setZoom((prev) => Math.max(prev - 25, 50));
  const handleRotate = () => setRotation((prev) => (prev + 90) % 360);

  const handleDownload = async () => {
    if (!invoiceId) return;
    try {
      const blob = await invoiceApi.fetchFileBlob(invoiceId, true);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = originalFilename || 'invoice_document';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch {
      setError('Failed to download original document.');
    }
  };

  return (
    <div className="flex flex-col h-full bg-slate-900 rounded-xl overflow-hidden border border-slate-700 text-slate-200 shadow-sm">
      {/* Controls Bar */}
      <div className="bg-slate-800 px-4 py-2.5 border-b border-slate-700 flex items-center justify-between text-xs">
        <div className="flex items-center gap-2 truncate max-w-[220px]">
          <FileText className="w-4 h-4 text-emerald-400 flex-shrink-0" />
          <span className="font-medium text-slate-200 truncate" title={originalFilename}>
            {originalFilename || 'Invoice Document'}
          </span>
        </div>

        {/* View Controls */}
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={handleZoomOut}
            className="p-1.5 rounded hover:bg-slate-700 text-slate-300"
            title="Zoom Out"
          >
            <ZoomOut className="w-4 h-4" />
          </button>
          <span className="text-[11px] font-mono px-1.5 text-slate-400">{zoom}%</span>
          <button
            type="button"
            onClick={handleZoomIn}
            className="p-1.5 rounded hover:bg-slate-700 text-slate-300"
            title="Zoom In"
          >
            <ZoomIn className="w-4 h-4" />
          </button>
          {!isPdf && (
            <>
              <div className="w-px h-4 bg-slate-700 mx-1"></div>
              <button
                type="button"
                onClick={handleRotate}
                className="p-1.5 rounded hover:bg-slate-700 text-slate-300"
                title="Rotate"
              >
                <RotateCw className="w-4 h-4" />
              </button>
            </>
          )}
          {blobUrl && (
            <>
              <button
                type="button"
                onClick={handleDownload}
                className="p-1.5 rounded hover:bg-slate-700 text-slate-300 ml-1"
                title="Download Original"
              >
                <Download className="w-4 h-4" />
              </button>
              <a
                href={blobUrl}
                target="_blank"
                rel="noreferrer"
                className="p-1.5 rounded hover:bg-slate-700 text-slate-300"
                title="Open Fullscreen"
              >
                <ExternalLink className="w-4 h-4" />
              </a>
            </>
          )}
        </div>
      </div>

      {/* Viewport Canvas */}
      <div className="flex-1 overflow-auto p-4 flex items-center justify-center bg-slate-950/90 relative min-h-[340px]">
        {isLoading ? (
          <div className="text-center p-8 text-slate-400 flex flex-col items-center gap-2">
            <Loader2 className="w-7 h-7 animate-spin text-emerald-400" />
            <p className="text-xs font-medium">Loading original document...</p>
          </div>
        ) : error ? (
          <div className="text-center p-8 text-rose-300 max-w-xs space-y-2">
            <AlertCircle className="w-10 h-10 mx-auto text-rose-400" />
            <p className="text-sm font-semibold">Document Unavailable</p>
            <p className="text-xs text-slate-400">{error}</p>
          </div>
        ) : blobUrl ? (
          isPdf ? (
            <iframe
              src={`${blobUrl}#toolbar=1`}
              title="PDF Document"
              className="w-full h-full min-h-[360px] border-0 rounded bg-white"
              style={{
                transform: `scale(${zoom / 100})`,
                transformOrigin: 'top center',
              }}
            />
          ) : (
            <img
              src={blobUrl}
              alt={originalFilename || 'Invoice Document'}
              className="max-w-full max-h-full object-contain transition-transform duration-150 rounded shadow-md"
              style={{
                transform: `scale(${zoom / 100}) rotate(${rotation}deg)`,
              }}
            />
          )
        ) : (
          <div className="text-center p-8 text-slate-500">
            <FileText className="w-12 h-12 mx-auto mb-2 text-slate-600" />
            <p className="text-sm font-medium text-slate-400">No Original File Attached</p>
            <p className="text-xs text-slate-600 mt-1 max-w-xs">
              Sample demo invoices do not have a stored file. Upload a PDF or image to inspect the original document.
            </p>
          </div>
        )}
      </div>
    </div>
  );
};
