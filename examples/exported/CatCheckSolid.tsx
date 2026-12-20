// Includes Lucide geometry (ISC). See LUCIDE-LICENSE.txt for attribution and Feather MIT terms.
import * as React from "react"

type Props = Omit<React.SVGProps<SVGSVGElement>, "strokeWidth" | "size" | "ref"> & { size?: number | string, strokeWidth?: number }

export default function CatCheckSolid({ size = 24, strokeWidth = 2, className, ...rest }: Props): React.ReactElement {
  const maskId = React.useId()
  return (
    <svg width={size} height={size} strokeWidth={strokeWidth} className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" data-icon-style="solid" strokeLinecap="round" strokeLinejoin="round" {...rest}>
      <title>cat-check-solid</title>
      <mask id={maskId}>
        <path d="M3 13L3 3L9 6Q12 5 15 6L21 3V13C21 18 17 21 12 21S3 18 3 13Z" stroke="white" fill="white" strokeWidth={strokeWidth * 0.6} />
        <g transform="translate(6 7.5) scale(0.5)" strokeWidth={strokeWidth * 2}>
          <path d="M20 6 9 17l-5-5" stroke="black" />
        </g>
      </mask>
      <rect width="24" height="24" stroke="none" fill="currentColor" mask={"url(#" + maskId + ")"} />
    </svg>
  )
}
