import type { Metadata } from "next";
import { Kantumruy_Pro } from "next/font/google";
import type { ReactNode } from "react";

import "./globals.css";

// One family for Khmer and Latin, so mixed text keeps the same weight and rhythm.
const sans = Kantumruy_Pro({
  subsets: ["khmer", "latin"],
  variable: "--font-sans",
  display: "swap",
});

export const metadata: Metadata = {
  title: { default: "Wedding invitations", template: "%s | Wedding invitations" },
  // The backend also sends X-Robots-Tag on public invitations.
  robots: { index: false, follow: false },
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={sans.variable}>
      <body className="font-sans">{children}</body>
    </html>
  );
}
