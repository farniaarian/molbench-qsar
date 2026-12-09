import { useEffect, useId, useRef, type ReactNode } from 'react'
import { X } from 'lucide-react'

interface ModalDialogProps {
  open: boolean
  title: string
  subtitle?: string
  onClose: () => void
  children: ReactNode
}

/**
 * Native <dialog> modal following Modern Web Guidance:
 * - Uses showModal() for top-layer inertness, focus containment, and Esc dismissal
 * - Supports click-outside light-dismiss fallback when `closedby` is unsupported
 */
export function ModalDialog({ open, title, subtitle, onClose, children }: ModalDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  const pressedOutsideRef = useRef(false)

  useEffect(() => {
    const el = dialogRef.current
    if (!el) return
    if (open && !el.open) {
      el.showModal()
    } else if (!open && el.open) {
      el.close()
    }
  }, [open])

  const isOutside = (e: React.PointerEvent<HTMLDialogElement>) => {
    const el = dialogRef.current
    if (!el) return false
    const r = el.getBoundingClientRect()
    return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onClose={onClose}
      onPointerDown={(e) => {
        pressedOutsideRef.current = isOutside(e)
      }}
      onPointerUp={(e) => {
        if (pressedOutsideRef.current && isOutside(e)) {
          dialogRef.current?.close()
        }
        pressedOutsideRef.current = false
      }}
      className="w-full max-w-xl rounded-xl border border-[#E0E2DC] bg-white p-0 text-[#14171A] shadow-2xl"
    >
      <div className="flex items-start justify-between border-b border-[#EAECE7] px-6 py-4">
        <div>
          <h1 id={titleId} className="text-base font-semibold tracking-tight text-[#14171A]">
            {title}
          </h1>
          {subtitle && <p className="mt-0.5 text-xs text-[#5A636E]">{subtitle}</p>}
        </div>
        <button
          type="button"
          onClick={() => dialogRef.current?.close()}
          aria-label="Close dialog"
          className="rounded-md p-1.5 text-[#5A636E] transition-colors hover:bg-[#F2F3EF] hover:text-[#14171A]"
        >
          <X className="h-4 w-4" />
        </button>
      </div>
      <div className="max-h-[75vh] overflow-y-auto px-6 py-5">{children}</div>
    </dialog>
  )
}
