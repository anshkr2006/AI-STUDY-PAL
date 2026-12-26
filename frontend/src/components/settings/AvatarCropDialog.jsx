import { Move, X, ZoomIn, ZoomOut } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useAccessibleDialog } from "../../hooks/useAccessibleDialog";
import { BlueprintButton } from "../blueprint/BlueprintPrimitives";

const VIEWPORT_SIZE = 240;

/**
 * Circular avatar crop, pan, and zoom dialog.
 * Computes exact natural-pixel crop_x, crop_y, crop_size for server-side Pillow cropping.
 */
export function AvatarCropDialog({
  file,
  isOpen,
  isSubmitting = false,
  error = "",
  onCancel,
  onConfirm,
}) {
  const [imageUrl, setImageUrl] = useState("");
  const [naturalSize, setNaturalSize] = useState({ width: 0, height: 0 });
  const [zoom, setZoom] = useState(1);
  const [offset, setOffset] = useState({ x: 0, y: 0 });
  const dragStateRef = useRef({ active: false, startX: 0, startY: 0, origX: 0, origY: 0 });
  const dialogRef = useRef(null);

  useAccessibleDialog({
    isOpen: Boolean(isOpen && file),
    isBusy: isSubmitting,
    containerRef: dialogRef,
    onClose: onCancel,
  });

  useEffect(() => {
    if (!isOpen || !file) {
      setImageUrl("");
      return undefined;
    }
    const url = URL.createObjectURL(file);
    setImageUrl(url);
    setZoom(1);
    setOffset({ x: 0, y: 0 });
    return () => {
      URL.revokeObjectURL(url);
    };
  }, [file, isOpen]);

  const baseScale = useMemo(() => {
    if (!naturalSize.width || !naturalSize.height) return 1;
    return Math.max(
      VIEWPORT_SIZE / naturalSize.width,
      VIEWPORT_SIZE / naturalSize.height
    );
  }, [naturalSize]);

  const effectiveScale = baseScale * zoom;

  const clampOffset = (nextX, nextY, nextScale = effectiveScale) => {
    if (!naturalSize.width || !naturalSize.height) return { x: 0, y: 0 };
    const renderedW = naturalSize.width * nextScale;
    const renderedH = naturalSize.height * nextScale;
    const maxX = Math.max(0, (renderedW - VIEWPORT_SIZE) / 2);
    const maxY = Math.max(0, (renderedH - VIEWPORT_SIZE) / 2);
    return {
      x: Math.max(-maxX, Math.min(maxX, nextX)),
      y: Math.max(-maxY, Math.min(maxY, nextY)),
    };
  };

  const handleZoomChange = (nextZoomVal) => {
    const clampedZoom = Math.max(1, Math.min(3, Number(nextZoomVal) || 1));
    const nextScale = baseScale * clampedZoom;
    setZoom(clampedZoom);
    setOffset((prev) => clampOffset(prev.x, prev.y, nextScale));
  };

  const handlePointerDown = (event) => {
    if (isSubmitting) return;
    event.currentTarget.setPointerCapture?.(event.pointerId);
    dragStateRef.current = {
      active: true,
      startX: event.clientX,
      startY: event.clientY,
      origX: offset.x,
      origY: offset.y,
    };
  };

  const handlePointerMove = (event) => {
    if (!dragStateRef.current.active) return;
    const dx = event.clientX - dragStateRef.current.startX;
    const dy = event.clientY - dragStateRef.current.startY;
    setOffset(clampOffset(dragStateRef.current.origX + dx, dragStateRef.current.origY + dy));
  };

  const handlePointerUp = () => {
    dragStateRef.current.active = false;
  };

  const handleViewportKeyDown = (event) => {
    const step = 10;
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      setOffset((prev) => clampOffset(prev.x - step, prev.y));
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      setOffset((prev) => clampOffset(prev.x + step, prev.y));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setOffset((prev) => clampOffset(prev.x, prev.y - step));
    } else if (event.key === "ArrowDown") {
      event.preventDefault();
      setOffset((prev) => clampOffset(prev.x, prev.y + step));
    }
  };

  const handleConfirm = () => {
    if (!file || !naturalSize.width || !naturalSize.height) return;
    const cropSize = Math.round(VIEWPORT_SIZE / effectiveScale);
    const renderedW = naturalSize.width * effectiveScale;
    const renderedH = naturalSize.height * effectiveScale;
    const imgLeft = VIEWPORT_SIZE / 2 - renderedW / 2 + offset.x;
    const imgTop = VIEWPORT_SIZE / 2 - renderedH / 2 + offset.y;
    const cropX = Math.max(0, Math.round(-imgLeft / effectiveScale));
    const cropY = Math.max(0, Math.round(-imgTop / effectiveScale));

    onConfirm?.({
      file,
      cropX,
      cropY,
      cropSize: Math.max(1, Math.min(cropSize, naturalSize.width, naturalSize.height)),
    });
  };

  if (!isOpen || !file) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="avatar-crop-title"
    >
      <div
        ref={dialogRef}
        tabIndex={-1}
        className="glass-surface-elevated w-full max-w-md rounded-2xl border border-border-token p-5 sm:p-6 shadow-2xl"
      >
        <div className="flex items-start justify-between gap-3">
          <div>
            <h3 id="avatar-crop-title" className="font-display text-lg font-semibold text-text-primary">
              Adjust profile photo
            </h3>
            <p className="mt-0.5 text-xs text-text-muted">
              Drag to reposition and use the slider to zoom.
            </p>
          </div>
          <button
            type="button"
            onClick={onCancel}
            disabled={isSubmitting}
            aria-label="Close crop dialog"
            className="rounded-lg border border-border-token p-1.5 text-text-muted hover:bg-[var(--glass-bg-subtle)] hover:text-text-primary transition cursor-pointer disabled:opacity-50"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <div className="mt-5 flex flex-col items-center">
          <div
            tabIndex={0}
            role="application"
            aria-label="Avatar crop area. Use arrow keys or drag to pan."
            onKeyDown={handleViewportKeyDown}
            onPointerDown={handlePointerDown}
            onPointerMove={handlePointerMove}
            onPointerUp={handlePointerUp}
            onPointerCancel={handlePointerUp}
            style={{ width: VIEWPORT_SIZE, height: VIEWPORT_SIZE }}
            className="relative overflow-hidden rounded-full border-2 border-accent/60 bg-[var(--bg-elevated)] shadow-inner cursor-grab active:cursor-grabbing touch-none focus:outline-none focus:ring-2 focus:ring-accent"
          >
            {imageUrl && (
              <img
                src={imageUrl}
                alt="Crop preview"
                draggable={false}
                onLoad={(e) => {
                  const img = e.currentTarget;
                  setNaturalSize({
                    width: img.naturalWidth || 1,
                    height: img.naturalHeight || 1,
                  });
                }}
                style={{
                  width: naturalSize.width ? `${naturalSize.width * effectiveScale}px` : "100%",
                  height: naturalSize.height ? `${naturalSize.height * effectiveScale}px` : "100%",
                  maxWidth: "none",
                  maxHeight: "none",
                  transform: `translate(calc(-50% + ${offset.x}px), calc(-50% + ${offset.y}px))`,
                }}
                className="pointer-events-none absolute left-1/2 top-1/2 select-none"
              />
            )}
          </div>

          <p className="mt-2.5 inline-flex items-center gap-1.5 text-[11px] text-text-muted">
            <Move className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Drag or use arrow keys to center</span>
          </p>

          <div className="mt-4 flex w-full items-center gap-3">
            <ZoomOut className="h-4 w-4 shrink-0 text-text-muted" aria-hidden="true" />
            <label htmlFor="avatar-zoom-slider" className="sr-only">
              Zoom level
            </label>
            <input
              id="avatar-zoom-slider"
              type="range"
              min="1"
              max="3"
              step="0.05"
              value={zoom}
              onChange={(e) => handleZoomChange(e.target.value)}
              disabled={isSubmitting}
              className="w-full accent-[var(--accent)] cursor-pointer"
            />
            <ZoomIn className="h-4 w-4 shrink-0 text-text-muted" aria-hidden="true" />
          </div>
        </div>

        {error && (
          <div
            role="alert"
            className="mt-4 rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2 text-xs text-rose-500 dark:text-rose-300"
          >
            {error}
          </div>
        )}

        <div className="mt-5 flex items-center justify-end gap-2.5">
          <BlueprintButton
            type="button"
            variant="secondary"
            onClick={onCancel}
            disabled={isSubmitting}
          >
            Cancel
          </BlueprintButton>
          <BlueprintButton
            type="button"
            variant="primary"
            onClick={handleConfirm}
            disabled={isSubmitting || !naturalSize.width}
          >
            {isSubmitting ? "Saving..." : "Save Photo"}
          </BlueprintButton>
        </div>
      </div>
    </div>
  );
}
