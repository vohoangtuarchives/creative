/**
 * Shared Framer Motion animation variants
 * Aligned with PRD v1.0 Motion & Animation Guidelines
 */

import type { Variants } from "framer-motion";

// Page transition: Slide + fade, 280ms ease-out
export const pageTransition: Variants = {
  initial: { opacity: 0, x: -20 },
  animate: { opacity: 1, x: 0 },
  exit: { opacity: 0, x: 20 },
};

export const pageTransitionProps = {
  initial: "initial",
  animate: "animate",
  exit: "exit",
  variants: pageTransition,
  transition: { duration: 0.28, ease: "easeOut" },
};

// Card tap: Scale down 0.97, 120ms ease-in-out
export const cardTap = {
  scale: 0.97,
  transition: { duration: 0.12, ease: "easeInOut" },
};

// Fade in stagger (chapter load): 400ms ease-out
export const staggerContainer: Variants = {
  initial: {},
  animate: {
    transition: {
      staggerChildren: 0.03,
    },
  },
};

export const staggerItem: Variants = {
  initial: { opacity: 0, y: 12 },
  animate: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.4, ease: "easeOut" },
  },
};

// Bottom sheet open: Slide up, 320ms spring(1, 80, 20)
export const sheetSlideUp: Variants = {
  initial: { y: "100%" },
  animate: {
    y: 0,
    transition: { type: "spring", damping: 25, stiffness: 300 },
  },
  exit: { y: "100%", transition: { duration: 0.2 } },
};

// AI thinking: Pulsing dots
export const aiThinking = {
  animate: {
    scale: [1, 1.2, 1],
    opacity: [0.5, 1, 0.5],
    transition: { repeat: Infinity, duration: 1.2, ease: "easeInOut" },
  },
};

// Like/Reaction: Bounce + particle, 600ms spring
export const reactionBounce: Variants = {
  initial: { scale: 0 },
  animate: {
    scale: 1,
    transition: { type: "spring", damping: 12, stiffness: 400 },
  },
};

// Streak milestone: Confetti burst, 1200ms ease-out
export const confettiBurst: Variants = {
  initial: { scale: 0, opacity: 1 },
  animate: {
    scale: 1.5,
    opacity: 0,
    transition: { duration: 1.2, ease: "easeOut" },
  },
};

// Fade in up for cards/sections
export const fadeInUp: Variants = {
  initial: { opacity: 0, y: 20 },
  animate: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.5, ease: "easeOut" },
  },
};

// Smooth reading progress fill: 100ms linear
export const progressFill = {
  transition: { duration: 0.1, ease: "linear" },
};
