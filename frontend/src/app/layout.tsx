import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Land Record Digitalization & Validation",
  description:
    "Multi-agent land record digitization and validation workspace (decision support only).",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
