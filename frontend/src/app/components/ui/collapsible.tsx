/**
 * Shared UI primitive: Radix open/closed container, trigger, and content exports. Feature
 * code supplies business data and callbacks; see docs/codebase/frontend.md for the
 * component layer.
 */

"use client";

import * as CollapsiblePrimitive from "@radix-ui/react-collapsible";

/**
 * Provide Radix expansion state for its trigger/content pair; the caller may control
 * open/onOpenChange.
 */
function Collapsible({
  ...props
}: React.ComponentProps<typeof CollapsiblePrimitive.Root>) {
  return <CollapsiblePrimitive.Root data-slot="collapsible" {...props} />;
}

/**
 * Forward the activation element to the enclosing Radix collapsible state.
 */
function CollapsibleTrigger({
  ...props
}: React.ComponentProps<typeof CollapsiblePrimitive.CollapsibleTrigger>) {
  return (
    <CollapsiblePrimitive.CollapsibleTrigger
      data-slot="collapsible-trigger"
      {...props}
    />
  );
}

/**
 * Render the Radix-controlled expanded region while preserving caller props.
 */
function CollapsibleContent({
  ...props
}: React.ComponentProps<typeof CollapsiblePrimitive.CollapsibleContent>) {
  return (
    <CollapsiblePrimitive.CollapsibleContent
      data-slot="collapsible-content"
      {...props}
    />
  );
}

export { Collapsible, CollapsibleTrigger, CollapsibleContent };
