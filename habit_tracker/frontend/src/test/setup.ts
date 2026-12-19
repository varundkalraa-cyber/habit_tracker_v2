import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach, beforeEach } from "vitest";
import { ONBOARDING_SEEN_STORAGE_KEY } from "../components/onboarding/OnboardingModal";

beforeEach(() => {
  window.localStorage.setItem(ONBOARDING_SEEN_STORAGE_KEY, "true");
});

afterEach(() => {
  cleanup();
});
