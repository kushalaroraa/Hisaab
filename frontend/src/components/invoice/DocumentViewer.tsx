import React, { useState } from 'react';
import { ZoomIn, ZoomOut, RotateCw, FileText, Download, ExternalLink } from 'lucide-react';

interface DocumentViewerProps {
  fileUrl?: string;
  originalFilename?: string;
  mimeType?: string;
}

export const DocumentViewer: React.FC<DocumentViewerProps> = ({
  fileUrl,
  originalFilename,
  mimeType,
}) => {
  const [zoom, setZoom] = useState<number>(100);
  const [rotation, setRotation] = useState<number>(0);

  const isPdf = mimeType === 'application/pdf' || originalFilename?.toLowerCase().endsWith('.pdf');

  const handleZoomIn = () => setZoom((prev) => Math.min(prev + 25, 250));
  const handleZoomOut = () => setZoom((prev) => Math.max(prev - 25, 50));
  const handleRotate = () => setRotation((prev) => (prev + 90) % 360);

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
            onClick={handleZoomOut}
            className="p-1.5 rounded hover:bg-slate-700 text-slate-300"
            title="Zoom Out"
          >
            <ZoomOut className="w-4 h-4" />
          </button>
          <span className="text-[11px] font-mono px-1.5 text-slate-400">{zoom}%</span>
          <button
            onClick={handleZoomIn}
            className="p-1.5 rounded hover:bg-slate-700 text-slate-300"
            title="Zoom In"
          >
            <ZoomIn className="w-4 h-4" />
          </button>
          <div className="w-px h-4 bg-slate-700 mx-1"></div>
          <button
            onClick={handleRotate}
            className="p-1.5 rounded hover:bg-slate-700 text-slate-300"
            title="Rotate"
          >
            <RotateCw className="w-4 h-4" />
          </button>
          {fileUrl && (
            <a
              href={fileUrl}
              target="_blank"
              rel="noreferrer"
              className="p-1.5 rounded hover:bg-slate-700 text-slate-300 ml-1"
              title="Open Fullscreen"
            >
              <ExternalLink className="w-4 h-4" />
            </a>
          )}
        </div>
      </div>

      {/* Viewport Canvas */}
      <div className="flex-1 overflow-auto p-4 flex items-center justify-center bg-slate-950/90 relative min-h-[420px]">
        {fileUrl ? (
          isPdf ? (
            <iframe
              src={`${fileUrl}#toolbar=0`}
              title="PDF Document"
              className="w-full h-full min-h-[500px] border-0 rounded bg-white"
              style={{
                transform: `scale(${zoom / 100})`,
                transformOrigin: 'center center',
              }}
            />
          ) : (
            <img
              src={fileUrl}
              alt="Invoice Document"
              className="max-w-full max-h-full object-contain transition-transform duration-150 rounded shadow-md"
              style={{
                transform: `scale(${zoom / 100}) rotate(${rotation}deg)`,
              }}
            />
          )
        ) : (
          <div className="text-center p-8 text-slate-500">
            <FileText className="w-12 h-12 mx-auto mb-2 text-slate-600" />
            <p className="text-sm font-medium text-slate-400">Sample Document Preview</p>
            <p className="text-xs text-slate-600 mt-1 max-w-xs">
              Upload a real PDF or image to inspect the original invoice alongside extracted data.
            </p>
          </div>
        )}
      </div>
    </div>
  );
};
