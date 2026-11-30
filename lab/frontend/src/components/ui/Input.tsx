import { forwardRef, type InputHTMLAttributes } from 'react'

import { cn } from '../../lib/cn'

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  invalid?: boolean
}

export const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ className, invalid = false, ...props }, ref) => (
    <input
      ref={ref}
      aria-invalid={invalid || undefined}
      className={cn(
        'h-10 w-full rounded-lg border border-gray-300 bg-white px-3 text-sm text-gray-900',
        'placeholder:text-gray-400',
        'focus:border-google-blue focus:outline-none focus:ring-2 focus:ring-google-blue/20',
        'disabled:cursor-not-allowed disabled:bg-gray-50 disabled:text-gray-500',
        invalid && 'border-google-red focus:border-google-red focus:ring-google-red/20',
        className,
      )}
      {...props}
    />
  ),
)

Input.displayName = 'Input'
