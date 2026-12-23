/**
 * Vitest setup, loaded before every test file.
 *
 * Provides the browser APIs jsdom does not implement but Ant Design
 * queries on mount. Without these, a component test fails inside antd's
 * internals with an error that says nothing about the component under
 * test — which is the worst kind of test failure.
 *
 * jsdom-এ কিছু browser API নেই, কিন্তু antd mount হওয়ার সময় সেগুলো
 * ব্যবহার করে। না দিলে টেস্ট antd-র ভেতরে ভেঙে যায়, আর error দেখে বোঝার
 * উপায় থাকে না কোন component-এ সমস্যা।
 */
import "@testing-library/jest-dom/vitest";
import { afterEach, vi } from "vitest";
import { cleanup } from "@testing-library/react";

// antd's responsive components and our ThemeProvider both call matchMedia.
Object.defineProperty(window, "matchMedia", {
  writable: true,
  value: vi.fn().mockImplementation((query) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  })),
});

// Recharts' ResponsiveContainer observes its parent's size.
global.ResizeObserver = class ResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
};

// Unmount between tests, so one test's DOM cannot leak into the next.
afterEach(() => {
  cleanup();
});
