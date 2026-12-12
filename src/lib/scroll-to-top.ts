import { useRouter } from "@tanstack/react-router";
import type { MouseEvent } from "react";

export function useScrollToTop() {
  const router = useRouter();

  return async (event: MouseEvent<HTMLAnchorElement>) => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
      return;
    }
    event.preventDefault();
    if (window.location.hash) {
      // Replace the fragment without letting router scroll restoration interrupt the scroll.
      await router.navigate({
        to: "/", search: true, state: true, hash: "",
        replace: true, resetScroll: false, hashScrollIntoView: false,
      });
    }
    document.getElementById("top")?.focus({ preventScroll: true });
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.scrollTo({ top: 0, behavior: reducedMotion ? "auto" : "smooth" });
  };
}
