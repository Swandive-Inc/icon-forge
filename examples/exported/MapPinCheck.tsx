// Includes Lucide geometry (ISC). See LUCIDE-LICENSE.txt for attribution and Feather MIT terms.
import * as React from "react"

type Props = Omit<React.SVGProps<SVGSVGElement>, "strokeWidth" | "size" | "ref"> & { size?: number | string, strokeWidth?: number }

export default function MapPinCheck({ size = 24, strokeWidth = 2, className, ...rest }: Props): React.ReactElement {
  return (
    <svg width={size} height={size} strokeWidth={strokeWidth} className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" {...rest}>
      <title>map-pin-check</title>
      <path d="M19.43 12.935c.357-.967.57-1.955.57-2.935a8 8 0 0 0-16 0c0 4.993 5.539 10.193 7.399 11.799a1 1 0 0 0 1.202 0 32 32 0 0 0 .813-.728" />
      <circle cx="12" cy="10" r="3" />
      <path d="m16 18 2 2 4-4" />
    </svg>
  )
}
