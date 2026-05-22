import type { Metadata } from "next";
import { Inter, Space_Mono } from "next/font/google";
import "./globals.css";
import { ThemeProvider } from "@/components/ui/theme-provider";
import { Toaster } from "react-hot-toast";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
});

const spaceMono = Space_Mono({
  weight: ["400", "700"],
  subsets: ["latin"],
  variable: "--font-mono",
});

export const metadata: Metadata = {
  title: "NEXORA — Autonomous AI Ecosystem",
  description:
    "AI Operating System · Multi-Agent Platform · Enterprise AI Cloud · Created by Iwa Permana · Trustora Digital",
  keywords: ["AI", "automation", "multi-agent", "enterprise", "open-source", "nexora"],
  authors: [{ name: "Iwa Permana", url: "https://trustora.digital" }],
  creator: "Iwa Permana — Trustora Digital",
  openGraph: {
    title: "NEXORA — Autonomous AI Ecosystem",
    description: "Enterprise-grade AI Operating System and Multi-Agent Platform",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={`${inter.variable} ${spaceMono.variable} font-sans antialiased`}>
        <ThemeProvider attribute="class" defaultTheme="dark" enableSystem={false}>
          {children}
          <Toaster
            position="bottom-right"
            toastOptions={{
              style: {
                background: "#0a1520",
                color: "#e0e8f0",
                border: "1px solid rgba(0,212,255,0.2)",
                borderRadius: "8px",
                fontFamily: "var(--font-mono)",
                fontSize: "12px",
              },
            }}
          />
        </ThemeProvider>
      </body>
    </html>
  );
}
