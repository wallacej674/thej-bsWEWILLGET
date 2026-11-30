/**
 * Shared UI primitive: Radix wrapper that keeps media at a caller-specified width-to-
 * height ratio. Feature code supplies business data and callbacks; see
 * docs/codebase/frontend.md for the component layer.
 */

"use client";

import * as AspectRatioPrimitive from "@radix-ui/react-aspect-ratio";

/**
 * Forward the ratio and native Radix props, leaving media sizing to the caller inside the
 * constrained box.
 */
function AspectRatio({
  ...props
}: React.ComponentProps<typeof AspectRatioPrimitive.Root>) {
  return <AspectRatioPrimitive.Root data-slot="aspect-ratio" {...props} />;
}

export { AspectRatio };
