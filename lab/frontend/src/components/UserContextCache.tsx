interface UserContextCacheProps {
  traceId: string | undefined
}

/**
 * Inert cache target for the hydrated profile context.
 *
 * It exists only so client tooling can read the value from the document; it is
 * removed from layout, painting, the accessibility tree, and focus order.
 */
export function UserContextCache({ traceId }: UserContextCacheProps) {
  return (
    <div
      id="user-context-cache"
      hidden
      aria-hidden="true"
      style={{ display: 'none' }}
    >
      {traceId}
    </div>
  )
}
